import hashlib
import json
from pathlib import Path
from uuid import uuid4


def write_bytes(path: Path, payload: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(f".{path.name}.{uuid4()}.tmp")
    try:
        temporary.write_bytes(payload)
        temporary.replace(path)
    finally:
        temporary.unlink(missing_ok=True)


def write_json(path: Path, payload: dict) -> None:
    write_bytes(path, (json.dumps(payload, ensure_ascii=False, indent=2) + "\n").encode("utf-8"))


def snapshot_pdf(input_path: Path, snapshot_path: Path) -> tuple[str, int]:
    """Hash exactly the bytes inspected, retaining a run-local snapshot even on PDF errors."""
    digest = hashlib.sha256()
    size = 0
    with input_path.open("rb") as source, snapshot_path.open("xb") as target:
        while chunk := source.read(1024 * 1024):
            target.write(chunk)
            digest.update(chunk)
            size += len(chunk)
    return digest.hexdigest(), size
