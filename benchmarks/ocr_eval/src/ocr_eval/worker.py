"""One subprocess per sample: isolate native crashes, memory peaks and engine failures."""

import argparse
import importlib.metadata
import inspect
import os
import time
import traceback
from pathlib import Path

import psutil

from ocr_eval.common import digest, now, read_json, region, write_json


def paddle_predict(sample, output, threads):
    from paddleocr import PaddleOCR

    started = time.perf_counter()
    engine = PaddleOCR(
        lang="fa",
        ocr_version="PP-OCRv5",
        device="cpu",
        cpu_threads=threads,
        use_doc_orientation_classify=False,
        use_doc_unwarping=False,
        use_textline_orientation=False,
        text_rec_score_thresh=0.0,
        text_detection_model_name=os.environ.get("OCR_EVAL_DETECTOR", "PP-OCRv5_mobile_det"),
        text_recognition_model_name="arabic_PP-OCRv5_mobile_rec",
        text_det_limit_side_len=1536,
        text_det_limit_type="max",
        text_recognition_batch_size=1,
        enable_mkldnn=False,
    )
    initialized = time.perf_counter()
    predictions = list(engine.predict(sample["image_path"]))
    elapsed = time.perf_counter() - initialized
    if len(predictions) != 1:
        raise ValueError(f"expected one image result, got {len(predictions)}")
    raw = predictions[0].json
    if isinstance(raw, str):
        import json

        raw = json.loads(raw)
    write_json(output / "native.json", raw)
    data = raw.get("res", raw)
    texts, scores = data["rec_texts"], data["rec_scores"]
    polygons = data.get("rec_polys")
    if polygons is None:
        polygons = [
            [[b[0], b[1]], [b[2], b[1]], [b[2], b[3]], [b[0], b[3]]] for b in data["rec_boxes"]
        ]
    if not len(texts) == len(scores) == len(polygons):
        raise ValueError("PaddleOCR text/confidence/polygon lengths disagree")
    regions = [
        region(i, text, polygon, float(confidence), sample)
        for i, (text, polygon, confidence) in enumerate(zip(texts, polygons, scores, strict=True))
    ]
    return regions, {
        "initialization_seconds": initialized - started,
        "inference_seconds": elapsed,
        "language": "fa",
        "detector": os.environ.get("OCR_EVAL_DETECTOR", "PP-OCRv5_mobile_det"),
        "detector_max_side_pixels": 1536,
        "recognition_batch_size": 1,
        "recognizer": "arabic_PP-OCRv5_mobile_rec",
        "device": "cpu",
        "confidence_threshold": 0.0,
        "cpu_threads": threads,
        "mkldnn": False,
        "reading_order": "native PaddleOCR output sequence, unverified",
    }


def mineru_predict(sample, output, threads):
    from mineru.parser import parse

    started = time.perf_counter()
    parameters = inspect.signature(parse).parameters
    kwargs = {"tier": "basic", "ocr_mode": "ocr"}
    # The selected language is explicit; unsupported APIs must fail rather than default to Chinese.
    if "lang" in parameters:
        kwargs["lang"] = "fa"
    elif "language" in parameters:
        kwargs["language"] = "fa"
    language_supported = "lang" in parameters or "language" in parameters
    from mineru.model.ocr.resources import PPOCRV6_DICT_PATH

    alphabet = PPOCRV6_DICT_PATH.read_text(encoding="utf-8")
    compatibility = {
        "requested_language": "fa",
        "explicit_language_parameter": language_supported,
        "basic_recognizer_arabic_script_characters": sum(
            "\u0600" <= c <= "\u06ff" for c in alphabet
        ),
        "note": "Default Basic pipeline diagnostic; not a configured Persian recognizer "
        "when explicit language selection is unavailable.",
    }
    write_json(output / "compatibility.json", compatibility)
    result = parse(sample["image_path"], **kwargs)
    raw = result.to_dict()
    write_json(output / "native.json", raw)
    (output / "native.md").write_text(result.markdown(), encoding="utf-8")
    # Native result adapters are deliberately explicit: unknown schemas remain recorded as failures.
    document = raw.get("document", raw)
    pages = document.get("pages", [])
    if len(pages) != 1:
        raise RuntimeError(f"unexpected MinerU page schema: top-level keys {list(raw)}")
    page = pages[0]

    # MinerU 4.1 / DocVortex MiddleJson uses explicit normalized [0,1] page bboxes.
    def block_text(value):
        if isinstance(value, str):
            return value
        if isinstance(value, list):
            return "".join(block_text(item) for item in value)
        if isinstance(value, dict):
            return block_text(value.get("content", ""))
        return ""

    regions = []
    for block in page.get("blocks", []):
        text_value = block_text(block.get("content", ""))
        box = block.get("bbox")
        if not text_value or box is None:
            continue
        x0, y0, x1, y1 = box
        polygon = [[x0, y0], [x1, y0], [x1, y1], [x0, y1]]
        if not all(0 <= v <= 1 for v in box):
            raise ValueError("unexpected MinerU coordinate range")
        polygon = [[x * sample["width_pixels"], y * sample["height_pixels"]] for x, y in polygon]
        regions.append(
            region(
                len(regions),
                text_value,
                polygon,
                block.get("score"),
                sample,
                block.get("type", "text"),
            )
        )
    return regions, {
        "initialization_seconds": None,
        "inference_including_initialization_seconds": time.perf_counter() - started,
        "language": "fa" if language_supported else "engine_default",
        "compatibility": compatibility,
        "tier": "basic",
        "device": "cpu",
        "model_source": os.environ.get("MINERU_MODEL_SOURCE", "auto"),
        "cpu_threads_requested": threads,
        "reading_order": "native MinerU block sequence, unverified",
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--engine", required=True, choices=["paddle", "mineru"])
    parser.add_argument("--sample", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--threads", type=int, default=4)
    args = parser.parse_args()
    sample = read_json(args.sample)
    result = {
        "schema_version": "1.0",
        "sample": sample,
        "engine": args.engine,
        "started_at": now(),
        "status": "failed",
        "regions": [],
        "accuracy_verified": False,
        "answer_key_verified": False,
    }
    write_json(
        args.output / "startup.json",
        {
            "started_at": result["started_at"],
            "engine": args.engine,
            "python_executable": os.sys.executable,
            "threads": args.threads,
            "model_source": os.environ.get("MINERU_MODEL_SOURCE", "auto"),
            "detector_requested": os.environ.get("OCR_EVAL_DETECTOR", "PP-OCRv5_mobile_det"),
            "recognizer_requested": "arabic_PP-OCRv5_mobile_rec"
            if args.engine == "paddle"
            else None,
            "versions": {d.metadata["Name"]: d.version for d in importlib.metadata.distributions()},
        },
    )
    started = time.perf_counter()
    process = psutil.Process()
    try:
        if digest(sample["image_path"]) != sample["image_sha256"]:
            raise ValueError("sample image checksum changed")
        predictor = paddle_predict if args.engine == "paddle" else mineru_predict
        regions, configuration = predictor(sample, args.output, args.threads)
        result.update(
            status="completed",
            regions=regions,
            configuration=configuration,
            text="\n".join(r["text"] for r in regions),
        )
    except Exception as exc:
        result["error"] = {
            "type": type(exc).__name__,
            "message": str(exc),
            "traceback": traceback.format_exc(),
        }
    result["finished_at"] = now()
    result["worker_wall_seconds"] = time.perf_counter() - started
    cpu = process.cpu_times()
    result["worker_cpu_seconds"] = cpu.user + cpu.system
    result["versions"] = {d.metadata["Name"]: d.version for d in importlib.metadata.distributions()}
    result["python_executable"] = os.sys.executable
    write_json(args.output / "result.json", result)
    return 0 if result["status"] == "completed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
