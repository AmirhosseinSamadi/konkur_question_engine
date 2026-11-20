import copy
import json
import subprocess
import sys
from pathlib import Path

import pytest

from quality_gate.engine import asset_ok, check_records
from quality_gate.notation import syntax_issues


def source(box=None, pdf="example-source"):
    return {
        "page": 1,
        "pdf_sha256": pdf,
        "bbox_points": box or [0, 0, 100, 100],
        "input_json": "synthetic-fixture.json",
        "json_pointer": "/",
    }


def record(identifier="a", values=None):
    values = values or [r"\(a\)", r"\(b\)", r"\(c\)", r"\(d\)"]
    return {
        "id": identifier,
        "question": "fixture:1",
        "source": source(),
        "assets": [],
        "fields": [
            {
                "path": "/statement",
                "role": "statement",
                "text": "Fixture statement",
                "source": source(),
                "formulae": [],
                "comparison_group": "statement",
            }
        ]
        + [
            {
                "path": f"/options/{i}",
                "role": "option",
                "slot": i + 1,
                "text": value,
                "source": source(),
                "formulae": [],
                "comparison_group": f"option:{i + 1}",
            }
            for i, value in enumerate(values)
        ],
    }


def rules(records):
    return {w["rule"] for w in check_records(records)["warnings"]}


@pytest.mark.parametrize(
    "tex",
    [
        r"\(\rho+\pi+\lambda+\circ\)",
        r"\(\sqrt{3}\)",
        r"\(\sqrt[3]{x}\)",
        r"\(\root 3 \of{x}\)",
        r"\(\frac{1}{2}\)",
        r"\(\alpha_{i}^{2}\)",
    ],
)
def test_legal_symbols_and_roots_not_blacklisted(tex):
    assert syntax_issues(tex) == []


@pytest.mark.parametrize(
    ("tex", "expected"),
    [
        (r"\(\root{3}\)", "INCOMPLETE_ROOT_SYNTAX"),
        (r"\(\frac{1}{2\)", "UNBALANCED_TEX_BRACES"),
        (r"\(x\]", "UNBALANCED_MATH_DELIMITERS"),
        (r"\[\sqrt{2} (1 \]", "OPTION_MARKER_INSIDE_MATH"),
        (r"\(\notARealCommand{x}\)", "COMMAND_OUTSIDE_PROFILE"),
        (r"\(\require{html}\)", "DISALLOWED_TEX_COMMAND"),
        (r"\frac{1}{2}", "MATH_OUTSIDE_DELIMITERS"),
    ],
)
def test_static_syntax_signals(tex, expected):
    assert expected in {r[0] for r in syntax_issues(tex)}


def test_raw_formula_not_flagged_for_missing_delimiters():
    assert syntax_issues(r"\frac{1}{2}", raw_math=True) == []


def test_internal_conflict_is_generic_and_no_reading_selected():
    r = record()
    f = r["fields"][0]
    f["text"] = r"y=\frac{\beta}{x^2+7}"
    f["formulae"] = [{"text": r"y=\frac{9}{x^2+7}", "path": "/formula", "source": source()}]
    result = check_records([r])
    assert "INTERNAL_REPRESENTATION_CONFLICT" in {w["rule"] for w in result["warnings"]}
    conflict = next(
        w for w in result["warnings"] if w["rule"] == "INTERNAL_REPRESENTATION_CONFLICT"
    )
    assert conflict["correct_reading_selected"] is False
    assert len(conflict["provenance"]) == 2
    assert f["text"] == r"y=\frac{\beta}{x^2+7}"


def test_equivalent_digits_spacing_and_powers_are_not_content_conflicts():
    left, right = record("a"), record("b")
    left["fields"][0]["text"] = r"\(y=x^{2}+۴\)"
    right["fields"][0]["text"] = r"\[ y = x^2 + 4 \]"
    assert "CROSS_OUTPUT_MATH_CONFLICT" not in rules([left, right])


def test_symbol_disagreement_does_not_apply_specific_substitution():
    a, b = record("a"), record("b")
    a["fields"][1]["text"] = r"\(\frac{5\theta}{7}+3\)"
    b["fields"][1]["text"] = r"\(\frac{5\sigma}{7}+3\)"
    assert "CROSS_OUTPUT_MATH_CONFLICT" in rules([a, b])
    assert a["fields"][1]["text"] == r"\(\frac{5\theta}{7}+3\)"


def test_mismatched_scope_or_document_not_compared():
    a, b = record("a"), record("b")
    a["fields"][1]["text"] = r"\(\frac{5\theta}{7}+3\)"
    b["fields"][1]["text"] = r"\(\frac{5\sigma}{7}+3\)"
    b["fields"][1]["source"] = source(pdf="different-document")
    assert "CROSS_OUTPUT_MATH_CONFLICT" not in rules([a, b])
    b["fields"][1]["source"] = source()
    b["fields"][1].pop("comparison_group")
    assert "CROSS_OUTPUT_MATH_CONFLICT" not in rules([a, b])


def test_duplicate_lhs_is_ambiguous_not_selected_for_internal_comparison():
    r = record()
    r["fields"][0].update(
        text=r"y=1, y=2", formulae=[{"text": "y=3", "path": "/formula", "source": source()}]
    )
    assert "INTERNAL_REPRESENTATION_CONFLICT" not in rules([r])


def test_missing_empty_duplicate_slots_and_marker_disagreement():
    r = record()
    r["fields"].pop()
    r["fields"][1]["text"] = " "
    r["fields"][2]["slot"] = 1
    r["fields"][3]["marker"] = "۲)"
    found = rules([r])
    assert {"MISSING_OPTION", "EMPTY_FIELD", "OPTION_SLOT_CONFLICT"} <= found


def test_array_order_warning():
    r = record()
    r["fields"][1], r["fields"][2] = r["fields"][2], r["fields"][1]
    assert "OPTION_ARRAY_ORDER" in rules([r])


def test_visual_only_options_are_not_empty_text_errors(tmp_path):
    asset = tmp_path / "source.png"
    asset.write_bytes(b"synthetic asset fixture")
    r = record(values=["", "", "", ""])
    r["assets"] = [
        {"root": str(tmp_path), "path": "source.png", "role": f"option:{slot}"}
        for slot in range(1, 5)
    ]
    assert "EMPTY_FIELD" not in rules([r])


def test_missing_or_escaped_assets(tmp_path):
    r = record()
    r["assets"] = [{"root": str(tmp_path), "path": "missing.png", "role": "option:1"}]
    assert "REFERENCED_ASSET_INVALID" in rules([r])
    assert asset_ok({"root": str(tmp_path), "path": "../outside.png"})[0] is False
    assert asset_ok({"root": str(tmp_path), "path": ".env"})[0] is False


def test_checksum_mismatch(tmp_path):
    (tmp_path / "source.png").write_bytes(b"changed")
    assert asset_ok({"root": str(tmp_path), "path": "source.png", "sha256": "wrong"}) == (
        False,
        "checksum mismatch",
    )


def test_peer_visual_disagreement_does_not_assert_truth(tmp_path):
    (tmp_path / "source.png").write_bytes(b"synthetic")
    a, b = record("a"), record("b")
    b["assets"] = [{"root": str(tmp_path), "path": "source.png", "role": "statement"}]
    result = check_records([a, b])
    warning = next(w for w in result["warnings"] if w["rule"] == "PEER_VISUAL_COVERAGE")
    assert warning["detail"]["peer_visuals_are_verified_reference"] is False


def test_source_box_disagreement_is_not_boundary_accuracy():
    a, b = record("a"), record("b")
    a["fields"][1]["source"] = source([0, 0, 10, 10])
    b["fields"][1]["source"] = source([30, 30, 40, 40])
    assert "SOURCE_BOX_DISAGREEMENT" in rules([a, b])


def test_deterministic_nonmutating_output():
    r = record()
    r["fields"][1]["text"] = r"\root{5}"
    original = copy.deepcopy(r)
    a, b = check_records([r]), check_records([r])
    assert a == b and original == r
    assert all(
        w["severity"] in ("info", "medium", "high") and w["field"] and w["provenance"] and w["rule"]
        for w in a["warnings"]
    )


def test_safe_output_is_not_mathematical_certificate():
    r = record(values=[r"\(\circ\)"] * 4)
    result = check_records([r])
    assert not result["warnings"]
    assert result["record_status"]["a"] == "no_warning_detected_not_proof_of_correctness"
    assert result["correctness_verified"] is False


def test_incomplete_table_structure():
    r = record()
    r["tables"] = [{"path": "/tables/0", "rows": [["a", "b"], ["c"]]}]
    assert "TABLE_STRUCTURE_REVIEW" in rules([r])


def test_offline_guard_blocks_before_network_dispatch():
    code = (
        "from quality_gate.offline import forbid_network; forbid_network(); "
        "import socket; socket.socket().connect(('127.0.0.1', 9))"
    )
    result = subprocess.run(
        [sys.executable, "-c", code],
        capture_output=True,
        text=True,
        cwd=Path(__file__).resolve().parents[1],
        timeout=10,
    )
    assert result.returncode != 0
    assert "Offline quality gate forbids" in result.stderr


def test_ordinary_formatting_never_generates_semantic_conflict():
    a, b = record("a"), record("b")
    a["fields"][1]["text"] = r"(۱) \(\frac{1}{2}\)"
    b["fields"][1]["text"] = r"\[ \frac{1}{2} (1 \]"
    assert "CROSS_OUTPUT_MATH_CONFLICT" not in rules([a, b])
    assert "OPTION_MARKER_INSIDE_MATH" in rules([b])


def test_snapshot_result_is_json_serializable():
    json.dumps(check_records([record()]), ensure_ascii=False, allow_nan=False)


def test_repetition_is_generic_not_question_specific():
    issues = syntax_issues(r"\beta \gamma " * 15, raw_math=True)
    assert "REPETITIVE_MATH_SEQUENCE" in {r[0] for r in issues}
    assert "REPETITIVE_MATH_SEQUENCE" not in {r[0] for r in syntax_issues(r"\beta+\gamma")}


def test_unmapped_ocr_is_not_claimed_missing_source_pixels():
    r = record()
    r["mapping_unresolved"] = True
    assert "UNMAPPED_CONTENT" in rules([r])


def test_json_escape_corruption_is_flagged_without_repair_or_symbol_guessing():
    value = json.loads(r'"\frac{4\rho}{3}+\root{3}"')
    r = record()
    r["fields"][1]["text"] = value
    assert "CONTROL_CHARACTER_TEXT" in rules([r])
    assert r["fields"][1]["text"] == value
    peer = record("b")
    peer["fields"][1]["text"] = r"\(\frac{4\pi}{3}+\sqrt{3}\)"
    assert "CROSS_OUTPUT_MATH_CONFLICT" not in rules([r, peer])


def test_normal_line_endings_are_not_escape_corruption():
    assert syntax_issues("First line\r\nSecond line\n") == []


def test_equivalent_fraction_representations_can_still_trigger_review():
    a, b = record("a"), record("b")
    a["fields"][1]["text"] = r"\(\frac{1}{2}+x\)"
    b["fields"][1]["text"] = r"\(\frac{2}{4}+x\)"
    assert "CROSS_OUTPUT_MATH_CONFLICT" in rules([a, b])


def test_table_cell_notation_has_a_precise_field_pointer():
    r = record()
    r["tables"] = [{"path": "/tables/0", "rows": [[r"\notARealCommand{x}"]]}]
    result = check_records([r])
    warning = next(w for w in result["warnings"] if w["rule"] == "COMMAND_OUTSIDE_PROFILE")
    assert warning["field"] == "/tables/0/rows/0/0"
