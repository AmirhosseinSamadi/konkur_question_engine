"""Additive, audited content assets/passages for the historical review workspace."""

import copy
import hashlib
import json
import re
import shutil
import zipfile
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

import pymupdf
from sqlalchemy import Column, Integer, MetaData, String, Table, Text, select

from konkur.review.contract import PLACEHOLDER, ContentQuestion, image_path, validate_content
from konkur.review.quality import assess_content, visual_audit
from konkur.review.source import digest
from konkur.review.store import ReviewError, encode, now, save_json

content_metadata = MetaData()
states = Table(
    "phase2b_state",
    content_metadata,
    Column("kind", String, primary_key=True),
    Column("key", String, primary_key=True),
    Column("revision", Integer, nullable=False),
    Column("snapshot", Text, nullable=False),
)
events = Table(
    "phase2b_history",
    content_metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("kind", String, nullable=False),
    Column("key", String, nullable=False),
    Column("revision", Integer, nullable=False),
    Column("snapshot", Text, nullable=False),
)


class ContentWorkspace:
    def __init__(self, store):
        self.store, self.source = store, store.source
        self.directory = store.directory
        self.image_root = self.directory / "content-images"
        self.image_root.mkdir(exist_ok=True)
        content_metadata.create_all(store.engine)
        with zipfile.ZipFile(self.source.root / "originals/konkur1404_COMPLETE.zip") as archive:
            name = next(
                name for name in archive.namelist() if name.endswith("/questions_1404.json")
            )
            document = json.loads(archive.read(name))
            key = json.loads(archive.read(name.rsplit("/", 1)[0] + "/official_answer_key.json"))
        booklet = document["metadata"]["booklet"]
        if (
            key["booklet"] != booklet
            or key["year"] != document["metadata"]["year"]
            or not re.fullmatch(r"\d+[A-Z]", booklet)
        ):
            raise ValueError("Historical booklet/key mismatch")
        self.booklet_type = booklet[-1]
        self.groups = {"1404-" + group["id"]: group for group in document.get("passages", [])}
        self.group_for = {
            number: group_id
            for group_id, group in self.groups.items()
            for number in group["linked_questions"]
        }
        self.official = {
            qid: {"answer": self.answers(record["answer"]), "booklet_type": self.booklet_type}
            for qid, record in self.source.records.items()
        }
        for qid, record in self.source.records.items():
            if self.official[qid]["answer"] != self.answers(
                key["answers"].get(str(record["number"]))
            ):
                raise ValueError("Legacy exchange differs from supplied official key")
        self.standard = Path(__file__).resolve().parents[3] / "docs/CONTENT_STANDARD.md"

    @staticmethod
    def answers(value):
        return value if isinstance(value, list) else ([] if value is None else [value])

    def _read(self, kind, key, default):
        with self.store.engine.connect() as connection:
            value = connection.execute(
                select(states.c.snapshot).where(states.c.kind == kind, states.c.key == key)
            ).scalar_one_or_none()
        return json.loads(value) if value else copy.deepcopy(default)

    def _write(self, kind, key, revision, value, reviewer):
        if not reviewer.strip():
            raise ReviewError("Reviewer name required")
        snapshot = copy.deepcopy(value) | {
            "revision": revision + 1,
            "reviewer": reviewer.strip(),
            "updated_at": now(),
        }
        with self.store.engine.connect() as connection:
            connection.exec_driver_sql("BEGIN IMMEDIATE")
            try:
                current = connection.execute(
                    select(states.c.revision).where(states.c.kind == kind, states.c.key == key)
                ).scalar_one_or_none()
                if (current or 0) != revision:
                    raise ReviewError("Content revision conflict; local input is retained", 409)
                values = {"revision": snapshot["revision"], "snapshot": encode(snapshot)}
                if current is None:
                    connection.execute(states.insert().values(kind=kind, key=key, **values))
                else:
                    connection.execute(
                        states.update()
                        .where(states.c.kind == kind, states.c.key == key)
                        .values(**values)
                    )
                connection.execute(events.insert().values(kind=kind, key=key, **values))
                connection.commit()
            except Exception:
                connection.rollback()
                raise
        return snapshot

    def history(self, kind, key):
        with self.store.engine.connect() as connection:
            return [
                json.loads(row.snapshot)
                for row in connection.execute(
                    select(events)
                    .where(events.c.kind == kind, events.c.key == key)
                    .order_by(events.c.id.desc())
                )
            ]

    def question(self, qid):
        record = self.store.get(qid)["record"]
        return self._read(
            "question",
            qid,
            {
                "revision": 0,
                "course": None,
                "lang": "english"
                if "زبان" in self.source.provenance[record["number"]]["source_record"]["section"]
                else None,
                "assets": [],
                "reviewer": "",
                "updated_at": None,
            },
        )

    def passage(self, group_id):
        if group_id not in self.groups:
            raise ReviewError("Passage group not found", 404)
        group = self.groups[group_id]
        result = self._read(
            "passage",
            group_id,
            {
                "revision": 0,
                "text": group.get("text"),
                "status": "draft",
                "reviewer": "source artifact (not independently verified)",
                "notes": "",
                "updated_at": None,
            },
        )
        return result | {
            "id": group_id,
            "members": group["linked_questions"],
            "lang": "english",
            "source_images": [
                "source_images/" + part["page_image"] for part in group.get("source_parts", [])
            ],
        }

    def group(self, qid):
        number = self.store.get(qid)["record"]["number"]
        group_id = self.group_for.get(number)
        return self.passage(group_id) if group_id else None

    def token(self, qid):
        group = self.group(qid)
        return hashlib.sha256(
            encode({"content": self.question(qid), "passage": group}).encode()
        ).hexdigest()

    def needs_review(self, qid):
        review = self.store.get(qid)
        approval = self._read("approval", qid, {})
        return not (
            review["status"] == "verified"
            and approval.get("legacy_revision") == review["revision"]
            and approval.get("token") == self.token(qid)
        )

    def approve(self, qid, legacy_revision, token):
        if token != self.token(qid):
            raise ReviewError("Content changed during verification; review again", 409)
        old = self._read("approval", qid, {"revision": 0})
        return self._write(
            "approval",
            qid,
            old["revision"],
            {"legacy_revision": legacy_revision, "token": token},
            self.store.get(qid)["reviewer"],
        )

    def crop_sources(self, qid):
        record = self.source.records[qid]
        refs = [self.source.source_image(record)]
        page = self.source.provenance[record["number"]]["source_record"]["page"]
        page_ref = f"source_images/pages/page_{page:02}.png"
        if page_ref in self.source.assets:
            refs.append(page_ref)
        return [
            {
                "path": ref,
                "width": pymupdf.Pixmap(self.source.assets[ref]).width,
                "height": pymupdf.Pixmap(self.source.assets[ref]).height,
            }
            for ref in refs
        ]

    def detail(self, qid):
        value = self.question(qid)
        projection = self.project(qid)
        return value | {
            "booklet_type": self.booklet_type,
            "passage": self.group(qid),
            "crop_sources": self.crop_sources(qid),
            "needs_review": self.needs_review(qid),
            "contract_record": projection,
            "validation": validate_content([projection], self.image_root, official=self.official),
            "completeness": self.completeness(qid, projection),
        }

    def completeness(self, qid, projection=None):
        return assess_content(
            projection or self.project(qid), self.image_root, reviewed=not self.needs_review(qid)
        )

    def save_metadata(self, qid, request):
        value = self.question(qid)
        number = self.source.records[qid]["number"]
        if (
            "زبان" in self.source.provenance[number]["source_record"]["section"]
            and request.lang != "english"
        ):
            raise ReviewError("Source English questions must retain lang: english")
        value.update(course=request.course, lang=request.lang)
        return self._write("question", qid, request.revision, value, request.reviewer)

    def save_passage(self, group_id, request):
        self.passage(group_id)
        # Validation is separate from saving an imperfect draft.
        qid = f"ce-msc-1404-{self.groups[group_id]['linked_questions'][0]}"
        candidate = self.project(qid, self.source.records[qid])
        candidate["passage"] = request.text
        validation = validate_content([candidate], self.image_root, official=self.official)
        if request.status == "verified" and (not request.text or not validation["valid"]):
            raise ReviewError(
                "Passage verification requires valid nonempty text", details=validation
            )
        value = {"text": request.text, "status": request.status, "notes": request.notes}
        saved = self._write("passage", group_id, request.revision, value, request.reviewer)
        return saved | {"validation": validation}

    def crop(self, qid, request):
        allowed = {value["path"] for value in self.crop_sources(qid)}
        if request.source not in allowed:
            raise ReviewError("Crop source is not an original reference for this question")
        path = self.source.assets[request.source]
        if digest(path) != self.source.checksums["export/" + request.source]:
            raise ReviewError("Original source image checksum changed", 409)
        original = pymupdf.Pixmap(path)
        x, y, width, height = request.x, request.y, request.width, request.height
        if (
            x < 0
            or y < 0
            or width < 1
            or height < 1
            or x + width > original.width
            or y + height > original.height
        ):
            raise ReviewError("Crop rectangle is outside the source image")
        clip = pymupdf.IRect(x, y, x + width, y + height)
        pixmap = pymupdf.Pixmap(original.colorspace, clip, original.alpha)
        pixmap.copy(original, clip)
        pixmap.set_origin(0, 0)
        if pixmap.width > 1200:
            pixmap = pymupdf.Pixmap(pixmap, 1200, max(1, round(1200 * height / width)))
        data = pixmap.tobytes("png")
        checksum = hashlib.sha256(data).hexdigest()
        value = self.question(qid)
        for index, asset in enumerate(value["assets"]):
            if asset["sha256"] == checksum:
                if asset["alt"] != request.alt:
                    asset["alt"] = request.alt
                    self._write("question", qid, request.revision, value, request.reviewer)
                return {
                    "asset": asset,
                    "index": index,
                    "content": self.detail(qid),
                    "existing": True,
                }
        relative = f"{getattr(self.source, 'asset_prefix', '1404')}/{qid}-{checksum[:20]}.png"
        target = image_path(self.image_root, relative)
        target.parent.mkdir(parents=True, exist_ok=True)
        try:
            with target.open("xb") as stream:
                stream.write(data)
        except FileExistsError:
            if digest(target) != checksum:
                raise ReviewError("Content-addressed asset collision", 409) from None
        asset = {
            "path": relative,
            "sha256": checksum,
            "width": pixmap.width,
            "height": pixmap.height,
            "alt": request.alt,
            "source": request.source,
            "source_sha256": digest(path),
            "source_rect_pixels": [x, y, width, height],
            "created_by": request.reviewer,
            "created_at": now(),
        }
        value["assets"].append(asset)
        self._write("question", qid, request.revision, value, request.reviewer)
        return {
            "asset": asset,
            "index": len(value["assets"]) - 1,
            "content": self.detail(qid),
            "existing": False,
        }

    def save_alt(self, qid, index, request):
        value = self.question(qid)
        if not 0 <= index < len(value["assets"]):
            raise ReviewError("Content asset not found", 404)
        value["assets"][index]["alt"] = request.alt
        return self._write("question", qid, request.revision, value, request.reviewer)

    def asset_path(self, relative):
        target = image_path(self.image_root, relative)
        with self.store.engine.connect() as connection:
            values = [
                json.loads(row.snapshot)
                for row in connection.execute(select(states).where(states.c.kind == "question"))
            ]
        asset = next(
            (
                asset
                for value in values
                for asset in value.get("assets", [])
                if asset["path"] == relative
            ),
            None,
        )
        if not asset or not target.is_file():
            raise ReviewError("Content asset not found", 404)
        if digest(target) != asset["sha256"]:
            raise ReviewError("Content asset checksum mismatch", 409)
        return target

    def project(self, qid, record=None):
        raw = copy.deepcopy(record or self.store.get(qid)["record"])
        content = self.question(qid)
        roles = self.source.presentation(self.source.records[qid])["images"]

        def remove_reference(match):
            return "" if roles.get(match[2], {}).get("role") == "source_reference" else match[0]

        raw["text"] = re.sub(
            r"<img\b[^>]*\bsrc=([\"'])([^\"']+)\1[^>]*>", remove_reference, raw["text"], flags=re.I
        )
        fields = ["text", "explanation", "note"]
        referenced = []
        for value in [raw.get(key) or "" for key in fields] + raw["options"]:
            for index in map(int, PLACEHOLDER.findall(value)):
                if index not in referenced:
                    referenced.append(index)
        images, mapping = [], {}
        for index in referenced:
            if index < len(content["assets"]):
                mapping[index] = len(images)
                images.append(content["assets"][index]["path"])

        def convert(value):
            if value is None:
                return None
            value = PLACEHOLDER.sub(
                lambda m: "{{img:" + str(mapping.get(int(m[1]), int(m[1]))) + "}}", value
            )
            return self.source.exporter.mathjax(value)

        group = self.group(qid)
        return {
            "field": raw["field"],
            "level": raw["level"],
            "year": raw["year"],
            "booklet_type": self.booklet_type,
            "number": raw["number"],
            "course": content["course"],
            "chapter": raw["chapter"],
            "text": convert(raw["text"]),
            "code": raw.get("code") or None,
            "options": [convert(value) for value in raw["options"]],
            "answer": self.answers(raw["answer"]),
            "key_status": raw["key_status"],
            "explanation": convert(raw.get("explanation")),
            "note": convert(raw.get("note")) or None,
            "passage": group["text"] if group else None,
            "lang": content["lang"],
            "images": images,
            "authored": False,
        }

    def complete_scope(self):
        return set(self.source.records)

    def package(self, mode):
        self.source.verify()
        qids = list(self.source.records)
        excluded = {}
        if getattr(self.source, "generic", False):
            qids, excluded = self.eligible()
        tokens = {qid: self.token(qid) for qid in qids}
        revisions = {qid: self.store.get(qid)["revision"] for qid in qids}
        if mode != "draft":
            qids = [qid for qid in qids if not self.needs_review(qid)]
            if mode == "complete" and set(qids) != self.complete_scope():
                raise ReviewError(
                    "Complete reviewed package requires every source record complete and approved"
                )
        if not qids:
            raise ReviewError(
                "No eligible questions for this export mode", details={"excluded": excluded}
            )
        rows = [self.project(qid) for qid in qids]
        provenance = {
            "standard_sha256": digest(self.standard),
            "handoff_fingerprint": self.source.fingerprint,
            "original_records": [
                self.source.provenance_for(self.source.records[qid]) for qid in qids
            ],
            "reviews": {qid: self.store.audit(qid) for qid in qids},
            "content": {qid: self.question(qid) for qid in qids},
            "content_history": {qid: self.history("question", qid) for qid in qids},
            "passages": {group_id: self.passage(group_id) for group_id in self.groups},
            "passage_history": {
                group_id: self.history("passage", group_id) for group_id in self.groups
            },
            "alt_text_policy": "Alt text is provenance; official images remain path strings",
            "visual_source_audit": visual_audit(),
            "excluded_incomplete_candidates": excluded,
        }
        if getattr(self.source, "generic", False):
            provenance["visual_source_audit"] = {
                "method": "Source visual completeness awaits human review",
                "questions": {},
            }
        for qid in qids:
            if self.token(qid) != tokens[qid] or self.store.get(qid)["revision"] != revisions[qid]:
                raise ReviewError(
                    "Content changed while packaging; retry for a coherent snapshot", 409
                )
        reviewed_ids = {qid for qid in qids if not self.needs_review(qid)}
        report = validate_content(
            rows,
            self.image_root,
            official=self.official,
            reviewed_ids=reviewed_ids,
            source_audit=not getattr(self.source, "generic", False),
        )
        if not report["valid"]:
            raise ReviewError(
                "CONTENT_STANDARD validation failed; drafts remain saved", details=report
            )
        assessments = (
            (self.completeness(qid) for qid in qids)
            if getattr(self.source, "generic", False)
            else report["content_completeness"].values()
        )
        if mode != "draft" and any(value["status"] != "content-complete" for value in assessments):
            raise ReviewError("Reviewed export requires complete source content", details=report)
        version = "content-" + datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ-") + uuid4().hex[:12]
        output = self.directory / "packages" / version
        output.mkdir(parents=True, exist_ok=False)
        for row in rows:
            for relative in row["images"]:
                original = self.asset_path(relative)
                target = image_path(output / "images", relative)
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(original, target)
        (output / "images").mkdir(exist_ok=True)
        final = validate_content(
            rows,
            output / "images",
            official=self.official,
            reviewed_ids=reviewed_ids,
            source_audit=not getattr(self.source, "generic", False),
        )
        for qid in qids:
            group = (self.group(qid) or {}).get("id")
            if group and provenance["passages"][group]["status"] != "verified":
                final["warnings"].append(
                    {
                        "id": qid,
                        "message": "Shared passage missing or still an unverified transcription",
                    }
                )
            if self.source.flags(self.source.records[qid]):
                final["warnings"].append(
                    {
                        "id": qid,
                        "message": "Known source flags remain; no automatic content approval",
                    }
                )
        if not final["valid"]:
            raise ReviewError("Copied package assets failed validation", details=final)
        if excluded:
            final["warnings"].append(
                {
                    "message": "Incomplete/duplicate candidates excluded; retained in workspace",
                    "candidate_ids": list(excluded),
                }
            )
        save_json(output / "questions.json", rows)
        save_json(output / "exchange.import-ready.json", rows)
        save_json(output / "validation.json", final)
        save_json(
            output / "visual-audit.json",
            {
                "method": visual_audit()["method"],
                "content_accuracy_verified": False,
                "questions": {
                    qid: provenance["visual_source_audit"]["questions"].get(qid, {})
                    | {"assessment": self.completeness(qid)}
                    for qid in qids
                },
            },
        )
        save_json(output / "content-question.schema.json", ContentQuestion.model_json_schema())
        save_json(
            output / "import-policy.json",
            {
                "publication_status": "draft",
                "mode": mode,
                "review_is_not_publication": True,
                "ids": [ContentQuestion.model_validate(row).stable_id for row in rows],
                "d12_requires_draft": final["d12_requires_draft"],
                "content_accuracy_verified": False,
            },
        )
        save_json(output / "provenance.json", provenance)
        with (output / "README.txt").open("x", encoding="utf-8") as stream:
            stream.write(
                "CONTENT_STANDARD historical question package.\n"
                "Import questions.json OR exchange.import-ready.json, never both.\n"
                "Images root: images/. All imports are drafts; no publication is performed.\n"
                "Read validation.json and provenance.json before treating content as reviewed.\n"
                "explanation:null is valid for draft import (D-12). No invented explanations.\n"
            )
        save_json(
            output / "checksums.json",
            {
                path.relative_to(output).as_posix(): digest(path)
                for path in sorted(output.rglob("*"))
                if path.is_file()
            },
        )
        temporary = shutil.make_archive(str(output) + ".building", "zip", output)
        archive = output.with_suffix(".zip")
        Path(temporary).rename(archive)
        return {
            "release_id": version,
            "count": len(rows),
            "excluded_count": len(excluded),
            "validation": final,
            "package_path": str(archive),
            "sha256": digest(archive),
            "download_url": f"/api/studio/packages/{version}.zip",
        }
