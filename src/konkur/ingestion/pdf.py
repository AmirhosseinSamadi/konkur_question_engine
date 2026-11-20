from dataclasses import dataclass, field
from pathlib import Path

import pymupdf

from konkur.core.config import Settings
from konkur.ingestion.diagnostics import diagnostic
from konkur.ingestion.storage import write_bytes

COORDINATE_SYSTEM = "pymupdf_unrotated_points_top_left"


@dataclass
class PageInspection:
    raw_text: str | None = None
    text_blocks: list = field(default_factory=list)
    image_metadata: list = field(default_factory=list)
    geometry: dict = field(default_factory=dict)
    diagnostics: list = field(default_factory=list)
    preview_path: str | None = None

    @property
    def status(self) -> str:
        if any(item["severity"] == "error" for item in self.diagnostics):
            return "failed"
        return "review_required" if self.diagnostics else "successful"


def extract_text(page) -> tuple[str, list]:
    # Native block order is evidence, not a claim of correct Persian reading order.
    data = page.get_text(
        "dict", flags=pymupdf.TEXTFLAGS_DICT & ~pymupdf.TEXT_PRESERVE_IMAGES, sort=False
    )
    blocks = []
    for block in data["blocks"]:
        if block["type"] != 0:
            continue
        lines = []
        for line in block["lines"]:
            spans = [
                {key: span[key] for key in ("text", "bbox", "font", "size", "flags", "origin")}
                for span in line["spans"]
            ]
            lines.append(
                {
                    "bbox": list(line["bbox"]),
                    "direction": list(line["dir"]),
                    "writing_mode": line["wmode"],
                    "spans": spans,
                    "text": "".join(span["text"] for span in spans),
                }
            )
        blocks.append(
            {
                "block_number": block["number"],
                "bbox": list(block["bbox"]),
                "text": "\n".join(line["text"] for line in lines),
                "lines": lines,
            }
        )
    return "\n\n".join(block["text"] for block in blocks), blocks


def extract_images(page) -> list:
    images = []
    for info in page.get_image_info(hashes=True, xrefs=True):
        item = dict(info)
        # PyMuPDF's image digest is MD5, not the document SHA-256.
        item["digest_md5"] = item.pop("digest").hex()
        item["bbox"] = list(item["bbox"])
        item["transform"] = list(item["transform"])
        images.append(item)
    return images


def render_preview(page, path: Path, dpi: int) -> None:
    pixels = (page.rect.width * dpi / 72) * (page.rect.height * dpi / 72)
    if pixels > 20_000_000:
        raise ValueError("preview exceeds 20 million pixels; inspect with a lower preview_dpi")
    write_bytes(path, page.get_pixmap(dpi=dpi, alpha=False).tobytes("png"))


def inspect_page(page, preview_path: Path, settings: Settings) -> PageInspection:
    result = PageInspection()

    def failed(stage, exc):
        result.diagnostics.append(
            diagnostic(f"{stage}_failed", stage, f"{type(exc).__name__}: {exc}", "error")
        )

    try:
        result.geometry = {
            "coordinate_system": COORDINATE_SYSTEM,
            "unit": "point",
            "points_per_inch": 72,
            "rotation_degrees": page.rotation,
            "unrotated_bounds": list(page.rect * page.derotation_matrix),
            "crop_box": list(page.cropbox),
            "media_box": list(page.mediabox),
            "rotation_matrix": list(page.rotation_matrix),
            "preview_dpi": settings.preview_dpi,
        }
    except Exception as exc:
        failed("geometry", exc)
    try:
        result.raw_text, result.text_blocks = extract_text(page)
    except Exception as exc:
        failed("text_extraction", exc)
    try:
        result.image_metadata = extract_images(page)
    except Exception as exc:
        failed("image_metadata", exc)
    try:
        drawing_count = len(page.get_drawings())
        result.geometry["vector_drawing_count"] = drawing_count
        if drawing_count:
            result.diagnostics.append(
                diagnostic("vector_content", "inspection", "Vector drawings require visual review.")
            )
    except Exception as exc:
        failed("vector_inspection", exc)
    try:
        render_preview(page, preview_path, settings.preview_dpi)
        result.preview_path = str(preview_path)
    except Exception as exc:
        failed("preview", exc)

    if result.image_metadata:
        result.diagnostics.append(
            diagnostic("embedded_images", "inspection", "Image content requires visual review.")
        )
    if result.raw_text is not None:
        characters = len("".join(result.raw_text.split()))
        if characters < settings.min_text_characters:
            if result.image_metadata:
                code = "ocr_candidate"
                message = "Sparse or absent text with images: candidate for future OCR/vision."
            else:
                code = "sparse_or_blank_text"
                message = "Sparse or absent extractable text; blank/vector-only pages are possible."
            result.diagnostics.append(diagnostic(code, "inspection", message))
        if "\ufffd" in result.raw_text:
            result.diagnostics.append(
                diagnostic(
                    "replacement_characters",
                    "inspection",
                    "Unmapped glyphs detected; text is unchanged.",
                )
            )
        if any("\u0600" <= character <= "\u06ff" for character in result.raw_text):
            result.diagnostics.append(
                diagnostic(
                    "rtl_reading_order",
                    "inspection",
                    "Persian/Arabic text order requires visual review.",
                )
            )
    return result
