"""Read the existing OCR evaluation format without rewriting any source artifacts."""

import hashlib
import json
import math
import re
from pathlib import Path

DIGITS = str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789")


def digest(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def read(path):
    return json.loads(Path(path).read_text(encoding="utf-8-sig"))


def direction(text):
    arabic = len(re.findall(r"[\u0600-\u06ff]", text.translate(DIGITS)))
    latin = len(re.findall(r"[A-Za-z]", text))
    return "rtl" if arabic > latin else "ltr"


def region_type(text, native="text"):
    if native != "text":
        return native
    if not text.strip():
        return "unrecognized"
    if re.fullmatch(r"[\d\s().ـ–—-]+", text):
        return "numeric_or_label"
    if re.search(r"[=∫√∑∏→⊕≤≥∞]|\\(?:frac|sqrt)|[A-Za-z]\s*[_^]", text):
        return "possible_math"
    return "text"


def normalize_region(raw, page, source):
    box = raw["bbox_points"]
    if (
        len(box) != 4
        or not all(isinstance(v, (float, int)) and math.isfinite(v) for v in box)
        or box[0] >= box[2]
        or box[1] >= box[3]
    ):
        raise ValueError("Invalid region bounding box")
    bounds = page["rect_points"]
    if any(box[i] < bounds[i] - 1 for i in (0, 1)) or any(box[i] > bounds[i] + 1 for i in (2, 3)):
        raise ValueError("Region outside source page")
    confidence = raw.get("confidence")
    if confidence is not None and (
        not isinstance(confidence, (float, int))
        or not math.isfinite(confidence)
        or not 0 <= confidence <= 1
    ):
        raise ValueError("Invalid OCR confidence")
    text = raw["text"]
    if not isinstance(text, str):
        raise ValueError("OCR text must be a string")
    uncertainty = []
    if confidence is None:
        uncertainty.append("ocr_confidence_unavailable")
    elif confidence < 0.75:
        uncertainty.append("low_ocr_confidence")
    if not text.strip():
        uncertainty.append("unrecognized_region")
    kind = region_type(text, raw.get("kind", "text"))
    if kind != "text":
        uncertainty.append("source_visual_review_required")
    return {
        "id": f"p{page['number']:04d}-{raw['id']}",
        "page_number": page["number"],
        "bbox_points": box,
        "polygon_points": raw.get("polygon_points"),
        "polygon_pixels": raw.get("polygon_pixels"),
        "text": text,
        "ocr_confidence": confidence,
        "native_reading_order": raw["reading_order"],
        "direction": direction(text),
        "native_region_type": raw.get("kind", "text"),
        "region_type": kind,
        "uncertainty": uncertainty,
        "source": source,
    }


def load_regions(summary_path, pdf_path):
    """Validate checksums, page geometry and normalized/native result agreement."""
    import pymupdf

    summary_path, pdf_path = Path(summary_path).resolve(), Path(pdf_path).resolve()
    summary = read(summary_path)
    checksum = digest(pdf_path)
    if checksum != summary["manifest"]["source"]["sha256"]:
        raise ValueError("OCR source checksum does not match PDF")
    pages, regions, inputs, failures = [], [], {}, []
    inputs[str(summary_path)] = digest(summary_path)
    with pymupdf.open(pdf_path) as pdf:
        if pdf.needs_pass:
            raise ValueError("Encrypted PDF is not supported")
        for result in summary["results"]:
            sample = result["sample"]
            number = sample["page_number"]
            if number in {p["number"] for p in pages} or not 1 <= number <= len(pdf):
                raise ValueError("Duplicate or out-of-range OCR page")
            rect = list(pdf[number - 1].rect)
            if any(abs(a - b) > 0.1 for a, b in zip(rect, sample["page_rect_points"], strict=True)):
                raise ValueError("OCR page geometry does not match PDF")
            if sample["rotation"] != pdf[number - 1].rotation:
                raise ValueError("OCR rotation does not match PDF")
            page = {
                "number": number,
                "render_rect_points": rect,
                "rect_points": list(pdf[number - 1].rect * pdf[number - 1].derotation_matrix),
                "rotation": sample["rotation"],
            }
            result_path = Path(result["output_directory"]) / "result.json"
            original = read(result_path)
            inputs[str(result_path)] = digest(result_path)
            if original["regions"] != result["regions"] or original["sample"] != sample:
                raise ValueError("OCR summary differs from immutable page result")
            if original["status"] != result["status"]:
                raise ValueError("OCR result status mismatch")
            image_path = Path(sample["image_path"])
            if digest(image_path) != sample["image_sha256"]:
                raise ValueError("OCR sample image checksum changed")
            inputs[str(image_path)] = sample["image_sha256"]
            page.update(
                sample_image=str(image_path),
                sample_sha256=sample["image_sha256"],
                ocr_status=result["status"],
            )
            pages.append(page)
            if result["status"] != "completed":
                failures.append({"page": number, "error": result.get("error")})
                continue
            source = {
                "pdf": str(pdf_path),
                "pdf_sha256": checksum,
                "ocr_result": str(result_path),
                "ocr_result_sha256": inputs[str(result_path)],
                "sample_image": str(image_path),
                "sample_sha256": sample["image_sha256"],
                "coordinate_system": "pymupdf_unrotated_points_top_left",
            }
            seen = set()
            for raw in result["regions"]:
                if raw["id"] in seen:
                    raise ValueError("Duplicate native region ID")
                seen.add(raw["id"])
                regions.append(normalize_region(raw, page, source))
    return {
        "schema_version": "segmentation-regions/1",
        "source": {"pdf": str(pdf_path), "sha256": checksum},
        "inputs": inputs,
        "pages": pages,
        "regions": regions,
        "failed_ocr_pages": failures,
        "accuracy_verified": False,
    }
