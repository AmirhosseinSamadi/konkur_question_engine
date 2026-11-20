"""Source-inspired synthetic tests; no annotation coordinates or exam text in extraction."""

import copy

import pymupdf
import pytest

from konkur.segmentation.engine import segment
from konkur.segmentation.evidence import retain_evidence
from konkur.segmentation.regions import digest
from tests.test_segmentation import add, document, ltr_question


def test_reversed_label_at_outer_edge_is_boundary_without_number_guess(tmp_path):
    ir = document(tmp_path)
    ltr_question(ir)
    add(ir, "-۸", [530, 300, 560, 320])
    add(ir, "کدام عبارت در این سامانه صحیح می باشد؟", [120, 300, 510, 320])
    (first, second) = segment(ir)["candidates"]
    assert first["number"] == 17
    assert second["number"] is None
    assert second["number_evidence"]["raw_label"] == "-۸"
    assert second["boundary_method"] == "reversed_label_boundary_only"
    assert not second["ready_for_import"]


def test_inner_reversed_math_number_is_not_boundary(tmp_path):
    ir = document(tmp_path)
    add(ir, "۹- کدام رابطه در این سامانه برقرار است؟", [60, 80, 560, 100])
    add(ir, "-۳", [160, 120, 180, 140])
    add(ir, "ادامه عبارت ریاضی در متن اصلی", [200, 120, 500, 140])
    assert len(segment(ir)["candidates"]) == 1


def test_one_readable_slot_and_aligned_prose_support_next_boundary(tmp_path):
    ir = document(tmp_path)
    add(ir, "۷- کدام مورد صحیح است؟", [80, 80, 560, 100])
    for n, text in enumerate(["متن گزینه نخست", "متن گزینه دیگر", "۳ متن گزینه پایانی"]):
        add(ir, text, [260, 120 + n * 25, 510, 138 + n * 25])
    add(ir, "کدام عبارت جدید در مورد ساختار برقرار است؟", [100, 210, 560, 230])
    a, b = segment(ir)["candidates"]
    assert b["number"] is None and b["boundary_method"] == "outer_indent_after_options"
    assert len(a["options"]) == 1  # No invented option numbers for the unmarked rows.


def test_closed_choices_do_not_absorb_next_page_without_number(tmp_path):
    ir = document(tmp_path, pages=2)
    ltr_question(ir)
    add(ir, "این عبارت تازه در ابتدای صفحه بعد قرار دارد؟", [80, 90, 550, 110], 2)
    result = segment(ir)
    assert result["candidates"][0]["source_pages"] == [1]
    assert result["candidates"][1]["source_pages"] == [2]
    assert "continuation_stopped_after_choice_block" in result["candidates"][0]["warnings"]


def test_partial_choices_continue_across_page_and_keep_trace(tmp_path):
    ir = document(tmp_path, pages=2)
    add(ir, "8- An actual cross-page question", [50, 650, 550, 670])
    for pos, y in [(1, 690), (2, 720)]:
        add(ir, f"{pos}) option text", [60, y, 500, y + 18])
    for pos, y in [(3, 100), (4, 130)]:
        add(ir, f"{pos}) option text", [60, y, 500, y + 18], 2)
    (c,) = segment(ir)["candidates"]
    assert c["source_pages"] == [1, 2]
    assert [o["position"] for o in c["options"]] == [1, 2, 3, 4]


def test_formula_after_terminal_choices_starts_unreadable_number_candidate(tmp_path):
    ir = document(tmp_path)
    add(ir, "۴۰- ناحیه این رابطه کدام است؟", [200, 80, 560, 100])
    add(ir, "Re(s) (۳", [400, 130, 515, 148])
    add(ir, "Re(s) (۴", [400, 155, 515, 173])
    add(ir, "H(z) = a/z", [55, 185, 180, 205])
    add(ir, "این رابطه برای سیستم داده شده برقرار باشد؟", [200, 220, 510, 238])
    result = segment(ir)
    assert len(result["candidates"]) == 2
    assert result["candidates"][1]["number"] is None
    assert "H(z)" in result["candidates"][1]["statement"]


def test_conjoined_numeric_slots_need_ordered_corroborating_markers(tmp_path):
    ir = document(tmp_path)
    add(ir, "۷- مقدار این رابطه کدام است؟", [100, 80, 560, 100])
    for text, y in [("۲۱", 130), ("۳۲", 155), ("۴۳", 180), ("۵(۴", 205)]:
        add(ir, text, [480, y, 515, y + 18])
    original = copy.deepcopy(ir)
    (c,) = segment(ir)["candidates"]
    assert [o["position"] for o in c["options"]] == [1, 2, 3, 4]
    assert [o["text"] for o in c["options"]] == ["۲", "۳", "۴", "۵"]
    assert ir == original
    ir["regions"] = ir["regions"][:2]
    assert segment(ir)["candidates"][0]["options"] == []


def test_numeric_figure_cells_without_explicit_marker_do_not_create_options(tmp_path):
    ir = document(tmp_path)
    add(ir, "۶۰- کدام شکل صحیح است؟", [60, 80, 560, 100])
    for text, y in [("۲۱", 130), ("۳۲", 155), ("۴۳", 180), ("۵۴", 205)]:
        add(ir, text, [200, y, 235, y + 18])
    (c,) = segment(ir)["candidates"]
    assert c["options"] == []
    assert all(s["status"] == "missing" for s in c["option_slots"])
    assert c["contract_fragment"]["options"] is None


def test_missing_slots_remain_empty_and_multiline_math_keeps_regions(tmp_path):
    ir = document(tmp_path)
    add(ir, "۱۲- مقدار رابطه کدام است؟", [80, 80, 560, 100])
    marker = add(ir, "(۳", [500, 150, 515, 168])
    body = add(ir, "π", [430, 150, 445, 168])
    add(ir, "g(x) (۴", [400, 195, 515, 213])
    (c,) = segment(ir)["candidates"]
    assert c["missing_option_positions"] == [1, 2]
    assert {marker, body} <= set(c["options"][0]["region_ids"])
    assert c["contract_fragment"]["options"] is None
    assert all(s["verified"] is False for s in c["option_slots"])


def test_prose_options_keep_ocr_extents_with_nearby_source_ink(tmp_path):
    ir = document(tmp_path)
    ltr_question(ir)
    with pymupdf.open(ir["source"]["pdf"]) as pdf:
        pdf[0].draw_line((40, 130), (560, 130), width=2)
        data = pdf.tobytes()
    from pathlib import Path

    Path(ir["source"]["pdf"]).write_bytes(data)
    ir["source"]["sha256"] = digest(ir["source"]["pdf"])
    result = segment(ir)
    retain_evidence(result, ir, tmp_path)
    for o in result["candidates"][0]["options"]:
        assert [s["bbox_points"] for s in o["source_spans"]] == [
            s["bbox_points"] for s in o["ocr_source_spans"]
        ]


def test_marker_only_is_incomplete_and_never_a_fabricated_payload(tmp_path):
    ir = document(tmp_path)
    ltr_question(ir)
    ir["regions"][1]["text"] = "1)"
    (c,) = segment(ir)["candidates"]
    assert c["option_slots"][0]["status"] == "marker_only"
    assert c["options"][0]["text"] == ""
    assert "option_payload_unreadable" in c["warnings"]
    assert c["completeness_status"] == "content-incomplete"
    assert c["contract_fragment"]["options"] is None


@pytest.mark.parametrize("rotation", [0, 90])
def test_source_ink_proposal_preserves_broad_reference_and_original_ocr(tmp_path, rotation):
    ir = document(tmp_path)
    ltr_question(ir)
    with pymupdf.open(ir["source"]["pdf"]) as pdf:
        # A source-only diagram is absent from every OCR region.
        pdf[0].draw_rect(pymupdf.Rect(100, 300, 450, 350), width=2)
        pdf[0].set_rotation(rotation)
        data = pdf.tobytes()
    from pathlib import Path

    Path(ir["source"]["pdf"]).write_bytes(data)
    ir["source"]["sha256"] = digest(ir["source"]["pdf"])
    ir["pages"][0]["rotation"] = rotation
    result = segment(ir)
    retain_evidence(result, ir, tmp_path)
    (c,) = result["candidates"]
    proposal = c["source_spans"][0]
    evidence = c["source_evidence"][0]
    assert 350 <= proposal["bbox_points"][3] < evidence["bbox_points"][3]
    assert proposal["boundary_verified"] is False
    assert evidence["bbox_points"][3] == 800
    assert all(o["ocr_source_spans"] for o in c["options"])
    assert all(s["boundary_verified"] is False for o in c["options"] for s in o["source_spans"])
    assert all(s["source_spans"] for s in c["option_slots"])
