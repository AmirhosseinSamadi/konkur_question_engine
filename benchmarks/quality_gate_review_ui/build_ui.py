"""Presentation-only upgrade of an existing calibration workspace, preserving all inputs."""

import argparse
import json
import shutil
import sys
from pathlib import Path

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "benchmarks/quality_gate_calibration"))
from prepare import sha, snapshot, validate_labels  # noqa: E402
from quality_gate.offline import forbid_network  # noqa: E402

SOURCE = ROOT / "data/benchmarks/1405-phase3d2g-20261118/review-workspace"


def save(path, value):
    with path.open("x", encoding="utf-8") as f:
        json.dump(value, f, ensure_ascii=False, indent=2)
        f.write("\n")


def label_helpers():
    # Reuse the exact established schema/validation, without changing evaluation behavior.
    original = (ROOT / "benchmarks/quality_gate_calibration/review.js").read_text("utf-8")
    return (
        '"use strict";\n' + original[original.index("const data =") : original.index("let state=")]
    )


def render_html(raw_dataset):
    # The outer JSON transport is decoded once by labels.js. Never unescape field strings again.
    json.loads(raw_dataset)
    return (
        (HERE / "index.html")
        .read_text("utf-8")
        .replace("__DATASET_JSON__", raw_dataset.replace("<", "\\u003c"))
    )


def build(source, output):
    source, output = source.resolve(), output.resolve()
    if output.exists():
        raise FileExistsError(
            "Choose a new output folder; previous artifacts are never overwritten"
        )
    raw = (source / "review-dataset.json").read_text("utf-8-sig")
    dataset = json.loads(raw)
    validate_labels(dataset, json.loads((source / "labels.template.json").read_text("utf-8-sig")))
    before = snapshot()
    original_files = {str(p): sha(p) for p in source.rglob("*") if p.is_file()}
    output.mkdir(parents=True, exist_ok=False)
    copied = {}
    for c in dataset["cases"]:
        for im in c["images"]:
            path = (source / im["local_path"]).resolve()
            if not path.is_relative_to(source / "assets") or sha(path) != im["sha256"]:
                raise ValueError("Source asset is unsafe or its checksum differs")
            target = output / im["local_path"]
            if im["local_path"] not in copied:
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(path, target)
                copied[im["local_path"]] = sha(target)
    for name in ("review-dataset.json", "labels.template.json"):
        shutil.copyfile(source / name, output / name)
    for name in ("preview.js", "review.js", "review.css", "math-config.js", "REVIEW_GUIDE.md"):
        shutil.copyfile(HERE / name, output / name)
    (output / "labels.js").write_text(label_helpers(), encoding="utf-8")
    (output / "index.html").write_text(render_html(raw), encoding="utf-8")
    vendor = ROOT / "src/konkur/review/static/vendor"
    for name in ("tex-svg.js", "ui/safe.js", "MATHJAX-LICENSE", "manifest.json"):
        target = output / "vendor" / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(vendor / name, target)
    after = snapshot()
    changes = [p for p, digest in before["files"].items() if after["files"].get(p) != digest]
    source_changes = [p for p, digest in original_files.items() if sha(p) != digest]
    if changes or source_changes or before["review_tables"] != after["review_tables"]:
        raise RuntimeError("Prior source or review state changed")
    save(output / "preservation-before.json", before)
    save(output / "original-workspace-hashes.json", original_files)
    save(
        output / "build-verification.json",
        {
            "previous_workspace": str(source),
            "previous_workspace_files_unchanged": len(original_files),
            "protected_files_unchanged": len(before["files"]),
            "review_databases_unchanged": len(before["review_tables"]),
            "dataset_id": dataset["dataset_id"],
            "dataset_sha256": sha(source / "review-dataset.json"),
            "dataset_copied_byte_identically": sha(source / "review-dataset.json")
            == sha(output / "review-dataset.json"),
            "template_copied_byte_identically": sha(source / "labels.template.json")
            == sha(output / "labels.template.json"),
            "label_validation_reused_unchanged": True,
            "source_assets": copied,
            "live_API_requests": 0,
            "extraction_or_gate_execution": False,
            "migration": (
                "Stable dataset ID/storage key; import an existing labels JSON if the browser "
                "isolates local-file storage by path. "
                "Original page and saved files remain available."
            ),
        },
    )
    return dataset


def main():
    attempts = forbid_network()
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source", type=Path, default=SOURCE)
    p.add_argument("--output", type=Path, required=True)
    args = p.parse_args()
    dataset = build(args.source, args.output)
    assert not attempts
    print(
        json.dumps(
            {
                "cases": len(dataset["cases"]),
                "dataset_id_unchanged": dataset["dataset_id"],
                "API_requests": 0,
            }
        )
    )


if __name__ == "__main__":
    main()
