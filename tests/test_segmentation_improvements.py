"""Source-inspired regressions with known synthetic expectations, not real-exam truth."""

import json

import pytest

from konkur.segmentation.annotate import prepare
from konkur.segmentation.engine import line_order, segment
from konkur.segmentation.evidence import retain_evidence
from konkur.segmentation.regions import digest
from tests.test_segmentation import add, document, ltr_question


def separated_labels(ir, rtl=False):
    add(
        ir,
        "18- کدام عبارت در این سامانه درست است؟" if rtl else "18- Choose the best example?",
        [40, 80, 560, 100],
    )
    for n in range(1, 5):
        y = 110 + n * 45
        add(ir, f"{n})", [510, y, 525, y + 16] if rtl else [70, y, 85, y + 16])
        add(
            ir,
            "متن گزینه آزمایشی" if rtl else "option example text",
            [300, y, 495, y + 16] if rtl else [100, y, 300, y + 16],
        )
        add(
            ir,
            "ادامه متن گزینه" if rtl else "continued option line",
            [320, y + 19, 495, y + 35] if rtl else [100, y + 19, 280, y + 35],
        )


@pytest.mark.parametrize("rtl", [False, True])
def test_separate_label_text_and_multiline_attachment(tmp_path, rtl):
    ir = document(tmp_path)
    separated_labels(ir, rtl)
    (c,) = segment(ir)["candidates"]
    assert len(c["options"]) == 4
    assert all("\n" in o["text"] and len(o["region_ids"]) == 3 for o in c["options"])
    assert c["unassigned_content_region_ids"] == []


def test_compact_persian_options_need_geometric_corroboration(tmp_path):
    ir = document(tmp_path)
    add(ir, "۹ـ کدام عبارت در مورد سامانه درست است؟", [40, 80, 560, 100])
    for n in range(1, 5):
        add(ir, f"{n}متن گزینه فارسی", [180, 120 + n * 25, 510, 138 + n * 25])
    (c,) = segment(ir)["candidates"]
    assert [o["position"] for o in c["options"]] == [1, 2, 3, 4]
    assert all(o["strength"] == "compact_arabic_prefix" for o in c["options"])
    assert c["review_status"] == "unreviewed"
    ir["regions"] = ir["regions"][:2]
    assert segment(ir)["candidates"][0]["options"] == []


def test_latin_variable_coefficient_not_compact_option(tmp_path):
    ir = document(tmp_path)
    ltr_question(ir)
    add(ir, "3xyz+4", [60, 300, 140, 318])
    assert len(segment(ir)["candidates"][0]["options"]) == 4


def test_explicit_math_labels_establish_rtl_order(tmp_path):
    ir = document(tmp_path)
    left = add(ir, "O(nk) ۴", [50, 120, 180, 140])
    right = add(ir, "O(nlogk) (۳", [330, 120, 510, 140])
    assert [r["id"] for r in line_order(ir["regions"])] == [right, left]


def test_suffix_option_needs_same_row_corroboration(tmp_path):
    ir = document(tmp_path)
    ltr_question(ir)
    add(ir, "f(x) 3", [40, 300, 150, 318])
    (c,) = segment(ir)["candidates"]
    assert len(c["options"]) == 4


def test_observed_suffix_kept_as_unverified_option_with_peer(tmp_path):
    ir = document(tmp_path)
    add(ir, "57- کدام مورد در این سامانه صحیح است؟", [40, 90, 560, 110])
    add(ir, "O(nk) ۴", [40, 130, 200, 150])
    add(ir, "O(nlogk) (۳", [330, 130, 510, 150])
    (c,) = segment(ir)["candidates"]
    assert [o["position"] for o in c["options"]] == [3, 4]
    assert c["options"][1]["strength"] == "missing_punctuation_suffix"
    assert c["contract_fragment"]["options"] is None


@pytest.mark.parametrize("rtl", [False, True])
def test_spanning_heading_does_not_erase_two_columns(tmp_path, rtl):
    ir = document(tmp_path)
    add(ir, "PART A: Example section", [20, 20, 580, 40])
    for x, n in [(30, 22 if rtl else 21), (330, 21 if rtl else 22)]:
        ltr_question(ir, n, x=x, width=230)
        if rtl:
            ir["regions"][-5]["text"] = f"{n}- کدام عبارت در مورد سامانه صحیح است؟"
            for r in ir["regions"][-4:]:
                r["text"] += " گزینه پاسخ فارسی"
    result = segment(ir)
    assert result["page_layouts"][0]["columns"] == 2
    assert [c["number"] for c in result["candidates"]] == [21, 22]
    assert all(len(c["options"]) == 4 for c in result["candidates"])
    assert result["region_assignments"][ir["regions"][0]["id"]]["role"] == "section_heading"


def test_heading_bands_limit_reference_crop_and_preserve_pixels(tmp_path):
    ir = document(tmp_path)
    ltr_question(ir, 5)
    add(ir, "PART B: New section", [20, 330, 580, 350])
    ltr_question(ir, 6, y=400)
    result = segment(ir)
    retain_evidence(result, ir, tmp_path)
    first = result["candidates"][0]
    assert first["source_spans"][0]["bbox_points"][3] <= 330
    assert set(result["region_assignments"]) == {r["id"] for r in ir["regions"]}


def test_zero_is_not_a_question_number(tmp_path):
    ir = document(tmp_path)
    add(ir, "0- This is not a positive question label", [20, 100, 550, 120])
    assert segment(ir)["candidates"] == []


def test_label_never_attaches_to_an_option_in_cloze_row(tmp_path):
    ir = document(tmp_path)
    marker = add(ir, "7-", [30, 100, 45, 120])
    for n, x in enumerate([70, 190, 310, 430], start=1):
        add(ir, f"{n}) word", [x, 100, x + 90, 120])
    (c,) = segment(ir)["candidates"]
    assert marker not in c["unassigned_content_region_ids"]
    assert all(marker not in o["region_ids"] for o in c["options"])


def test_variable_footer_fragments_are_retained_as_margin_evidence(tmp_path):
    ir = document(tmp_path, pages=3)
    for p in [1, 2, 3]:
        ltr_question(ir, 10 + p, page=p)
        add(ir, "Repeated source footer", [20, 750, 180, 770], p)
        logo = add(ir, ["نشان الف", "نشان متفاوت", "نشان چاپ سوم"][p - 1], [350, 750, 540, 770], p)
    result = segment(ir)
    assert result["region_assignments"][logo]["role"] == "repeated_margin"
    assert len(result["candidates"]) == 3


def test_annotation_workspace_is_blind_unverified_and_exclusive(tmp_path):
    ir = document(tmp_path)
    ltr_question(ir)
    # A source PNG is prepared from the synthetic PDF; never from prediction text.
    import pymupdf

    with pymupdf.open(ir["source"]["pdf"]) as pdf:
        pdf[0].get_pixmap().save(tmp_path / "page.png")
    ir["pages"][0].update(
        sample_image=str(tmp_path / "page.png"), sample_sha256=digest(tmp_path / "page.png")
    )
    path = tmp_path / "regions.json"
    path.write_text(json.dumps(ir), encoding="utf8")
    html = prepare(path, tmp_path / "annotation", [1])
    draft = json.loads((html.parent / "reference.draft.json").read_text())
    assert draft["verified"] is False and draft["questions"] == []
    assert "Describe the synthetic computer architecture" not in html.read_text()
    assert "__SOURCE_DATA__" not in html.read_text()
    with pytest.raises(FileExistsError):
        prepare(path, html.parent, [1])
