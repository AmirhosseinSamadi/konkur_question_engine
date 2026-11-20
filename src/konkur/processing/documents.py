"""Source images and OCR regions in the existing segmentation schema."""

import os
import subprocess
import tempfile
import time
from collections.abc import Callable
from pathlib import Path

import pymupdf

from konkur.processing.jobs import JobError
from konkur.review.source import digest, load
from konkur.review.store import save_json
from konkur.segmentation.regions import load_regions

ROOT = Path(__file__).resolve().parents[3]
OCR = ROOT / "benchmarks/ocr_eval"
PADDLE_PYTHON = OCR / "environments/paddle/.venv/Scripts/python.exe"


def render(page, number: int, folder: Path):
    dpi = 300
    path = folder / f"page-{number:04d}.png"
    pix = page.get_pixmap(dpi=dpi, alpha=False)
    with path.open("xb") as out:
        out.write(pix.tobytes("png"))
    return {
        "id": f"p{number:04d}_300dpi",
        "page_number": number,
        "dpi": dpi,
        "image_path": str(path),
        "image_sha256": digest(path),
        "width_pixels": pix.width,
        "height_pixels": pix.height,
        "page_rect_points": list(page.rect),
        "rotation": page.rotation,
        "pixel_to_unrotated_points": list(
            pymupdf.Matrix(72 / dpi, 72 / dpi) * page.derotation_matrix
        ),
    }


def native_lines(page):
    # Large embedded scans may expose a selectable footer only. Use OCR for them.
    if any(
        pymupdf.Rect(info["bbox"]).get_area() >= page.rect.get_area() * 0.35
        for info in page.get_image_info()
    ):
        return None
    native = page.get_text("dict", flags=pymupdf.TEXTFLAGS_DICT & ~pymupdf.TEXT_PRESERVE_IMAGES)
    results = []
    for block in native["blocks"]:
        for line in block.get("lines", []):
            text = "".join(span["text"] for span in line["spans"])
            box = pymupdf.Rect(line["bbox"]) & (page.rect * page.derotation_matrix)
            if text.strip() and not box.is_empty:
                index = len(results)
                results.append(
                    {
                        "id": f"r{index:04d}",
                        "text": text,
                        "confidence": None,
                        "kind": "text",
                        "reading_order": index,
                        "bbox_points": list(box),
                    }
                )
    return results if sum(len(x["text"].strip()) for x in results) >= 35 else None


def paddle(
    sample: dict,
    folder: Path,
    executable: Path,
    check: Callable[[], None],
):
    if not executable.is_file():
        raise JobError("ocr_environment_missing")
    cache = OCR / ".models"
    models = cache / "paddlex/official_models"
    if not all(
        (models / name / "inference.yml").is_file()
        for name in ("PP-OCRv5_mobile_det", "arabic_PP-OCRv5_mobile_rec")
    ):
        raise JobError("ocr_models_missing")
    # Pass only OS runtime settings. The OCR process has no API key or database URL.
    env = {
        k: v
        for k, v in os.environ.items()
        if k.upper()
        in {
            "SYSTEMROOT",
            "WINDIR",
            "PATH",
            "TEMP",
            "TMP",
            "USERPROFILE",
            "LOCALAPPDATA",
            "PROGRAMDATA",
            "SYSTEMDRIVE",
            "COMSPEC",
            "NUMBER_OF_PROCESSORS",
        }
    }
    env.update(
        PYTHONPATH=str(OCR / "src"),
        PYTHONUTF8="1",
        PYTHONDONTWRITEBYTECODE="1",
        OMP_NUM_THREADS="4",
        MKL_NUM_THREADS="4",
        PADDLE_PDX_CACHE_HOME=str(cache / "paddlex"),
        PADDLE_HOME=str(cache / "paddle"),
        PADDLE_PDX_DISABLE_MODEL_SOURCE_CHECK="True",
        HF_HUB_OFFLINE="1",
        OCR_EVAL_DETECTOR="PP-OCRv5_mobile_det",
    )
    source = folder / "sample.json"
    save_json(source, sample)
    command = [
        str(executable),
        "-B",
        "-m",
        "ocr_eval.worker",
        "--engine",
        "paddle",
        "--sample",
        str(source),
        "--output",
        str(folder),
        "--threads",
        "4",
    ]
    flags = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
    with subprocess.Popen(
        command,
        env=env,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        creationflags=flags,
    ) as process:
        deadline = time.monotonic() + 180
        try:
            while process.poll() is None:
                check()
                if time.monotonic() > deadline:
                    raise JobError("ocr_page_timeout")
                time.sleep(0.2)
        finally:
            if process.poll() is None:
                process.kill()
                process.wait()
        if process.returncode != 0:
            raise JobError("ocr_page_failed")
    return load(folder / "result.json")


def ocr_summary(pdf, checksum, pages, work, executable, check, progress, cached_summary=None):
    if cached_summary:
        # The caller supplies trusted local evidence, never an HTTP-supplied path.
        result = load_regions(cached_summary, pdf)
        if result["source"]["sha256"] != checksum:
            raise JobError("checksum_mismatch")
        available = {p["number"] for p in result["pages"] if p["ocr_status"] == "completed"}
        if not set(pages) <= available:
            raise JobError("ocr_cache_incomplete")
        progress(len(pages), len(pages), "reused_verified_ocr")
        return result
    directory = work / "document"
    directory.mkdir(exist_ok=True)
    results = []
    with pymupdf.open(pdf) as doc:
        for i, number in enumerate(pages, 1):
            check()
            # Publish a whole page checkpoint only after its PNG and JSON validate.
            pointer = directory / f"page-{number:04d}.json"
            if pointer.exists():
                result = load(pointer)
            else:
                folder = Path(tempfile.mkdtemp(prefix=f"p{number:04d}-", dir=directory))
                page = doc[number - 1]
                sample = render(page, number, folder)
                lines = native_lines(page)
                if lines is None:
                    result = paddle(sample, folder, executable, check)
                else:
                    result = {
                        "sample": sample,
                        "engine": "pymupdf",
                        "status": "completed",
                        "regions": lines,
                    }
                    save_json(folder / "result.json", result)
                result["output_directory"] = str(folder)
                temporary = folder / "checkpoint.json"
                save_json(temporary, result)
                temporary.rename(pointer)
            results.append(result)
            progress(i, len(pages), result["engine"])
    directory = Path(tempfile.mkdtemp(prefix="summary-", dir=directory))
    path = directory / "summary.json"
    save_json(path, {"manifest": {"source": {"sha256": checksum}}, "results": results})
    return load_regions(path, pdf)
