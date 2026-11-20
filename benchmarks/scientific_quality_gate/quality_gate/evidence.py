"""Read-only adapters for recorded benchmark formats. No inference or reference answers."""

import hashlib
import json
from pathlib import Path


def read(path):
    return json.loads(Path(path).read_text(encoding="utf-8-sig"))


def sha(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def provenance(path, pointer, sample, pdf_sha, detail=None):
    detail = detail or {}
    return {
        "input_json": str(path.resolve()),
        "input_sha256": sha(path),
        "json_pointer": pointer,
        "pdf_sha256": pdf_sha,
        "page": detail.get("page", sample.get("page_number")),
        "bbox_points": detail.get(
            "bbox_points", detail.get("source_bbox_points", sample.get("source_bbox_points"))
        ),
        "image_path": detail.get("image_path", sample.get("image_path")),
        "image_sha256": detail.get("image_sha256", sample.get("image_sha256")),
        "localization": detail.get("localization", "source crop/block; independently unverified"),
    }


def field(path, pointer, sample, pdf, text, role, slot=None, detail=None):
    return {
        "path": pointer,
        "role": role,
        "slot": slot,
        "text": text,
        "source": provenance(path, pointer, sample, pdf, detail),
        "formulae": [],
    }


def load_benchmarks(root):
    """Explicit Phase 3D files only. Never discovers .env, annotations or live clients."""
    root = Path(root).resolve()
    prior = root / "data/benchmarks/1405-phase3d1-20261118"
    manifest = read(prior / "manifest.json")
    pdf = manifest["source"]["sha256"]
    records = []
    for sample in manifest["samples"]:
        n = sample["requested_printed_number"]
        question = f"1405:q{n:03d}"
        path = prior / "paddle-crop-control" / sample["id"] / "result.json"
        raw = read(path)
        record = {
            "id": question + ":PaddleOCR",
            "question": question,
            "source": provenance(path, "/", sample, pdf),
            "mapping_unresolved": True,
            "fields": [field(path, "/", sample, pdf, None, "statement")],
            "assets": [],
        }
        for i, region in enumerate(raw["regions"]):
            detail = {"page": sample["page_number"], "bbox_points": region.get("bbox_points")}
            record["fields"].append(
                field(
                    path,
                    f"/regions/{i}/text",
                    sample,
                    pdf,
                    region.get("text"),
                    "unassigned",
                    detail=detail,
                )
            )
        records.append(record)
        for method in ("B_MinerU_Basic_scientific_OCR", "C_hybrid_diagnostic_adapter"):
            path = prior / "structured-v2" / method / f"q{n:03d}.json"
            raw = read(path)
            record = {
                "id": question + ":" + method,
                "question": question,
                "source": provenance(path, "/", sample, pdf),
                "mapping_unresolved": bool(raw.get("unassigned_elements")),
                "fields": [
                    field(
                        path,
                        "/statement/text",
                        sample,
                        pdf,
                        raw["statement"].get("text"),
                        "statement",
                    )
                ],
                "assets": [],
                "unassigned_math": [],
                "tables": [],
            }
            for i, option in enumerate(raw["options"]):
                span = (option.get("source_spans") or [{}])[0]
                record["fields"].append(
                    field(
                        path,
                        f"/options/{i}/text",
                        sample,
                        pdf,
                        option.get("text"),
                        "option",
                        option.get("position"),
                        span,
                    )
                )
            for i, math in enumerate(raw.get("math", [])):
                record["unassigned_math"].append(
                    {
                        "path": f"/math/{i}/raw_latex",
                        "text": math["raw_latex"],
                        "source": provenance(path, f"/math/{i}", sample, pdf, math),
                    }
                )
            for i, asset in enumerate(raw.get("figures", [])):
                placement = asset.get("insertion_position", {}).get("field")
                role = "statement"
                if placement and placement.startswith("option-index-"):
                    index = int(placement.rsplit("-", 1)[1])
                    slot = (
                        raw["options"][index]["position"] if index < len(raw["options"]) else None
                    )
                    role = f"option:{slot}"
                record["assets"].append(
                    {
                        "root": str(prior),
                        "path": asset["path"],
                        "sha256": asset["sha256"],
                        "role": role,
                        "field": f"/figures/{i}",
                        "source": provenance(path, f"/figures/{i}", sample, pdf, asset),
                    }
                )
            for i, table in enumerate(raw.get("tables", [])):
                record["tables"].append(
                    {
                        "path": f"/tables/{i}",
                        "rows": table.get("rows", []),
                        "source": provenance(path, f"/tables/{i}", sample, pdf, table),
                    }
                )
            records.append(record)

    for name, filename in [
        ("1405-phase3d2b-q37-retry-20261118", "structured-extraction.json"),
        ("1405-phase3d2d-20261118", "normalized.json"),
    ]:
        path = root / "data/benchmarks" / name / filename
        raw = read(path)
        sample = raw["source"]["sample"]
        data = raw["transcription"]
        n = raw["requested_printed_number"]
        question = f"1405:q{n:03d}"
        record = {
            "id": question + ":Gemini-whole-" + raw["model"],
            "question": question,
            "source": provenance(path, "/", sample, pdf),
            "fields": [],
            "assets": [],
        }
        if data["statement"]:
            f = field(
                path,
                "/transcription/statement/text",
                sample,
                pdf,
                data["statement"]["text"],
                "statement",
                detail=data["statement"].get("source_trace"),
            )
            f["comparison_group"] = "statement"
            for i, region in enumerate(data["regions"]):
                if region["kind"] == "formula" and region.get("associated_option") is None:
                    f["formulae"].append(
                        {
                            "path": f"/transcription/regions/{i}/latex",
                            "text": region.get("latex"),
                            "source": provenance(
                                path,
                                f"/transcription/regions/{i}",
                                sample,
                                pdf,
                                region.get("source_trace"),
                            ),
                        }
                    )
            record["fields"].append(f)
        for i, option in enumerate(data["options"]):
            f = field(
                path,
                f"/transcription/options/{i}/text",
                sample,
                pdf,
                option["text"],
                "option",
                option["slot"],
                option.get("source_trace"),
            )
            f.update(
                marker=option.get("printed_marker"), comparison_group=f"option:{option['slot']}"
            )
            record["fields"].append(f)
        records.append(record)

    path = root / "data/benchmarks/1405-phase3d2e-20261118/reconstructed-question.json"
    raw = read(path)
    question = "1405:q028"
    record = {"id": question + ":Gemini-regions", "question": question, "fields": [], "assets": []}
    for pointer, item in [("/statement/text", raw["statement"])] + [
        (f"/options/{i}/text", o) for i, o in enumerate(raw["options"])
    ]:
        sample = item["source"]
        role = "statement" if item["slot"] is None else "option"
        f = field(path, pointer, sample, pdf, item["text"], role, item["slot"])
        f["comparison_group"] = "statement" if role == "statement" else f"option:{item['slot']}"
        for i, region in enumerate(item["math_and_visual_regions"]):
            if region["kind"] == "formula":
                f["formulae"].append(
                    {
                        "path": pointer.rsplit("/", 1)[0] + f"/math_and_visual_regions/{i}/latex",
                        "text": region.get("latex"),
                        "source": f["source"],
                    }
                )
        record["fields"].append(f)
    record["source"] = record["fields"][0]["source"]
    records.append(record)
    return records
