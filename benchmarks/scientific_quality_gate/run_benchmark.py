"""Reproducible, network-blocked evaluation of existing Phase 3D evidence."""

import argparse
import html
import importlib.util
import json
import os
import sys
from collections import Counter
from pathlib import Path

from quality_gate.engine import check_records
from quality_gate.evidence import load_benchmarks, sha
from quality_gate.notation import COMMANDS, DANGEROUS
from quality_gate.offline import forbid_network

ROOT = Path(__file__).resolve().parents[2]


def save(path, value):
    with path.open("x", encoding="utf-8") as stream:
        json.dump(value, stream, ensure_ascii=False, indent=2, allow_nan=False)
        stream.write("\n")


def preservation():
    path = ROOT / "data/benchmarks/1405-phase3b5-evaluation-20261118/run_evaluation.py"
    spec = importlib.util.spec_from_file_location("preservation", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main():
    attempts = forbid_network()
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=False)
    protected = preservation()
    files = protected.protected_files()
    for base in (ROOT / "data/benchmarks").glob("1405-phase3d*"):
        if base == output:
            continue
        for path in base.rglob("*"):
            if (
                path.is_file()
                and "__pycache__" not in path.parts
                and not (path.name == ".env" or path.name.startswith(".env."))
            ):
                files[str(path)] = sha(path)
    for path in (ROOT / "benchmarks/gemini_eval").rglob("*"):
        if (
            path.is_file()
            and not any(
                p in path.parts for p in (".venv", "__pycache__", ".pytest_cache", ".ruff_cache")
            )
            and not (path.name == ".env" or path.name.startswith(".env."))
        ):
            files[str(path)] = sha(path)
    before = {"files": files, "review_tables": protected.review_state()}
    save(output / "preservation-before.json", before)
    records = load_benchmarks(ROOT)
    save(output / "evidence-ir.json", records)
    result = check_records(records)
    assert result == check_records(records), "Nondeterministic gate"
    save(output / "warnings.json", result)
    save(
        output / "tex-profile.json",
        {
            "name": "conservative-static-tex-subset/1",
            "allowed_commands": sorted(COMMANDS),
            "excluded_commands": sorted(DANGEROUS),
            "complete_MathJax_compiler": False,
            "frontend_config_path": str(ROOT / "src/konkur/review/static/math-config.js"),
            "frontend_config_sha256": sha(ROOT / "src/konkur/review/static/math-config.js"),
            "difference": "Stricter macros/extensions. Unknown does not mean invalid TeX.",
        },
    )
    findings = result["warnings"]
    probes = [
        ("Q28 stored control-character corruption", "CONTROL_CHARACTER_TEXT", "1405:q028", None),
        ("Q28 malformed root", "INCOMPLETE_ROOT_SYNTAX", "1405:q028", None),
        ("Q28 competing option readings", "CROSS_OUTPUT_MATH_CONFLICT", "1405:q028", None),
        (
            "Q28 lambda/number internal contradiction",
            "INTERNAL_REPRESENTATION_CONFLICT",
            "1405:q028",
            None,
        ),
        ("Q28 marker inside math", "OPTION_MARKER_INSIDE_MATH", "1405:q028", None),
        ("Q28 source-box disagreement", "SOURCE_BOX_DISAGREEMENT", "1405:q028", None),
        ("Q37 MinerU repeated sequence", "REPETITIVE_MATH_SEQUENCE", "1405:q037", "B_MinerU"),
        ("Q55 missing peer figure association", "PEER_VISUAL_COVERAGE", "1405:q055", "PaddleOCR"),
        ("Q76 missing peer diagrams", "PEER_VISUAL_COVERAGE", "1405:q076", "PaddleOCR"),
    ]
    evaluation = []
    for name, rule, question, variant in probes:
        hits = [
            w["id"]
            for w in findings
            if w["rule"] == rule
            and w["question"] == question
            and (variant is None or variant in w["record"])
        ]
        evaluation.append(
            {
                "diagnostic_observation": name,
                "rule": rule,
                "warning_ids": hits,
                "detected": bool(hits),
                "independent_verified_error": False,
                "assessment_note": (
                    "Normalized whole-question strings contain decoded JSON controls, not "
                    "literal root/rho commands. No command restoration or corrupted-text "
                    "semantic comparison is attempted."
                    if name in ("Q28 malformed root", "Q28 competing option readings")
                    else "Exploratory observation, not an independently verified error label"
                ),
            }
        )
    save(
        output / "rule-evaluation.json",
        {
            "role": "Development diagnostic probes, not independent accuracy evaluation",
            "probes": evaluation,
            "independently_verified_scientific_error_references": 0,
            "precision": None,
            "recall": None,
            "false_positive_count": None,
            "false_negative_count": None,
            "reference_evidence": str(
                ROOT / "data/benchmarks/1405-phase3d1-20261118/accuracy-metrics.json"
            ),
            "limitations": [
                "Q37 zero-to-circle diagnostic is not inferable from valid syntax alone.",
                "Consistent but wrong readings across every peer evade disagreement checks.",
                "Wrong nonempty table cells and clipped diagram content need source review.",
                "Disagreement may involve mathematically equivalent legitimate readings.",
            ],
        },
    )
    save(
        output / "selective-retry-policy.json",
        {
            "status": "PROPOSAL_ONLY_NO_EXECUTOR",
            "live_calls_this_phase": 0,
            "request_budget_per_authorized_run": 1,
            "per_question": 1,
            "per_region": 1,
            "model_fallback": False,
            "SDK_attempts_if_later_authorized": 1,
            "transport_retries": 0,
            "application_retries": 0,
            "max_input_token_budget": 2000,
            "max_output_tokens": 2048,
            "max_combined_token_budget": 4048,
            "input_budget_enforcement": "Require a trustworthy offline upper bound; do not send "
            "if the input bound cannot be established. No token-count API.",
            "eligibility": [
                "An explicit later user authorization and confirmed Free Tier",
                "A content conflict or genuinely missing field, not a formatting-only warning",
                "One existing source-reviewed crop with checksum and page coordinates",
                "Manual selection among eligible regions; no supposed correct reading chosen",
            ],
            "never_retry_for_rules_alone": [
                "MATH_OUTSIDE_DELIMITERS",
                "OPTION_MARKER_INSIDE_MATH",
                "COMMAND_OUTSIDE_PROFILE",
                "INCOMPLETE_ROOT_SYNTAX",
                "UNBALANCED_TEX_BRACES",
                "UNBALANCED_MATH_DELIMITERS",
                "SOURCE_BOX_DISAGREEMENT",
                "REFERENCED_ASSET_INVALID",
                "OPTION_ARRAY_ORDER",
                "TABLE_STRUCTURE_REVIEW",
                "PEER_VISUAL_COVERAGE",
                "REPETITIVE_MATH_SEQUENCE",
            ],
            "remaining_uncertainty": "Human review; keep conflicting readings and history",
            "stop_on": [
                "quota",
                "billing",
                "authentication",
                "service error",
                "ambiguous response",
            ],
            "approval_after_retry": "Never automatic, even if readings agree",
        },
    )
    counts = Counter(w["rule"] for w in findings)
    summary = {
        "records": len(records),
        "questions": len({r["question"] for r in records}),
        "warnings": len(findings),
        "by_rule": dict(sorted(counts.items())),
        "by_severity": dict(Counter(w["severity"] for w in findings)),
        "live_API_requests": 0,
        "network_attempts": attempts,
        "cloud_clients_imported": [
            name for name in ("google.genai", "httpx", "requests", "dotenv") if name in sys.modules
        ],
        "independent_accuracy_metrics": None,
        "correctness_verified": False,
    }
    save(output / "summary.json", summary)
    assert not summary["cloud_clients_imported"]
    # Escaped static artifacts; no executable markup from extracted content.
    rows = []
    for w in findings:
        links = []
        for evidence in w["provenance"]:
            for key in ("input_json", "image_path"):
                path = evidence.get("source", {}).get(key)
                if path and Path(path).resolve().is_relative_to(ROOT):
                    href = os.path.relpath(path, output).replace("\\", "/")
                    links.append(
                        '<a href="'
                        + html.escape(href, quote=True)
                        + '">'
                        + html.escape(key)
                        + "</a>"
                    )
        rows.append(
            "<tr><td>"
            + html.escape(w["question"])
            + "</td><td>"
            + html.escape(w["record"])
            + "</td><td>"
            + html.escape(w["severity"])
            + "</td><td>"
            + html.escape(w["rule"])
            + "</td><td>"
            + html.escape(w["field"])
            + "</td><td><pre>"
            + html.escape(
                json.dumps(
                    {"detail": w["detail"], "source": w["provenance"]}, ensure_ascii=False, indent=2
                )
            )
            + "</pre>"
            + " · ".join(links)
            + "</td></tr>"
        )
    document = """<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy"
content="default-src 'none'; style-src 'unsafe-inline'; base-uri 'none'">
<title>Offline scientific quality warnings</title>
<style>body{font:15px system-ui;margin:24px;color:#172536}table{border-collapse:collapse;width:100%}
td,th{border:1px solid #ccc;padding:8px;vertical-align:top}pre{white-space:pre-wrap;
overflow-wrap:anywhere;
max-width:680px;font:12px/1.6 monospace}th{background:#edf1f6}</style>
<h1>Offline scientific extraction quality gate</h1>
<p>Warnings request review. No reading selected, no corrections, no correctness certificate.
Zero live requests. No independent scientific-text reference: precision/recall are unavailable.</p>
<p><a href="report.md">Report</a> · <a href="warnings.json">Warnings JSON</a> ·
<a href="rule-evaluation.json">Rule evaluation</a> ·
<a href="selective-retry-policy.json">Proposed retry policy (not executed)</a></p>"""
    document += "<pre>" + html.escape(json.dumps(summary, indent=2)) + "</pre>"
    document += "<table><tr><th>Question</th><th>Candidate</th><th>Severity</th><th>Rule</th>"
    document += "<th>Field</th><th>Evidence and source provenance</th></tr>" + "".join(rows)
    (output / "warnings.html").write_text(document + "</table></html>", encoding="utf-8")
    changed = [p for p, expected in files.items() if not Path(p).is_file() or sha(p) != expected]
    review = protected.review_state()
    assert not changed and review == before["review_tables"]
    assert not attempts
    save(
        output / "preservation-after.json",
        {
            "protected_files_checked": len(files),
            "changed_files": changed,
            "review_database_count": len(review),
            "review_tables_unchanged": True,
            "network_attempts": attempts,
            "live_API_requests": 0,
        },
    )
    implementation = {
        str(p.relative_to(ROOT)): sha(p)
        for p in Path(__file__).parent.rglob("*")
        if p.is_file()
        and not any(x in p.parts for x in ("__pycache__", ".pytest_cache", ".ruff_cache"))
    }
    save(output / "implementation-hashes.json", implementation)
    print(json.dumps(summary))


if __name__ == "__main__":
    main()
