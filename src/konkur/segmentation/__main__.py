"""CLI for OCR-to-candidate segmentation, not Review Studio import or publication."""

import argparse
import json
import platform
import sys
import time
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path

from konkur.segmentation.engine import segment
from konkur.segmentation.evaluation import coverage, evaluate
from konkur.segmentation.evidence import retain_evidence
from konkur.segmentation.regions import digest, load_regions, read


def selection(value):
    result = []
    for item in value.split(","):
        if "-" in item:
            a, b = map(int, item.split("-"))
            result.extend(range(a, b + 1))
        else:
            result.append(int(item))
    if not result or len(set(result)) != len(result) or min(result) < 1:
        raise ValueError("Pages must be unique positive integers/ranges")
    return result


def save(path, value):
    with path.open("x", encoding="utf-8") as stream:
        json.dump(value, stream, ensure_ascii=False, indent=2, allow_nan=False)
        stream.write("\n")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--summary", type=Path, required=True)
    parser.add_argument("--pdf", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument(
        "--pages", help="Question-page scope only, e.g. 2-26; never process a key as questions"
    )
    parser.add_argument(
        "--expected-numbers", help="Diagnostic inventory only, e.g. 1-115; not used for detection"
    )
    parser.add_argument("--reference", type=Path, help="Independent reference for evaluation ONLY")
    parser.add_argument(
        "--no-crops",
        action="store_true",
        help="Keep source page/bbox references without rendering crops",
    )
    args = parser.parse_args(argv)
    output = args.output.resolve()
    if output.exists():
        parser.error("Output already exists; choose a fresh directory")
    started = time.perf_counter()
    stages = []

    def timed(name, operation):
        start = time.perf_counter()
        value = operation()
        stages.append({"stage": name, "wall_seconds": time.perf_counter() - start})
        return value

    try:
        ir = timed("normalize_and_verify_sources", lambda: load_regions(args.summary, args.pdf))
        pages = selection(args.pages) if args.pages else [p["number"] for p in ir["pages"]]
        if not set(pages) <= {p["number"] for p in ir["pages"]}:
            raise ValueError("Selected page has no OCR sample")
        expected = selection(args.expected_numbers) if args.expected_numbers else None
        result = timed("segment", lambda: segment(ir, pages))
        output.mkdir(parents=True, exist_ok=False)
        timed(
            "retain_source_evidence", lambda: retain_evidence(result, ir, output, not args.no_crops)
        )
        # Reference is read only after candidate generation. Never passed to segment().
        reference = read(args.reference) if args.reference else None
        metrics = timed("evaluate", lambda: evaluate(result, reference))
        diagnostics = coverage(result, expected)
        index = {r["id"]: r for r in ir["regions"]}
        changes = 0
        for c in result["candidates"]:
            native = sorted(
                c["region_ids"],
                key=lambda rid: (index[rid]["page_number"], index[rid]["native_reading_order"]),
            )
            changes += native != c["region_ids"]
        diagnostics["candidates_with_native_order_changed"] = changes
        diagnostics["reading_order_error_count"] = metrics["reading_order_errors"]
        diagnostics["failed_ocr_pages"] = ir["failed_ocr_pages"]
        save(output / "regions.json", ir)
        save(output / "candidates.json", result)
        save(output / "diagnostics.json", diagnostics)
        save(output / "evaluation.json", metrics)
        save(
            output / "reference.template.json",
            {
                "schema_version": "segmentation-reference/1",
                "source_sha256": ir["source"]["sha256"],
                "verified": False,
                "independent_of_ocr": False,
                "reviewer": None,
                "verified_at": None,
                "scope": "complete_selected_pages",
                "pages": pages,
                "questions": [],
                "instructions": "Annotate original source independently. Each question: number, "
                "spans[{page,bbox_points}], options[{position,spans}], optional "
                "reading_order_region_ids. Include every question on selected pages. "
                "Never copy predictions as truth.",
            },
        )
        save(
            output / "review-queue.json",
            [
                {
                    "candidate_id": c["id"],
                    "number": c["number"],
                    "status": c["completeness_status"],
                    "warnings": c["warnings"],
                    "source_pages": c["source_pages"],
                    "approved": False,
                }
                for c in result["candidates"]
            ],
        )
        unchanged = all(digest(path) == expected_sha for path, expected_sha in ir["inputs"].items())
        unchanged = unchanged and digest(args.pdf) == ir["source"]["sha256"]
        if not unchanged:
            raise ValueError("An input changed during segmentation")
        save(
            output / "run.json",
            {
                "argv": [sys.executable, "-m", "konkur.segmentation", *(argv or sys.argv[1:])],
                "cwd": str(Path.cwd()),
                "created_at": datetime.now(UTC).isoformat(),
                "python": sys.version,
                "platform": platform.platform(),
                "stages": stages,
                "wall_seconds": time.perf_counter() - started,
                "segmentation_inputs": [str(args.summary.resolve()), str(args.pdf.resolve())],
                "reference_used_only_after_segmentation": True,
                "evaluation_reference": {
                    "path": str(args.reference.resolve()),
                    "sha256": digest(args.reference),
                }
                if args.reference
                else None,
                "input_hashes_unchanged": unchanged,
                "review_status": "unreviewed",
                "configuration": {
                    "algorithm": "geometry-label-abstention/v2",
                    "selected_pages": pages,
                    "expected_numbers_used_only_for_diagnostics": expected,
                    "region_text_ocr_model_unchanged": True,
                },
            },
        )
        warn = Counter(w for c in result["candidates"] for w in set(c["warnings"]))
        report = (
            "# OCR question segmentation diagnostics\n\n"
            "All candidates are unreviewed. This directory contains intermediate artifacts.\n\n"
            f"Normalized regions: {len(ir['regions'])}. Candidates: {len(result['candidates'])}. "
            f"Four-option candidates: {diagnostics['four_option_candidates']}.\n\n"
            f"Accuracy evaluation: **{metrics['status']}**. "
            f"Independent matches: {len(metrics['independently_verified_matches'])}.\n\n"
            "Source crops are reference evidence; they can include other questions. "
            "They are not contract content images. "
            "Possible equations, circuits, tables and diagrams remain in source pixels. "
            "Missing option labels and numbers are never filled from sequence or expected counts. "
            "Plain OCR is HTML-escaped in contract_fragment; missing options remain null there. "
            "No LaTeX, official answer, verified passage or asset placeholder is manufactured.\n\n"
            "## Coverage\n\n```json\n"
            + json.dumps(diagnostics, ensure_ascii=False, indent=2)
            + "\n```\n\n"
            "## Warning counts\n\n```json\n" + json.dumps(warn, indent=2) + "\n```\n\n"
            "## Candidates\n\n| Candidate | Number | Pages | Options | Status |\n"
            "|---|---|---|---|---|\n"
            + "\n".join(
                f"| {c['id']} | {c['number']} | {c['source_pages']} | "
                f"{[o['position'] for o in c['options']]} | {c['completeness_status']} |"
                for c in result["candidates"]
            )
            + "\n\nSee candidates.json for text, decisions, source references and shared context. "
            "regions.json retains every input region, including margins and unassigned content.\n"
        )
        with (output / "report.md").open("x", encoding="utf-8") as stream:
            stream.write(report)
        save(
            output / "SHA256SUMS.json",
            {
                str(p.relative_to(output)).replace("\\", "/"): digest(p)
                for p in sorted(output.rglob("*"))
                if p.is_file()
            },
        )
    except (OSError, ValueError, KeyError) as exc:
        print(json.dumps({"status": "failed", "type": type(exc).__name__, "error": str(exc)}))
        return 1
    print(
        json.dumps(
            {
                "status": "completed_unreviewed",
                "output": str(output),
                "coverage": diagnostics,
                "evaluation": metrics,
            },
            ensure_ascii=False,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
