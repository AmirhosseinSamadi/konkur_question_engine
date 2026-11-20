"""Immutable candidate sources adapted to the existing ReviewStore/history tables.

Only this registry is new: incomplete OCR drafts are not canonical question records.
The segmentation package and evaluation annotations are not dependencies.
"""

import copy
import hashlib
import html
import json
import math
import shutil
import sqlite3
from collections import Counter
from contextlib import closing
from pathlib import Path
from uuid import uuid4

import pymupdf
from sqlalchemy import Column, MetaData, String, Table, Text, select

from konkur.review.candidate_schemas import CandidateDraft, ExamMetadata
from konkur.review.contract import TEX, validate_content
from konkur.review.source import digest, load
from konkur.review.store import ReviewError, ReviewStore, encode, now, save_json

registry = MetaData()
imports = Table(
    "candidate_imports",
    registry,
    Column("id", String, primary_key=True),
    Column("receipt", Text, nullable=False),
)
candidates = Table(
    "candidate_sources",
    registry,
    Column("id", String, primary_key=True),
    Column("candidate_id", String, nullable=False, unique=True),
    Column("payload_sha256", String, nullable=False),
    Column("batch_id", String, nullable=False),
    Column("original", Text, nullable=False),
    Column("draft", Text, nullable=False),
    Column("references", Text, nullable=False),
)


def sha(value):
    return hashlib.sha256(encode(value).encode("utf-8")).hexdigest()


def draft_id(candidate_id):
    # Arbitrary annotation/candidate labels are never interpreted as exam numbers.
    return "draft-" + hashlib.sha256(candidate_id.encode("utf-8")).hexdigest()


def escaped(text):
    # OCR is plain prose, not trusted HTML. Keep explicit MathJax spans byte-for-byte:
    # the receiving contract requires literal comparisons inside TeX. Preview uses
    # textContent for math and the existing validator rejects active TeX extensions.
    parts, start = [], 0
    for match in TEX.finditer(text):
        parts.extend(
            [html.escape(text[start : match.start()], quote=False).replace("\n", "<br>"), match[0]]
        )
        start = match.end()
    parts.append(html.escape(text[start:], quote=False).replace("\n", "<br>"))
    return "".join(parts)


def initial_record(candidate, exam):
    fragment = candidate.get("contract_fragment") or {}
    return CandidateDraft.model_validate(
        {
            **{k: v for k, v in exam.items() if k != "booklet_type"},
            "candidate_id": candidate["id"],
            "number": candidate.get("number"),
            "chapter": None,
            "text": escaped(candidate["statement"]),
            "code": None,
            "options": [escaped(option["text"]) for option in candidate["options"]],
            "option_positions": [option["position"] for option in candidate["options"]],
            "answer": [],
            "key_status": "unresolved",
            "explanation": None,
            "note": None,
            "ctx": fragment.get("passage"),
            "images": [],
        }
    ).model_dump()


def project_draft(record, exam, course=None, lang=None, images=()):
    positions = record["option_positions"]
    options = record["options"]
    if sorted(positions) == [1, 2, 3, 4]:
        options = [text for _, text in sorted(zip(positions, options, strict=True))]
    return {
        **exam,
        **{
            key: record.get(key)
            for key in (
                "number",
                "chapter",
                "text",
                "code",
                "explanation",
                "note",
            )
        },
        "course": course,
        "options": options,
        "answer": record["answer"],
        "key_status": record["key_status"],
        "passage": record.get("ctx"),
        "lang": lang,
        "images": list(images),
        "authored": False,
    }


def atomic_blob(source, root, expected):
    """Content addressed, exclusive writes. Failures leave recoverable unreferenced files."""
    extension = source.suffix.lower()
    target = root / "files" / (expected + extension)
    target.parent.mkdir(parents=True, exist_ok=True)
    if target.exists():
        if digest(target) != expected:
            raise ValueError("Stored immutable blob checksum mismatch")
        return target.relative_to(root).as_posix()
    temporary = target.with_name(target.name + ".pending-" + uuid4().hex)
    shutil.copyfile(source, temporary)
    if digest(temporary) != expected:
        raise ValueError("Source changed while copying; no candidates committed")
    try:
        temporary.rename(target)
    except FileExistsError:
        if digest(target) != expected:
            raise ValueError("Concurrent immutable blob collision") from None
    return target.relative_to(root).as_posix()


def initialize(directory, metadata, pdf, official_key=None):
    directory, pdf = Path(directory).resolve(), Path(pdf).resolve()
    exam = ExamMetadata.model_validate(metadata).model_dump()
    if directory.exists():
        raise ValueError("Workspace already exists; initialization never replaces data")
    if directory == pdf or directory in pdf.parents:
        raise ValueError("Workspace must not contain the original PDF")
    with pymupdf.open(pdf) as document:
        if document.needs_pass or not document.is_pdf or not len(document):
            raise ValueError("A readable, unencrypted source PDF is required")
        pages = [[page.rect.width, page.rect.height] for page in document]
    stage = directory.with_name(directory.name + ".initializing-" + uuid4().hex)
    root = stage / "source"
    root.mkdir(parents=True, exist_ok=False)
    checksum = digest(pdf)
    manifest = {
        "schema_version": "review-candidates/1",
        "exam": exam,
        "created_at": now(),
        "source_pdf": {
            "original_path": str(pdf),
            "sha256": checksum,
            "path": atomic_blob(pdf, root, checksum),
            "pages_points": pages,
        },
        "official_key": None,
    }
    if official_key:
        key = Path(official_key).resolve()
        key_sha = digest(key)
        manifest["official_key"] = {
            "original_path": str(key),
            "sha256": key_sha,
            "path": atomic_blob(key, root, key_sha),
            "role": "unverified_reference_only",
            "answers_applied": False,
        }
    save_json(root / "exam.json", manifest)
    _initialize_store(stage)
    # Close SQLite handles before the Windows directory rename.
    stage.rename(directory)
    return manifest


def _initialize_store(directory):
    # Used only while constructing an isolated, unpublished workspace.
    source = CandidateSource(directory, empty=True)
    store = ReviewStore(source, directory)
    registry.create_all(store.engine)
    store.engine.dispose()


class CandidateSource:
    generic = True

    def __init__(self, directory, *, empty=False):
        self.directory = Path(directory).resolve()
        self.root = self.directory / "source"
        self.manifest = load(self.root / "exam.json")
        if self.manifest["schema_version"] != "review-candidates/1":
            raise ValueError("Unsupported candidate workspace")
        self.exam = ExamMetadata.model_validate(self.manifest["exam"]).model_dump()
        self.fingerprint = sha(self.manifest)
        self.asset_prefix = str(self.exam["year"])
        self.records, self.entries, self.assets, self.checksums = {}, {}, {}, {}
        self.content = None
        if not empty:
            self.reload()

    def reload(self):
        uri = (self.directory / "reviews.sqlite3").as_uri() + "?mode=ro"
        with closing(sqlite3.connect(uri, uri=True)) as connection:
            rows = connection.execute(
                'SELECT id, original, draft, "references", batch_id '
                "FROM candidate_sources ORDER BY rowid"
            ).fetchall()
        records, entries, assets, checksums = {}, {}, {}, {}
        for qid, raw, draft, refs, batch in rows:
            refs = json.loads(refs)
            entries[qid] = {"candidate": json.loads(raw), "references": refs, "batch_id": batch}
            records[qid] = json.loads(draft)
            for ref in refs:
                path = self.safe(ref["path"])
                assets[ref["path"]] = path
                checksums["export/" + ref["path"]] = ref["sha256"]
        self.records, self.entries, self.assets, self.checksums = (
            records,
            entries,
            assets,
            checksums,
        )

    def safe(self, name):
        target = (self.root / name).resolve()
        target.relative_to(self.root)
        if Path(name).is_absolute() or ".." in Path(name).parts:
            raise ValueError("Unsafe immutable source path")
        return target

    def verify(self):
        for name, value in self.checksums.items():
            if digest(self.safe(name.removeprefix("export/"))) != value:
                raise ReviewError("Source reference checksum mismatch", 409)
        for key in ("source_pdf", "official_key"):
            value = self.manifest.get(key)
            if value and digest(self.safe(value["path"])) != value["sha256"]:
                raise ReviewError("Immutable source artifact checksum mismatch", 409)
        uri = (self.directory / "reviews.sqlite3").as_uri() + "?mode=ro"
        with closing(sqlite3.connect(uri, uri=True)) as connection:
            for (raw,) in connection.execute("SELECT receipt FROM candidate_imports"):
                receipt = json.loads(raw)
                if digest(self.safe(receipt["candidate_document"])) != receipt["input_sha256"]:
                    raise ReviewError("Original candidate document checksum mismatch", 409)

    def provenance_for(self, record):
        entry = self.entries[draft_id(record["candidate_id"])]
        candidate = entry["candidate"]
        return {
            **copy.deepcopy(entry),
            "pdf": self.manifest["source_pdf"],
            "source_record": {"section": "OCR candidate", "page": candidate["source_pages"][0]},
            "candidate_id_is_not_question_number": True,
        }

    def source_image(self, record):
        refs = self.entries[draft_id(record["candidate_id"])]["references"]
        return refs[0]["path"]

    def presentation(self, record):
        return {"images": {}}

    def flags(self, record):
        candidate = self.entries[draft_id(record["candidate_id"])]["candidate"]
        warnings = ["OCR text, boundaries, numbering and visual completeness are unverified"]
        warnings.extend(candidate.get("warnings", []))
        for option in candidate.get("options", []):
            warnings.extend(
                f"Option {option['position']}: {warning}" for warning in option.get("warnings", [])
            )
        return [{"kind": "known_flag", "detail": warning} for warning in warnings]

    def immutable_errors(self, original, record):
        keys = ("candidate_id", "field", "level", "year", "images", "answer", "key_status")
        return [
            f"Immutable candidate source/key field: {key}"
            for key in keys
            if original[key] != record.get(key)
        ]

    def validate(self, records, assets=None):
        rows, errors = [], []
        for index, record in enumerate(records):
            qid = draft_id(record["candidate_id"])
            if sorted(record["option_positions"]) != [1, 2, 3, 4]:
                errors.append(
                    {"record": index, "message": "Exactly four distinct option slots needed"}
                )
            rows.append(
                self.content.project(qid, record)
                if self.content
                else project_draft(record, self.exam)
            )
        report = validate_content(
            rows, assets or self.directory / "content-images", source_audit=False
        )
        report["errors"].extend(errors)
        report["valid"] = not report["errors"]
        report["structurally_valid"] = report["valid"]
        return report


def inspect_import(source, path):
    """Read-only preflight; no SQLite writes, staging directories or annotations."""
    path = Path(path).resolve()
    document = load(path)
    if document.get("schema_version") != "question-candidates/1":
        raise ValueError("Expected question-candidates/1")
    pdf_sha = source.manifest["source_pdf"]["sha256"]
    if document.get("source", {}).get("sha256") != pdf_sha:
        raise ValueError("Candidates belong to a different source PDF")
    if digest(source.safe(source.manifest["source_pdf"]["path"])) != pdf_sha:
        raise ValueError("Workspace PDF checksum mismatch")
    pages = source.manifest["source_pdf"]["pages_points"]
    page_images = {value["page"]: value for value in document.get("page_evidence", [])}
    seen, plans, errors = set(), [], []
    for candidate in document.get("candidates", []):
        label = candidate.get("id")
        try:
            if not isinstance(label, str) or not label or label in seen:
                raise ValueError("Missing or duplicate candidate identifier")
            seen.add(label)
            raw = initial_record(candidate, source.exam)
            candidate_pages = candidate["source_pages"]
            if not candidate_pages or any(
                type(p) is not int or not 1 <= p <= len(pages) for p in candidate_pages
            ):
                raise ValueError("Invalid source pages")
            spans = candidate.get("source_spans") or candidate.get("source_regions") or []
            if not spans:
                raise ValueError("Missing question source coordinates")
            refs = []
            for evidence in candidate.get("source_evidence", []):
                if evidence.get("pdf_sha256") != pdf_sha:
                    raise ValueError("Source crop PDF checksum mismatch")
                relative = Path(evidence["path"])
                target = (path.parent / relative).resolve()
                target.relative_to(path.parent)
                if relative.is_absolute() or ".." in relative.parts:
                    raise ValueError("Source crop path escapes candidate directory")
                refs.append({**evidence, "original_path": str(target), "kind": "candidate_crop"})
            for page in candidate_pages:
                if page in page_images:
                    evidence = page_images[page]
                    refs.append(
                        {
                            **evidence,
                            "original_path": str(Path(evidence["image"]).resolve()),
                            "kind": "source_page",
                        }
                    )
            if not refs:
                raise ValueError("No source image available; supply source_evidence/page_evidence")
            for span in [
                *spans,
                *candidate.get("source_regions", []),
                *(s for option in candidate["options"] for s in option.get("source_spans", [])),
                *refs,
            ]:
                page = span["page"]
                if type(page) is not int or page not in candidate_pages:
                    raise ValueError("Source region page is outside candidate pages")
                box = span.get("bbox_points")
                if box is None and span in refs and span["kind"] == "source_page":
                    continue
                if (
                    not isinstance(box, list)
                    or len(box) != 4
                    or any(type(n) not in (int, float) or not math.isfinite(n) for n in box)
                    or not (0 <= box[0] < box[2] <= pages[page - 1][0] + 0.5)
                    or not (0 <= box[1] < box[3] <= pages[page - 1][1] + 0.5)
                ):
                    raise ValueError("Missing or invalid PDF-point bounding box")
            for ref in refs:
                image = Path(ref["original_path"])
                if image.suffix.lower() not in (".png", ".webp"):
                    raise ValueError("Only PNG/WebP source references are supported")
                if digest(image) != ref["sha256"]:
                    raise ValueError("Source image checksum mismatch")
                pix = pymupdf.Pixmap(image)
                ref.update(width=pix.width, height=pix.height)
            checksum = sha(candidate)
            qid = draft_id(label)
            existing = source.entries.get(qid)
            action = "add"
            if existing:
                action = "unchanged" if sha(existing["candidate"]) == checksum else "conflict"
            plans.append(
                {
                    "id": qid,
                    "candidate_id": label,
                    "action": action,
                    "payload_sha256": checksum,
                    "original": candidate,
                    "draft": raw,
                    "references": refs,
                }
            )
        except (ValueError, KeyError, TypeError, OSError, RuntimeError) as exc:
            errors.append({"candidate_id": label, "error": str(exc)})
    if not document.get("candidates"):
        errors.append({"error": "No candidates supplied"})
    counts = Counter(plan["action"] for plan in plans)
    numbers = {}
    for qid, record in source.records.items():
        numbers[qid] = (record["candidate_id"], record["number"])
    for row in plans:
        numbers[row["id"]] = (row["candidate_id"], row["draft"]["number"])
    detected = Counter(number for _, number in numbers.values() if number is not None)
    report = {
        "valid": not errors and not counts["conflict"],
        "dry_run": True,
        "input_sha256": digest(path),
        "input_path": str(path),
        "counts": dict(counts),
        "errors": errors,
        "items": [{k: row[k] for k in ("id", "candidate_id", "action")} for row in plans],
        "official_answers_applied": 0,
        "auto_approved": 0,
        "warnings": {
            "duplicate_detected_numbers": {
                str(number): [label for label, value in numbers.values() if value == number]
                for number, count in detected.items()
                if count > 1
            },
            "missing_detected_number": [
                label for label, number in numbers.values() if number is None
            ],
            "number_is_unverified_ocr_evidence_not_candidate_identity": True,
        },
    }
    return report, plans


def import_candidates(directory, path, *, dry_run=False):
    source = CandidateSource(directory)
    report, plans = inspect_import(source, path)
    if dry_run or not report["valid"]:
        return report
    additions = [row for row in plans if row["action"] == "add"]
    if not additions:
        return report | {"dry_run": False, "committed": 0}
    receipt_id = "import-" + uuid4().hex
    receipts = source.directory / "import-receipts"
    receipts.mkdir(exist_ok=True)
    store = ReviewStore(source, directory)
    try:
        # Fully prepare immutable evidence BEFORE publishing any row. Failed receipts
        # and unreferenced blobs are retained for diagnosis; retry is safe.
        batch_path = atomic_blob(Path(path), source.root, report["input_sha256"])
        for row in additions:
            for ref in row["references"]:
                ref["path"] = atomic_blob(Path(ref["original_path"]), source.root, ref["sha256"])
        receipt = report | {
            "dry_run": False,
            "batch_id": receipt_id,
            "created_at": now(),
            "candidate_document": batch_path,
            "committed": len(additions),
        }
        with store.engine.connect() as connection:
            connection.exec_driver_sql("BEGIN IMMEDIATE")
            try:
                for row in additions:
                    existing = connection.execute(
                        select(candidates.c.payload_sha256).where(candidates.c.id == row["id"])
                    ).scalar_one_or_none()
                    if existing:
                        raise ReviewError("Concurrent import detected; retry dry-run", 409)
                    connection.execute(
                        candidates.insert().values(
                            id=row["id"],
                            candidate_id=row["candidate_id"],
                            payload_sha256=row["payload_sha256"],
                            batch_id=receipt_id,
                            original=encode(row["original"]),
                            draft=encode(row["draft"]),
                            references=encode(row["references"]),
                        )
                    )
                connection.execute(imports.insert().values(id=receipt_id, receipt=encode(receipt)))
                connection.commit()
            except Exception:
                connection.rollback()
                raise
        return receipt
    except Exception as exc:
        save_json(
            receipts / (receipt_id + ".failed.json"),
            {
                "batch_id": receipt_id,
                "error": str(exc),
                "input": report,
                "recovery": "No partial batch is visible. Fix the cause and repeat dry-run/import.",
            },
        )
        raise
    finally:
        store.engine.dispose()
