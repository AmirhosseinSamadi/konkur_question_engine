"""Durable local queue and content-addressed PDF upload storage."""

import hashlib
import json
import re
import sqlite3
import time
from contextlib import contextmanager
from pathlib import Path
from typing import Literal
from uuid import uuid4

import pymupdf
from pydantic import BaseModel, ConfigDict, Field

from konkur.review.candidate_schemas import ExamMetadata
from konkur.review.store import now

HASH = r"^[0-9a-f]{64}$"
MAX_UPLOAD = 80 * 1024 * 1024
MAX_PAGES = 250


class Registration(ExamMetadata):
    exam_pdf: str = Field(pattern=HASH)
    key_pdf: str | None = Field(default=None, pattern=HASH)
    pages: str = Field(default="", max_length=1500, pattern=r"^[0-9, -]*$")
    key_pages: str = Field(default="", max_length=1500, pattern=r"^[0-9, -]*$")
    vision: bool = False


class Action(BaseModel):
    model_config = ConfigDict(extra="forbid")
    action: Literal["cancel", "resume", "continue_local"]


class JobError(Exception):
    def __init__(self, code: str, status: int = 422):
        self.code, self.status = code, status
        super().__init__(code)


def pdf_page_count(path: Path) -> int:
    try:
        with pymupdf.open(path) as doc:
            if not doc.is_pdf or doc.needs_pass or not 1 <= len(doc) <= MAX_PAGES:
                raise JobError("invalid_pdf")
            for page in doc:
                if not 1 <= page.rect.width <= 1800 or not 1 <= page.rect.height <= 1800:
                    raise JobError("unsupported_page_size")
            return len(doc)
    except (RuntimeError, ValueError, OSError) as exc:
        raise JobError("invalid_pdf") from exc


def parse_pages(spec: str, total: int) -> list[int]:
    if not spec.strip():
        return list(range(1, total + 1))
    pages: list[int] = []
    for value in spec.split(","):
        if not re.fullmatch(r"\s*\d{1,3}(?:\s*-\s*\d{1,3})?\s*", value):
            raise JobError("invalid_page_selection")
        ends = [int(v) for v in value.split("-")]
        if not 1 <= ends[0] <= ends[-1] <= total:
            raise JobError("invalid_page_selection")
        pages.extend(range(ends[0], ends[-1] + 1))
    if len(pages) != len(set(pages)):
        raise JobError("invalid_page_selection")
    return sorted(pages)


class Jobs:
    def __init__(self, root: Path):
        self.root = root.resolve()
        self.root.mkdir(parents=True, exist_ok=True)
        (self.root / "uploads").mkdir(exist_ok=True)
        (self.root / "exams").mkdir(exist_ok=True)
        self.db = self.root / "jobs.sqlite3"
        with self.connect() as db:
            db.execute("PRAGMA journal_mode=WAL")
            version = db.execute("PRAGMA user_version").fetchone()[0]
            if version not in (0, 1):
                raise JobError("unsupported_job_database")
            db.execute(
                "CREATE TABLE IF NOT EXISTS jobs (id TEXT PRIMARY KEY, created TEXT NOT NULL, "
                "state TEXT NOT NULL, body TEXT NOT NULL)"
            )
            db.execute("PRAGMA user_version=1")

    @contextmanager
    def connect(self):
        db = sqlite3.connect(self.db, timeout=20)
        try:
            with db:
                yield db
        finally:
            db.close()

    def upload_path(self, checksum: str) -> Path:
        if not re.fullmatch(HASH, checksum):
            raise JobError("unknown_upload", 404)
        path = self.root / "uploads" / (checksum + ".pdf")
        if not path.is_file() or path.is_symlink():
            raise JobError("unknown_upload", 404)
        return path

    def register(self, body: Registration, profile: str):
        count = pdf_page_count(self.upload_path(body.exam_pdf))
        key_hash = body.key_pdf or (body.exam_pdf if body.key_pages else None)
        key_pages = (
            parse_pages(body.key_pages, pdf_page_count(self.upload_path(key_hash)))
            if key_hash
            else []
        )
        pages = parse_pages(body.pages, count)
        if key_hash == body.exam_pdf:
            pages = [n for n in pages if n not in key_pages]
        if not pages:
            raise JobError("invalid_page_selection")
        spec = {
            "exam": body.model_dump(include={"field", "level", "year", "booklet_type"}),
            "pdf_sha256": body.exam_pdf,
            "key_sha256": key_hash,
            "pages": pages,
            "key_pages": key_pages,
            "vision": body.vision,
            "profile": profile,
        }
        job_id = hashlib.sha256(json.dumps(spec, sort_keys=True).encode()).hexdigest()[:32]
        value = {
            "id": job_id,
            **spec,
            "state": "queued",
            "created": now(),
            "stage": "upload",
            "checkpoints": {},
            "progress": {},
            "metrics": {},
            "error": None,
            "cancel_requested": False,
            "local_only": not body.vision,
            "attempts": 0,
        }
        with self.connect() as db:
            db.execute(
                "INSERT OR IGNORE INTO jobs VALUES (?, ?, 'queued', ?)",
                (job_id, value["created"], json.dumps(value)),
            )
        return self.get(job_id)

    def workspace(self, job_id: str) -> Path:
        return self.root / "exams" / self.get(job_id)["id"]

    def work(self, job_id: str) -> Path:
        return self.root / "work" / self.get(job_id)["id"]

    @staticmethod
    def _get(db, job_id):
        row = db.execute("SELECT body FROM jobs WHERE id=?", (job_id,)).fetchone()
        if not row:
            raise JobError("unknown_exam", 404)
        return json.loads(row[0])

    @staticmethod
    def _save(db, value):
        db.execute(
            "UPDATE jobs SET state=?, body=? WHERE id=?",
            (value["state"], json.dumps(value, ensure_ascii=False), value["id"]),
        )

    def get(self, job_id):
        with self.connect() as db:
            return self._get(db, job_id)

    def list(self):
        with self.connect() as db:
            return [
                json.loads(row[0])
                for row in db.execute("SELECT body FROM jobs ORDER BY created DESC, id")
            ]

    def update(self, job_id, **changes):
        with self.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            value = self._get(db, job_id)
            value.update(changes)
            self._save(db, value)
            return value

    def recover_interrupted(self):
        with self.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            for (job_id,) in db.execute("SELECT id FROM jobs WHERE state='running'").fetchall():
                value = self._get(db, job_id)
                value.update(state="cancelled" if value["cancel_requested"] else "interrupted")
                self._save(db, value)

    def claim(self):
        with self.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute(
                "SELECT body FROM jobs WHERE state='queued' ORDER BY created, id LIMIT 1"
            ).fetchone()
            if row:
                value = json.loads(row[0])
                value.update(state="running", attempts=value["attempts"] + 1)
                self._save(db, value)
                return value
        return None

    def action(self, job_id, action):
        with self.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            value = self._get(db, job_id)
            if action == "cancel" and value["state"] in ("queued", "running"):
                value["cancel_requested"] = True
                if value["state"] == "queued":
                    value["state"] = "cancelled"
            elif action in ("resume", "continue_local") and value["state"] in (
                "cancelled",
                "interrupted",
                "failed",
                "provider_paused",
            ):
                if action == "continue_local":
                    value["local_only"] = True
                elif value.get("retry_at", 0) > time.time():
                    raise JobError("vision_retry_after_pending", 409)
                value.update(state="queued", cancel_requested=False, error=None)
            else:
                raise JobError("action_conflict", 409)
            self._save(db, value)
            return value

    def put_pdf(self, source: Path, checksum: str):
        if not re.fullmatch(HASH, checksum):
            raise JobError("invalid_checksum")
        if source.stat().st_size > MAX_UPLOAD:
            raise JobError("upload_too_large", 413)
        with source.open("rb") as stream:
            actual = hashlib.file_digest(stream, "sha256").hexdigest()
        if actual != checksum:
            raise JobError("checksum_mismatch")
        count = pdf_page_count(source)
        target = self.root / "uploads" / (checksum + ".pdf")
        if not target.exists():
            try:
                source.rename(target)
            except FileExistsError:
                pass
        with target.open("rb") as stream:
            if hashlib.file_digest(stream, "sha256").hexdigest() != checksum:
                raise JobError("checksum_mismatch", 409)
        return {"sha256": checksum, "page_count": count}

    def upload_temporary(self):
        return self.root / "uploads" / (uuid4().hex + ".upload")
