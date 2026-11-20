import copy
import json
import shutil
from datetime import UTC, datetime
from pathlib import Path
from types import SimpleNamespace
from uuid import uuid4

from sqlalchemy import Column, Integer, MetaData, String, Table, Text, create_engine, select

from konkur.review.source import digest

metadata = MetaData()
workspace = Table(
    "workspace", metadata, Column("key", String, primary_key=True), Column("value", Text)
)
reviews = Table(
    "reviews",
    metadata,
    Column("question_id", String, primary_key=True),
    Column("revision", Integer, nullable=False),
    Column("snapshot", Text, nullable=False),
)
history = Table(
    "history",
    metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("question_id", String, nullable=False, index=True),
    Column("revision", Integer, nullable=False),
    Column("snapshot", Text, nullable=False),
)


def now():
    return datetime.now(UTC).isoformat()


def encode(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True)


def save_json(path, value):
    with Path(path).open("x", encoding="utf-8") as stream:
        stream.write(json.dumps(value, ensure_ascii=False, indent=2) + "\n")


class ReviewError(Exception):
    def __init__(self, message, status=422, details=None):
        super().__init__(message)
        self.status = status
        self.details = details


class ReviewStore:
    def __init__(self, source, directory):
        self.source = source
        self.directory = Path(directory).resolve()
        if self.directory == source.root or source.root in self.directory.parents:
            raise ValueError("Review workspace must be outside the immutable handoff")
        self.directory.mkdir(parents=True, exist_ok=True)
        self.engine = create_engine(
            "sqlite:///" + (self.directory / "reviews.sqlite3").as_posix(),
            connect_args={"check_same_thread": False, "timeout": 30},
        )
        metadata.create_all(self.engine)
        with self.engine.begin() as connection:
            connection.exec_driver_sql("PRAGMA journal_mode=WAL")
            current = dict(connection.execute(select(workspace)).all())
            expected = {"schema_version": "1", "handoff_fingerprint": source.fingerprint}
            if current and current != expected:
                raise ValueError("Workspace/handoff mismatch; use the matching immutable handoff")
            if not current:
                connection.execute(
                    workspace.insert(), [{"key": k, "value": v} for k, v in expected.items()]
                )

    def snapshots(self):
        with self.engine.connect() as connection:
            return {
                r.question_id: json.loads(r.snapshot) for r in connection.execute(select(reviews))
            }

    def initial(self, question_id):
        return {
            "question_id": question_id,
            "revision": 0,
            "status": "unreviewed",
            "record": copy.deepcopy(self.source.records[question_id]),
            "reviewer": "",
            "reviewer_notes": "",
            "acknowledged_flags": False,
            "updated_at": None,
        }

    def get(self, question_id):
        if question_id not in self.source.records:
            raise ReviewError("Question not found", 404)
        with self.engine.connect() as connection:
            value = connection.execute(
                select(reviews.c.snapshot).where(reviews.c.question_id == question_id)
            ).scalar_one_or_none()
        return json.loads(value) if value else self.initial(question_id)

    def detail(self, question_id):
        result = self.get(question_id)
        original = self.source.records[question_id]
        result.update(
            original=copy.deepcopy(original),
            provenance=self.source.provenance_for(original),
            source_image=self.source.source_image(original),
            flags=self.source.flags(original),
            presentation=self.source.presentation(original),
            handoff_fingerprint=self.source.fingerprint,
            structural_validation=self.source.validate([result["record"]]),
        )
        return result

    def audit(self, question_id):
        self.get(question_id)
        with self.engine.connect() as connection:
            return [
                json.loads(row.snapshot)
                for row in connection.execute(
                    select(history)
                    .where(history.c.question_id == question_id)
                    .order_by(history.c.revision.desc())
                )
            ]

    def save(self, question_id, request):
        if question_id not in self.source.records:
            raise ReviewError("Question not found", 404)
        original = self.source.records[question_id]
        record = request.record.model_dump()
        immutable_errors = self.source.immutable_errors(original, record)
        if immutable_errors:
            raise ReviewError("Source provenance must be preserved", details=immutable_errors)
        validation = self.source.validate([record])
        if request.status == "verified":
            if not validation["valid"]:
                raise ReviewError("Structural validation failed", details=validation)
            if self.source.flags(original) and not request.acknowledged_flags:
                raise ReviewError("Explicit acknowledgement of known flags is required")
            if self.source.flags(original) and not request.reviewer_notes.strip():
                raise ReviewError("Flagged verification requires reviewer notes")
        snapshot = {
            "question_id": question_id,
            "revision": request.revision + 1,
            "record": record,
            "status": request.status,
            "reviewer": request.reviewer.strip(),
            "reviewer_notes": request.reviewer_notes,
            "acknowledged_flags": request.acknowledged_flags,
            "updated_at": now(),
        }
        with self.engine.connect() as connection:
            # Reserve the write before comparing the revision: two tabs cannot both win.
            connection.exec_driver_sql("BEGIN IMMEDIATE")
            try:
                current = connection.execute(
                    select(reviews.c.revision).where(reviews.c.question_id == question_id)
                ).scalar_one_or_none()
                if (current or 0) != request.revision:
                    raise ReviewError(
                        "A newer revision exists; your local changes are retained", 409
                    )
                values = {"revision": snapshot["revision"], "snapshot": encode(snapshot)}
                if current is None:
                    connection.execute(reviews.insert().values(question_id=question_id, **values))
                else:
                    connection.execute(
                        reviews.update()
                        .where(reviews.c.question_id == question_id)
                        .values(**values)
                    )
                connection.execute(history.insert().values(question_id=question_id, **values))
                connection.commit()
            except Exception:
                connection.rollback()
                raise
        return snapshot | {"structural_validation": validation}

    def export(self, mode):
        self.source.verify()
        snapshots = self.snapshots()
        approved = {k: v for k, v in snapshots.items() if v["status"] == "verified"}
        if mode == "complete" and len(approved) != len(self.source.records):
            raise ReviewError(
                "Complete release requires all 115 questions verified",
                details={"verified": len(approved), "required": 115},
            )
        if not approved:
            raise ReviewError("No verified questions; drafts cannot be released")
        selected = sorted(approved, key=lambda k: self.source.records[k]["number"])
        rows = copy.deepcopy([approved[k]["record"] for k in selected])
        for record in rows:
            # Reuse the handoff's delimiter conversion; code remains byte-for-byte text.
            for key in ("text", "ctx", "note", "explanation"):
                if record.get(key) is not None:
                    record[key] = self.source.exporter.mathjax(record[key])
            record["options"] = [self.source.exporter.mathjax(value) for value in record["options"]]
        preflight = self.source.validate(rows)
        if not preflight["valid"]:
            raise ReviewError("Release blocked by validation", details=preflight)
        release_id = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ-") + uuid4().hex[:12]
        parent = self.directory / "exports"
        parent.mkdir(exist_ok=True)
        output = parent / release_id
        args = SimpleNamespace(
            source=self.source.root / "originals/questions_1404.json",
            archive=self.source.root / "originals/konkur1404_COMPLETE.zip",
            select="archive",
            out=output,
        )
        try:
            code = self.source.exporter.export(args)
            if code != 0:
                raise ReviewError("Phase 1 baseline export failed")
            # Preserve generated baseline/provenance before applying approved overlays.
            (output / "exchange.all.json").rename(output / "baseline.exchange.all.json")
            (output / "exchange.import-ready.json").rename(output / "baseline.import-ready.json")
            (output / "validation.json").rename(output / "baseline.validation.json")
            validation = self.source.validate(rows, output)
            save_json(output / "validation.json", validation)
            if not validation["valid"]:
                raise ReviewError("Phase 1 validation rejected release", details=validation)
            save_json(output / "exchange.all.json", rows)
            save_json(output / "exchange.import-ready.json", rows)
            release = {
                "release_id": release_id,
                "created_at": now(),
                "mode": mode,
                "count": len(rows),
                "total_source_questions": 115,
                "handoff_fingerprint": self.source.fingerprint,
                "approval_is_not_structural_validation": True,
                "key_authentication": "Supplied key artifact; not independently authenticated",
                "transformations": ["Phase 1 mathjax(): paired dollars to MathJax delimiters"],
                "approved_reviews": [approved[k] for k in selected],
                "excluded_question_ids": [k for k in self.source.records if k not in approved],
            }
            save_json(output / "release.json", release)
            with (output / "README.txt").open("x", encoding="utf-8") as stream:
                stream.write(
                    f"REVIEW STUDIO RELEASE {release_id}\n"
                    f"Scope: {mode}; {len(rows)} of 115 source questions.\n"
                    "Import ONLY exchange.import-ready.json and books/.\n"
                    "baseline.* files and provenance/quality/source reports describe the "
                    "original full handoff; they are evidence, not a reviewed release.\n"
                    "validation.json checks the selected exchange records. "
                    "release.json and review-history.json record review decisions.\n"
                    "Structural validity does not establish content accuracy or key authenticity.\n"
                )
            save_json(
                output / "review-history.json",
                {
                    k: [
                        entry
                        for entry in self.audit(k)
                        if entry["revision"] <= approved[k]["revision"]
                    ]
                    for k in selected
                },
            )
            save_json(
                output / "checksums.json",
                {
                    p.relative_to(output).as_posix(): digest(p)
                    for p in sorted(output.rglob("*"))
                    if p.is_file()
                },
            )
            # A completed package only becomes downloadable after the ZIP is closed.
            temporary = shutil.make_archive(str(output) + ".building", "zip", output)
            archive = output.with_suffix(".zip")
            Path(temporary).rename(archive)
            return {
                "release_id": release_id,
                "count": len(rows),
                "mode": mode,
                "validation": validation,
                "sha256": digest(archive),
                "download_url": f"/api/studio/exports/{release_id}.zip",
                "package_path": str(archive),
            }
        except ReviewError:
            raise
        except Exception as exc:
            # Keep failed output for diagnosis; never overwrite it on retry.
            raise ReviewError(
                "Export failed; incomplete output retained for diagnosis", 500
            ) from exc
