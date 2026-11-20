"""Independent synthetic visual/OCR layouts, never real development annotations."""

import copy
from pathlib import Path

import pymupdf
import pytest

from konkur.segmentation.engine import segment
from konkur.segmentation.evidence import retain_evidence
from konkur.segmentation.options import connected_ink, marker_grids, visual_markers
from konkur.segmentation.regions import digest
from tests.test_segmentation import add, document


def visual_fixture(
    tmp_path, rtl=True, columns=1, absent_marker=None, absent_payload=None, rotation=0
):
    ir = document(tmp_path)
    add(
        ir,
        "91- کدام عبارت در این ساختار صحیح می باشد؟"
        if rtl
        else "91- Which choice describes the example?",
        [30, 50, 560, 70],
    )
    with pymupdf.open(ir["source"]["pdf"]) as pdf:
        pdf[0].insert_text((35, 65), "Source question", fontsize=14, fontname="tiro")
        for slot in range(1, 5):
            row, col = (slot - 1) // columns, (slot - 1) % columns
            x = (500 - col * 230) if rtl else (50 + col * 130)
            y = 145 + row * 48
            text = "متن گزینه نمونه فارسی" if rtl else "payload"
            box = [x - 180, y - 14, x + 13, y + 3] if rtl else [x, y - 14, x + 100, y + 3]
            if slot != absent_payload:
                add(ir, text, box)
            if slot != absent_marker:
                pdf[0].insert_text(
                    (x, y), f"({slot}" if rtl else f"{slot})", fontsize=14, fontname="tiro"
                )
            pdf[0].insert_text(
                (x - 180 if rtl else x + 17, y), "payload", fontsize=14, fontname="tiro"
            )
        pdf[0].set_rotation(rotation)
        data = pdf.tobytes()
    Path(ir["source"]["pdf"]).write_bytes(data)
    ir["source"]["sha256"] = digest(ir["source"]["pdf"])
    ir["pages"][0]["rotation"] = rotation
    return ir


@pytest.mark.parametrize("rtl,columns", [(True, 1), (False, 1), (True, 2), (False, 4)])
def test_visible_markers_recover_erased_ocr_slots(tmp_path, rtl, columns):
    ir = visual_fixture(tmp_path, rtl, columns)
    original = copy.deepcopy(ir)
    result = segment(ir)
    before = copy.deepcopy(result["candidates"][0]["region_ids"])
    retain_evidence(result, ir, tmp_path)
    (c,) = result["candidates"]
    assert [o["position"] for o in c["options"]] == [1, 2, 3, 4]
    assert all(o["strength"] == "visual_marker_grid_inference" for o in c["options"])
    assert all(o["marker_evidence"]["slot_inferred"] and not o["verified"] for o in c["options"])
    assert all(
        o["region_ids"] and o["source_spans"] and o["ocr_source_spans"] for o in c["options"]
    )
    assert ir == original and c["region_ids"] == before
    assert all(o["source_fragments"] for o in c["options"])
    assert c["review_status"] == "unreviewed" and not c["ready_for_import"]


def test_three_visible_markers_do_not_force_four_slots(tmp_path):
    ir = visual_fixture(tmp_path, absent_marker=2)
    result = segment(ir)
    retain_evidence(result, ir, tmp_path)
    (c,) = result["candidates"]
    assert len(c["options"]) != 4
    assert c["contract_fragment"]["options"] is None


def test_source_only_payload_stays_unreadable_and_traced(tmp_path):
    ir = visual_fixture(tmp_path, rtl=False, columns=4, absent_payload=4)
    result = segment(ir)
    retain_evidence(result, ir, tmp_path)
    (c,) = result["candidates"]
    assert len(c["options"]) == 4
    assert c["options"][3]["text"] == ""
    assert c["option_slots"][3]["status"] == "image_only"
    assert c["options"][3]["source_reference"]
    assert c["completeness_status"] == "content-incomplete"
    assert c["contract_fragment"]["options"] is None


def test_conflicting_ocr_marker_keeps_raw_evidence_and_uncertainty(tmp_path):
    ir = visual_fixture(tmp_path)
    ir["regions"][2]["text"] = "1("
    ir["regions"][3]["text"] = "۳ متن گزینه نمونه فارسی"
    ir["regions"][4]["text"] = "۴ متن گزینه نمونه فارسی"
    result = segment(ir)
    retain_evidence(result, ir, tmp_path)
    (c,) = result["candidates"]
    option = c["options"][1]
    assert option["position"] == 2
    assert "observed_marker_conflicts_with_spatial_slot" in option["warnings"]
    assert "1(" in option["text"]
    assert any(
        e["observed_label"]["position"] == 1
        for e in option["marker_evidence"]["ocr_evidence"]
        if e["observed_label"]
    )


def test_multiline_and_math_fragments_are_not_rewritten(tmp_path):
    ir = visual_fixture(tmp_path)
    a = add(ir, "x^2", [380, 147, 415, 157])
    b = add(ir, "y_3", [420, 148, 445, 158])
    result = segment(ir)
    retain_evidence(result, ir, tmp_path)
    (c,) = result["candidates"]
    assert {a, b} <= set(c["options"][0]["region_ids"])
    assert "x^2" in c["options"][0]["text"] and "y_3" in c["options"][0]["text"]
    assert c["options"][0]["ocr_source_spans"]


@pytest.mark.parametrize("rotation", [0, 90, 180, 270])
def test_visual_component_coordinates_are_rotation_safe(tmp_path, rotation):
    ir = visual_fixture(tmp_path, rotation=rotation)
    with pymupdf.open(ir["source"]["pdf"]) as pdf:
        markers = visual_markers(connected_ink(pdf[0], [0, 80, 600, 380]))
        grids = marker_grids(markers, "rtl")
        assert grids
        assert pdf[0].rotation == rotation
        assert all(490 < m["bbox_points"][0] < 525 for m in grids[0]["markers"])
    assert digest(ir["source"]["pdf"]) == ir["source"]["sha256"]


def test_one_ocr_line_spanning_option_columns_is_not_split_into_guessed_text(tmp_path):
    ir = visual_fixture(tmp_path, rtl=False, columns=4)
    ir["regions"] = ir["regions"][:1]
    add(ir, "f(1), f(2), f(3), f(4)", [45, 130, 550, 150])
    result = segment(ir)
    retain_evidence(result, ir, tmp_path)
    (c,) = result["candidates"]
    assert len(c["options"]) != 4
    assert c["contract_fragment"]["options"] is None


def test_question_partitions_and_source_regions_stay_unchanged(tmp_path):
    ir = visual_fixture(tmp_path)
    add(ir, "92- کدام عبارت بعدی درست است؟", [30, 370, 560, 390])
    result = segment(ir)
    identities = [
        (c["id"], list(c["region_ids"]), copy.deepcopy(c["source_regions"]))
        for c in result["candidates"]
    ]
    retain_evidence(result, ir, tmp_path)
    assert [
        (c["id"], c["region_ids"], c["source_regions"]) for c in result["candidates"]
    ] == identities
    for c in result["candidates"]:
        assert all(set(o["region_ids"]) <= set(c["region_ids"]) for o in c["options"])


def test_prose_recovery_does_not_grow_into_nearby_stem_ink(tmp_path):
    ir = visual_fixture(tmp_path, rtl=False, columns=4)
    with pymupdf.open(ir["source"]["pdf"]) as pdf:
        pdf[0].insert_text((185, 130), "nearby preceding stem", fontsize=14, fontname="tiro")
        data = pdf.tobytes()
    Path(ir["source"]["pdf"]).write_bytes(data)
    ir["source"]["sha256"] = digest(ir["source"]["pdf"])
    result = segment(ir)
    retain_evidence(result, ir, tmp_path)
    (c,) = result["candidates"]
    assert len(c["options"]) == 4
    assert all(o["source_spans"][0]["bbox_points"][1] >= 129 for o in c["options"])


def test_complete_prose_with_a_weak_marker_retains_its_existing_associations(tmp_path):
    ir = visual_fixture(tmp_path, rtl=False, columns=4)
    for pos, r in enumerate(ir["regions"][1:], 1):
        r["text"] = f"{pos} payload" if pos == 3 else f"{pos}) payload"
    result = segment(ir)
    before = [
        (o["position"], o["text"], list(o["region_ids"]))
        for o in result["candidates"][0]["options"]
    ]
    retain_evidence(result, ir, tmp_path)
    after = [
        (o["position"], o["text"], o["region_ids"]) for o in result["candidates"][0]["options"]
    ]
    assert len(before) == 4 and after == before
