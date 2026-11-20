import hashlib
import json
from datetime import UTC, datetime
from pathlib import Path


def now():
    return datetime.now(UTC).isoformat()


def digest(path):
    with Path(path).open("rb") as source:
        return hashlib.file_digest(source, "sha256").hexdigest()


def read_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8-sig"))


def write_json(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf-8") as target:
        json.dump(value, target, ensure_ascii=False, indent=2, allow_nan=False)
        target.write("\n")


def polygon_to_points(polygon, sample):
    import pymupdf

    matrix = pymupdf.Matrix(*sample["pixel_to_unrotated_points"])
    return [list(pymupdf.Point(float(x), float(y)) * matrix) for x, y in polygon]


def region(index, text, polygon, confidence, sample, kind="text"):
    points = polygon_to_points(polygon, sample)
    return {
        "id": f"r{index:04d}",
        "reading_order": index,
        "text": text,
        "confidence": confidence,
        "kind": kind,
        "polygon_pixels": polygon,
        "polygon_points": points,
        "bbox_points": [
            min(p[0] for p in points),
            min(p[1] for p in points),
            max(p[0] for p in points),
            max(p[1] for p in points),
        ],
    }
