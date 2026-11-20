import hashlib
import json
from datetime import UTC, datetime
from pathlib import Path


def now():
    return datetime.now(UTC).isoformat()


def digest(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def canonical(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False, allow_nan=False)


def read(path):
    return json.loads(Path(path).read_text(encoding="utf-8-sig"))


def save(path, value):
    # Never replace a previous output, including diagnostics and failed responses.
    with Path(path).open("x", encoding="utf-8") as stream:
        stream.write(json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + "\n")


class Blocked(Exception):
    """Only constant, non-secret reason codes may be exposed to the CLI."""


def safe_error(exc):
    # SDK exception strings/requests can contain credentials. Never persist or print them.
    code = getattr(exc, "code", None)
    if not isinstance(code, int):
        code = getattr(getattr(exc, "response", None), "status_code", None)
    return {"kind": "REQUEST_FAILED", "http_status": code if isinstance(code, int) else None}
