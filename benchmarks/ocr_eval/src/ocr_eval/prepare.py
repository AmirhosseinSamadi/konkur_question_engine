import platform
from pathlib import Path

import psutil
import pymupdf

from ocr_eval.common import digest, now, write_json

REASONS = {
    3: "English prose, Persian header, reading-comprehension options",
    6: "Persian mathematics: integrals, radicals, exponents, inline Latin",
    15: "Dense Persian technical prose, embedded English terms and options",
    20: "Circuit/block diagrams, formula labels, Persian question/options",
    27: "Unverified answer-key table, Persian digits, ambiguous/deleted cells and watermark",
}


def prepare(pdf, output, pages, dpis):
    pdf, output = Path(pdf).resolve(), Path(output).resolve()
    output.mkdir(parents=True, exist_ok=False)
    source = {
        "path": str(pdf),
        "sha256": digest(pdf),
        "bytes": pdf.stat().st_size,
        "mtime_ns": pdf.stat().st_mtime_ns,
    }
    manifest = {
        "schema_version": "1.0",
        "created_at": now(),
        "source": source,
        "selection": [
            {"page_number": p, "reason": REASONS.get(p, "explicit user selection")} for p in pages
        ],
        "hardware": {
            "platform": platform.platform(),
            "logical_cpus": psutil.cpu_count(),
            "physical_cpus": psutil.cpu_count(logical=False),
            "ram_bytes": psutil.virtual_memory().total,
        },
        "samples": [],
        "coordinate_system": "pymupdf_unrotated_points_top_left",
        "ground_truth_status": "missing_independently_verified_references",
    }
    with pymupdf.open(pdf) as document:
        if not document.is_pdf or document.needs_pass:
            raise ValueError("readable, unencrypted PDF required")
        if len(set(pages)) != len(pages) or any(p < 1 or p > document.page_count for p in pages):
            raise ValueError("selected page numbers must be unique and in range")
        manifest["source"]["page_count"] = document.page_count
        for number in pages:
            page = document[number - 1]
            images = []
            for info in page.get_image_info(xrefs=True):
                a, b, c, d, _e, _f = info["transform"]
                import math

                images.append(
                    {
                        "xref": info["xref"],
                        "width_pixels": info["width"],
                        "height_pixels": info["height"],
                        "bbox_points": list(info["bbox"]),
                        "effective_dpi_x": info["width"] * 72 / math.hypot(a, b),
                        "effective_dpi_y": info["height"] * 72 / math.hypot(c, d),
                        "declared_xres": info["xres"],
                        "declared_yres": info["yres"],
                    }
                )
            for dpi in dpis:
                if not 72 <= dpi <= 600:
                    raise ValueError("benchmark DPI must be between 72 and 600")
                image_path = output / "samples" / f"page-{number:04d}-{dpi}dpi.png"
                image_path.parent.mkdir(exist_ok=True)
                pixmap = page.get_pixmap(dpi=dpi, alpha=False)
                with image_path.open("xb") as target:
                    target.write(pixmap.tobytes("png"))
                manifest["samples"].append(
                    {
                        "id": f"p{number:04d}_{dpi}dpi",
                        "page_number": number,
                        "dpi": dpi,
                        "image_path": str(image_path),
                        "image_sha256": digest(image_path),
                        "width_pixels": pixmap.width,
                        "height_pixels": pixmap.height,
                        "page_rect_points": list(page.rect),
                        "rotation": page.rotation,
                        "pixel_to_unrotated_points": list(
                            pymupdf.Matrix(72 / dpi, 72 / dpi) * page.derotation_matrix
                        ),
                        "embedded_images": images,
                    }
                )
    if digest(pdf) != source["sha256"] or pdf.stat().st_mtime_ns != source["mtime_ns"]:
        raise RuntimeError("source changed during preparation")
    write_json(output / "manifest.json", manifest)
    template = {
        "schema_version": "1.0",
        "source_sha256": source["sha256"],
        "instructions": "Transcribe independently from source imagery. Never copy an engine "
        "output as verified truth. Preserve Persian characters, ZWNJ, digits, "
        "all printed choices/deletions/ambiguous cells. Do not infer answers.",
        "pages": [
            {
                "page_number": p,
                "reference_scope": "selected_regions",
                "regions": [
                    {
                        "id": f"p{p:04d}-{kind}-001",
                        "kind": kind,
                        "bbox_points": None,
                        "reference_text": None,
                        "accepted_alternatives": [],
                        "verified": False,
                        "reviewer": None,
                        "verified_at": None,
                        "hypothesis_joiner": " " if kind == "answer_cell" else "\n",
                        "notes": None,
                    }
                    for kind in (
                        ["answer_cell"]
                        if p == 27
                        else ["text", "math"]
                        if p in (6, 20)
                        else ["text"]
                    )
                ],
            }
            for p in pages
        ],
        "region_kinds": ["text", "math", "answer_cell"],
    }
    write_json(output / "ground-truth.template.json", template)
    return output / "manifest.json"
