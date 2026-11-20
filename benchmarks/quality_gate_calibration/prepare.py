"""Create a source-linked human workspace from the frozen gate run, without running a gate."""

import argparse
import hashlib
import json
import shutil
import sqlite3
import sys
from collections import Counter
from contextlib import closing
from datetime import datetime
from pathlib import Path

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[2]
GATE = ROOT / "benchmarks/scientific_quality_gate"
sys.path.insert(0, str(GATE))
from quality_gate.offline import forbid_network  # noqa: E402

BASE = ROOT / "data/benchmarks/1405-phase3d2f-20261118/release"
HERE = Path(__file__).resolve().parent

# Purposive review selection, never extractor rules, reference answers or proposed corrections.
WARNING_IDS = (
    "a3315bf10aea94241ce0",  # internal representation conflict
    "ac75c4990259479cb76c",  # controls, statement
    "667c680a813bff0f4d2d",  # controls, option
    "8c108030e7c30564353b",  # geometry
    "52f87bc22f4b9058fb0e",  # geometry
    "47ce97ad9946d8ad31c6",  # repeated math
    "1565cfea6a72530e122b",  # visual coverage
    "cd395e583ebdcdff5241",  # visual coverage
    "71d0c9128f42369ca358",  # marker inside math
    "83e79f0077ba418a10ae",  # marker inside math
    "e26bcdef03a7659f9e75",  # delimiters
    "6366ea90753acf509eca",  # delimiters
    "b6d2b6fe6bf170e8035d",  # command profile
    "f4c8d1167a063c562eb0",  # empty statement, visual question
    "5e7969c4193b6dc6e354",  # empty statement, English
    "c3cb8e2e8b58b2f65855",  # missing option fields
    "7c362b04b5f77065c419",  # missing option fields
    "8b0c9564594e97e6b26b",  # unmapped raw OCR
)
CONTROL_FIELDS = (
    ("1405:q037:Gemini-whole-gemini-3.8-flash", "/transcription/statement/text"),
    ("1405:q037:Gemini-whole-gemini-3.8-flash", "/transcription/options/2/text"),
    ("1405:q076:B_MinerU_Basic_scientific_OCR", "/tables/0"),
    ("1405:q076:B_MinerU_Basic_scientific_OCR", "/options/1/text"),
    ("1405:q076:C_hybrid_diagnostic_adapter", "/statement/text"),
    ("1405:q027:C_hybrid_diagnostic_adapter", "/statement/text"),
    ("1405:q030:C_hybrid_diagnostic_adapter", "/options/1/text"),
    ("1405:q027:C_hybrid_diagnostic_adapter", "/options/1/text"),
    ("1405:q030:C_hybrid_diagnostic_adapter", "/statement/text"),
    ("1405:q076:C_hybrid_diagnostic_adapter", "/options/2/text"),
)
LABELS = {"confirmed_error", "false_alarm", "uncertain", "missed_error", "no_error_found"}


def sha(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def read(path):
    return json.loads(Path(path).read_text(encoding="utf-8-sig"))


def save(path, value):
    with Path(path).open("x", encoding="utf-8") as stream:
        json.dump(value, stream, ensure_ascii=False, indent=2, allow_nan=False)
        stream.write("\n")


def overlaps(a, b):
    """Whether a warning field covers a control field, not spatial accuracy."""
    return a == b or a == "/" or b.startswith(a.rstrip("/") + "/")


def images_for(record, warning=None):
    sources = [record["source"]]
    sources.extend(f.get("source", {}) for f in record["fields"])
    if warning:
        sources.extend(p.get("source", {}) for p in warning["provenance"])
    paths = {}
    for source in sources:
        if source.get("image_path"):
            paths[source["image_path"]] = {
                "original_path": source["image_path"],
                "sha256": source["image_sha256"],
                "kind": "original source image; localization may be unverified",
            }
    for asset in record.get("assets", []):
        p = str(Path(asset["root"]) / asset["path"])
        paths[p] = {
            "original_path": p,
            "sha256": asset["sha256"],
            "kind": "extracted content asset, role " + asset["role"],
        }
    return list(paths.values())


def make_dataset(records, result):
    by_record = {r["id"]: r for r in records}
    by_warning = {w["id"]: w for w in result["warnings"]}
    cases = []
    for index, warning_id in enumerate(WARNING_IDS, 1):
        w = by_warning[warning_id]
        record = by_record[w["record"]]
        cases.append(
            {
                "id": f"W{index:02d}",
                "kind": "warning",
                "question": w["question"],
                "record_id": w["record"],
                "field": w["field"],
                "warning": w,
                "source": record["source"],
                "evidence": record,
                "images": images_for(record, w),
                "review": None,
            }
        )
    for index, (record_id, field) in enumerate(CONTROL_FIELDS, 1):
        record = by_record[record_id]
        covering = [
            w["id"]
            for w in result["warnings"]
            if w["record"] == record_id and overlaps(w["field"], field)
        ]
        if covering:
            raise ValueError(f"Control field already warned: {record_id} {field}")
        # Other fields in a control record may be warned; scope is explicitly field-local.
        cases.append(
            {
                "id": f"U{index:02d}",
                "kind": "unflagged_field",
                "question": record["question"],
                "record_id": record_id,
                "field": field,
                "warning": None,
                "source": record["source"],
                "evidence": record,
                "images": images_for(record),
                "other_record_warning_ids": [
                    w["id"] for w in result["warnings"] if w["record"] == record_id
                ],
                "review": None,
            }
        )
    content_id = hashlib.sha256(
        json.dumps(cases, sort_keys=True, ensure_ascii=False).encode()
    ).hexdigest()
    return {
        "schema_version": "quality-gate-calibration/1",
        "dataset_id": content_id,
        "selection": "Purposive, rule-stratified development calibration; not probability sampling",
        "population": {"records": len(records), "warnings": len(result["warnings"])},
        "warning_sample_size": len(WARNING_IDS),
        "unflagged_field_sample_size": len(CONTROL_FIELDS),
        "full_dataset_precision_or_recall_allowed": False,
        "reference_transcriptions_provided": False,
        "warning_catalog": result["warnings"],
        "case_order": "Unflagged controls first to reduce warning priming; still not blinded",
        "cases": [c for c in cases if c["kind"] == "unflagged_field"]
        + [c for c in cases if c["kind"] == "warning"],
    }


def labels_template(dataset):
    return {
        "schema_version": "quality-gate-labels/1",
        "dataset_id": dataset["dataset_id"],
        "reviewer": "",
        "exported_at": None,
        "history": [],
        "labels": [
            {
                "case_id": c["id"],
                "verdict": None,
                "impact": "unassessed",
                "error_id": "",
                "notes": "",
                "reviewer": "",
                "source_checked": False,
                "independent_source_judgment": False,
                "catalog_checked": False,
                "verified": False,
                "reviewed_at": None,
            }
            for c in dataset["cases"]
        ],
    }


def validate_labels(dataset, document):
    """Reject mismatched or unjustified attestations; existence is never verification."""
    if document.get("schema_version") != "quality-gate-labels/1":
        raise ValueError("Unknown labels schema")
    if document.get("dataset_id") != dataset["dataset_id"]:
        raise ValueError("Labels belong to another dataset")
    if not isinstance(document.get("history"), list):
        raise ValueError("Label history must be retained")
    expected = {c["id"]: c for c in dataset["cases"]}
    labels = document.get("labels")
    if not isinstance(labels, list) or len(labels) != len(expected):
        raise ValueError("All case IDs must be retained exactly once")
    if {v.get("case_id") for v in labels} != set(expected):
        raise ValueError("Unknown, duplicate or missing case IDs")
    for v in labels:
        for key in ("reviewer", "notes", "error_id"):
            if not isinstance(v.get(key), str):
                raise ValueError("Label text fields must be strings")
        if v.get("verdict") is not None and v["verdict"] not in LABELS:
            raise ValueError("Unknown verdict")
        kind = expected[v["case_id"]]["kind"]
        allowed = (
            {"confirmed_error", "false_alarm", "uncertain"}
            if kind == "warning"
            else {"missed_error", "no_error_found", "uncertain"}
        )
        if v.get("verdict") is not None and v["verdict"] not in allowed:
            raise ValueError("Verdict does not match review scope")
        if v.get("impact") not in {"unassessed", "critical", "major", "minor_format", "none"}:
            raise ValueError("Unknown impact")
        for flag in (
            "verified",
            "source_checked",
            "independent_source_judgment",
            "catalog_checked",
        ):
            if type(v.get(flag)) is not bool:
                raise ValueError("Verification flags must be booleans")
        if v["verified"]:
            if not all(
                (
                    v.get("reviewer", "").strip(),
                    v.get("verdict"),
                    v.get("notes", "").strip(),
                    v.get("reviewed_at"),
                    v["source_checked"],
                    v["independent_source_judgment"],
                )
            ):
                raise ValueError("Verified review requires reviewer, source, notes and timestamp")
            try:
                reviewed = datetime.fromisoformat(v["reviewed_at"])
            except (TypeError, ValueError) as exc:
                raise ValueError("Review time must be an ISO timestamp") from exc
            if reviewed.tzinfo is None:
                raise ValueError("Review time needs a timezone")
            if v["verdict"] in {"confirmed_error", "missed_error"}:
                if not v.get("error_id", "").strip() or v["impact"] in {"unassessed", "none"}:
                    raise ValueError("Verified errors require a deduplication ID and impact")
            if v["verdict"] == "missed_error" and not v["catalog_checked"]:
                raise ValueError("Check the full warning catalog before declaring a missed error")
    return document


def render_html(dataset):
    html = (HERE / "review.html").read_text(encoding="utf-8")
    payload = json.dumps(dataset, ensure_ascii=True).replace("<", "\\u003c")
    return html.replace("__DATASET_JSON__", payload)


def snapshot():
    files = {}
    bases = [
        ROOT / "src",
        ROOT / "docs",
        ROOT / "data/handoff/1404",
        ROOT / "data/review-studio",
        ROOT / "data/raw/1404",
        ROOT / "data/raw/1405",
        GATE,
    ] + list((ROOT / "data/benchmarks").glob("1405-phase3d[12]*"))
    for base in bases:
        for path in base.rglob("*"):
            if (
                path.is_file()
                and not any(
                    p in path.parts for p in ("__pycache__", ".pytest_cache", ".ruff_cache")
                )
                and path.suffix not in (".sqlite3", ".db")
                and not path.name.endswith(("-wal", "-shm"))
                and not path.name.startswith(".env")
            ):
                files[str(path)] = sha(path)
    tables = {}
    for path in (ROOT / "data/review-studio").rglob("*.sqlite3"):
        with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)) as con:
            con.execute("BEGIN")
            names = con.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
            tables[str(path)] = {}
            for (name,) in names:
                quoted = name.replace('"', '""')
                rows = sorted(con.execute(f'SELECT * FROM "{quoted}"').fetchall(), key=repr)
                tables[str(path)][name] = hashlib.sha256(
                    json.dumps(rows, sort_keys=True, ensure_ascii=False).encode()
                ).hexdigest()
    return {"files": files, "review_tables": tables}


def prepare(output):
    if output.exists():
        raise FileExistsError("Use a new directory; existing workspaces are never overwritten")
    before = snapshot()
    records, result = read(BASE / "evidence-ir.json"), read(BASE / "warnings.json")
    if len(records) != 30 or len(result["warnings"]) != 73:
        raise ValueError("Expected frozen 30-output/73-warning evidence")
    dataset = make_dataset(records, result)
    dataset["input_hashes"] = {
        str(BASE / name): sha(BASE / name) for name in ("warnings.json", "evidence-ir.json")
    }
    output.mkdir(parents=True, exist_ok=False)
    (output / "assets").mkdir()
    copied = {}
    for case in dataset["cases"]:
        for image in case["images"]:
            p = Path(image["original_path"]).resolve()
            if not p.is_relative_to(ROOT) or p.suffix.lower() not in (".png", ".webp", ".jpg"):
                raise ValueError(
                    "Only existing source raster images inside the project are allowed"
                )
            if sha(p) != image["sha256"]:
                raise ValueError("Source image hash mismatch")
            relative = f"assets/{image['sha256']}{p.suffix.lower()}"
            if relative not in copied:
                shutil.copyfile(p, output / relative)
                copied[relative] = image["sha256"]
            image["local_path"] = relative
    save(output / "review-dataset.json", dataset)
    save(output / "labels.template.json", labels_template(dataset))
    with (output / "index.html").open("x", encoding="utf-8") as stream:
        stream.write(render_html(dataset))
    for name in ("review.js", "review.css"):
        shutil.copyfile(HERE / name, output / name)
    shutil.copyfile(HERE / "REVIEW_INSTRUCTIONS.md", output / "REVIEW_INSTRUCTIONS.md")
    shutil.copyfile(HERE / "RETRY_CRITERIA.md", output / "RETRY_CRITERIA.md")
    shutil.copyfile(HERE / "CALIBRATION_STATUS.md", output / "calibration-report.md")
    save(
        output / "workspace-summary.json",
        {
            "status": "READY_FOR_HUMAN_REVIEW_METRICS_PENDING",
            "records_reused": len(records),
            "warnings_reused": len(result["warnings"]),
            "sampled_warnings": len(WARNING_IDS),
            "warning_rules": dict(
                Counter(c["warning"]["rule"] for c in dataset["cases"] if c["warning"])
            ),
            "unflagged_fields": len(CONTROL_FIELDS),
            "questions": len({c["question"] for c in dataset["cases"]}),
            "verified_labels": 0,
            "warning_precision_reviewed_sample": None,
            "critical_errors_detected": None,
            "critical_errors_missed": None,
            "full_dataset_precision": None,
            "full_dataset_recall": None,
            "live_API_requests": 0,
            "gate_rerun": False,
            "automatic_corrections": False,
        },
    )
    save(output / "preservation-before.json", before)
    after = snapshot()
    changed = [p for p, digest in before["files"].items() if after["files"].get(p) != digest]
    if changed or before["review_tables"] != after["review_tables"]:
        raise RuntimeError("Protected source/data state changed during preparation")
    save(
        output / "preservation-after.json",
        {
            "protected_files_checked": len(before["files"]),
            "changed_files": changed,
            "review_databases_checked": len(after["review_tables"]),
            "review_tables_unchanged": True,
            "copied_image_hashes": copied,
            "live_API_requests": 0,
        },
    )
    return dataset


def main():
    attempts = forbid_network()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    dataset = prepare(args.output.resolve())
    assert not attempts
    print(json.dumps({"cases": len(dataset["cases"]), "verified_labels": 0, "API_requests": 0}))


if __name__ == "__main__":
    main()
