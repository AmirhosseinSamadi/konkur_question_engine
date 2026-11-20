"""Independent synthetic layouts; no manually transcribed real exam is an input."""

import json
from pathlib import Path

import pymupdf
import pytest

from konkur.segmentation.__main__ import main
from konkur.segmentation.engine import segment
from konkur.segmentation.evaluation import coverage, evaluate, span_iou
from konkur.segmentation.evidence import retain_evidence
from konkur.segmentation.regions import digest, load_regions, normalize_region


def document(tmp_path, pages=1):
    pdf = tmp_path / "source.pdf"
    with pymupdf.open() as doc:
        for _ in range(pages):
            doc.new_page(width=600, height=800)
        doc.save(pdf)
    return {
        "schema_version": "segmentation-regions/1",
        "source": {"pdf": str(pdf), "sha256": digest(pdf)},
        "regions": [],
        "pages": [
            {
                "number": n + 1,
                "rect_points": [0, 0, 600, 800],
                "rotation": 0,
                "sample_image": str(pdf),
                "sample_sha256": digest(pdf),
                "ocr_status": "completed",
            }
            for n in range(pages)
        ],
        "failed_ocr_pages": [],
        "inputs": {},
    }


def add(ir, text, box, page=1, confidence=0.9):
    n = len(ir["regions"])
    raw = {
        "id": f"r{n:04d}",
        "reading_order": n,
        "text": text,
        "bbox_points": box,
        "kind": "text",
        "confidence": confidence,
    }
    r = normalize_region(raw, ir["pages"][page - 1], {"pdf_sha256": ir["source"]["sha256"]})
    ir["regions"].append(r)
    return r["id"]


def ltr_question(ir, number=17, x=40, y=100, width=510, page=1):
    add(
        ir,
        f"{number}- Describe the synthetic computer architecture?",
        [x, y, x + width, y + 16],
        page,
    )
    for pos in range(1, 5):
        add(
            ir,
            f"{pos}) Option name {pos}",
            [x + 10, y + pos * 25, x + width - 15, y + pos * 25 + 16],
            page,
        )


def test_ltr_multiline_options_and_escaping(tmp_path):
    ir = document(tmp_path)
    add(ir, "17- Choose <script>unsafe</script> in the example", [40, 100, 550, 118])
    add(ir, "1) first line", [50, 130, 550, 146])
    continuation = add(ir, "continuation in the first option", [50, 150, 550, 166])
    for pos in (2, 3, 4):
        add(ir, f"{pos}) choice text", [50, 150 + pos * 25, 550, 166 + pos * 25])
    result = segment(ir)
    (c,) = result["candidates"]
    assert c["number"] == 17 and [o["position"] for o in c["options"]] == [1, 2, 3, 4]
    assert continuation in c["options"][0]["region_ids"]
    assert "\ncontinuation" in c["options"][0]["text"]
    assert "&lt;script&gt;" in c["contract_fragment"]["text"]
    assert c["review_status"] == "unreviewed" and not c["ready_for_import"]
    assert c["confidence_signals"]["ocr"]["text_accuracy"] is None


def test_rtl_digits_suffix_labels_and_horizontal_option_order(tmp_path):
    ir = document(tmp_path)
    add(ir, "۱۲ـ کدام عبارت درباره سامانه درست است؟", [40, 100, 560, 118])
    # Native OCR order deliberately follows the left-hand option first.
    add(ir, "پاسخ دوم (۲", [70, 140, 260, 158])
    add(ir, "پاسخ نخست (۱", [330, 140, 515, 158])
    add(ir, "پاسخ چهارم (۴", [70, 170, 260, 188])
    add(ir, "پاسخ سوم (۳", [330, 170, 515, 188])
    (c,) = segment(ir)["candidates"]
    assert c["number"] == 12
    assert [o["position"] for o in c["options"]] == [1, 2, 3, 4]
    assert c["options"][0]["text"] == "پاسخ نخست"
    assert c["region_ids"][1] == ir["regions"][2]["id"]


@pytest.mark.parametrize("rtl", [False, True])
def test_two_columns_are_not_interleaved(tmp_path, rtl):
    ir = document(tmp_path)
    for col, x in enumerate([30, 330]):
        number = 22 - col if rtl else 21 + col
        ltr_question(ir, number, x=x, width=230)
        if rtl:
            # Preserve the printed question label while making prose direction RTL.
            ir["regions"][-5]["text"] = f"{number}- کدام عبارت در سامانه صحیح است؟"
            for r in ir["regions"][-4:]:
                r["text"] += " پاسخ گزینه آزمایشی"
    result = segment(ir)
    assert result["page_layouts"][0]["columns"] == 2
    assert [c["number"] for c in result["candidates"]] == [21, 22]
    assert all(len(c["options"]) == 4 for c in result["candidates"])


def test_cross_page_continuation_and_missing_page_gap(tmp_path):
    ir = document(tmp_path, pages=3)
    add(ir, "31- This question continues", [40, 680, 550, 698])
    add(ir, "more statement on next page", [40, 100, 550, 118], 2)
    for pos in range(1, 5):
        add(ir, f"{pos}) option value", [50, 120 + pos * 25, 530, 138 + pos * 25], 2)
    ltr_question(ir, 32, y=350, page=2)
    ltr_question(ir, 34, page=3)
    result = segment(ir)
    first = result["candidates"][0]
    assert first["source_pages"] == [1, 2] and len(first["options"]) == 4
    assert first["statement"].endswith("more statement on next page")
    assert "cross_page_continuation_or_missing_boundary" in first["warnings"]
    scoped = segment(ir, [1, 3])
    assert scoped["candidates"][0]["source_pages"] == [1]
    assert all(c["source_pages"] != [1, 3] for c in scoped["candidates"])


def test_math_passage_and_diagram_numbers_are_not_question_starts(tmp_path):
    ir = document(tmp_path)
    add(ir, "PASSAGE 7:", [40, 40, 200, 56])
    add(ir, "In 2025 the example uses (18) values", [40, 60, 550, 76])
    ltr_question(ir, 18)
    for i, text in enumerate(["19", "23.5 volts", "f(27)=2", "4/0", "2- x+y"]):
        add(ir, text, [80, 250 + i * 20, 180, 268 + i * 20])
    result = segment(ir)
    assert [c["number"] for c in result["candidates"]] == [18]
    assert result["shared_contexts"][0]["text"].startswith("PASSAGE 7:")


def test_missing_duplicate_options_and_numbers_not_filled(tmp_path):
    ir = document(tmp_path)
    ltr_question(ir, 41)
    ltr_question(ir, 41, y=350)
    ir["regions"] = ir["regions"][:-1]
    result = segment(ir)
    last = result["candidates"][-1]
    assert last["missing_option_positions"] == [4]
    assert last["contract_fragment"]["options"] is None
    assert all("duplicate_observed_number" in c["warnings"] for c in result["candidates"])
    stats = coverage(result, [41, 42])
    assert stats["missing_expected_numbers"] == [42]
    assert stats["duplicate_observed_numbers"] == {"41": 2}


def test_shared_context_spans_pages_and_ends_at_language_change(tmp_path):
    ir = document(tmp_path, pages=3)
    add(ir, "PASSAGE 2:", [40, 600, 200, 620])
    add(ir, "first paragraph of shared story", [40, 640, 550, 660])
    add(ir, "continued paragraph of shared story", [40, 70, 550, 90], 2)
    ltr_question(ir, 9, y=150, page=2)
    ltr_question(ir, 10, y=350, page=2)
    add(ir, "۱۱ـ کدام رابطه در سامانه صحیح می باشد؟", [40, 100, 560, 120], 3)
    result = segment(ir)
    assert result["candidates"][0]["context_id"] == result["candidates"][1]["context_id"]
    assert (
        result["candidates"][0]["contract_fragment"]["passage"]
        == result["candidates"][1]["contract_fragment"]["passage"]
    )
    assert result["candidates"][-1]["context_id"] is None
    assert "continued paragraph" in result["shared_contexts"][0]["text"]


def test_source_crop_retains_blank_visual_area_and_all_regions(tmp_path):
    ir = document(tmp_path)
    ltr_question(ir)
    # Source-only diagram below the text: no OCR boxes exist for the wire.
    pdf = Path(ir["source"]["pdf"])
    with pymupdf.open(pdf) as doc:
        doc[0].draw_line((100, 350), (450, 350), width=3)
        data = doc.tobytes()
    pdf.write_bytes(data)
    ir["source"]["sha256"] = digest(pdf)
    result = segment(ir)
    retain_evidence(result, ir, tmp_path)
    (c,) = result["candidates"]
    (e,) = c["source_evidence"]
    assert e["bbox_points"][3] > 350 and e["role"] == "source_reference_only"
    assert e["width"] <= 1200 and (tmp_path / e["path"]).is_file()
    assert set(result["region_assignments"]) == {r["id"] for r in ir["regions"]}
    assert c["contract_fragment"]["images"] == []


def test_reference_evaluation_is_scoped_and_independent(tmp_path):
    ir = document(tmp_path)
    ltr_question(ir)
    result = segment(ir)
    retain_evidence(result, ir, tmp_path, render=False)
    assert evaluate(result)["question_number_precision"] is None
    assert evaluate(result, {"verified": "false"})["status"] == "not_scored"
    reference = {
        "source_sha256": ir["source"]["sha256"],
        "verified": True,
        "independent_of_ocr": True,
        "reviewer": "synthetic fixture author",
        "verified_at": "2026-11-10T12:00:00+03:30",
        "scope": "complete_selected_pages",
        "pages": [1],
        "questions": [
            {
                "number": 17,
                "spans": [{"page": 1, "bbox_points": [0, 100, 600, 800]}],
                "options": [
                    {
                        "position": n,
                        "spans": [
                            {"page": 1, "bbox_points": [50, 100 + n * 25, 535, 116 + n * 25]}
                        ],
                    }
                    for n in range(1, 5)
                ],
                "reading_order_region_ids": [f"p0001-r{i:04d}" for i in range(5)],
            }
        ],
    }
    scored = evaluate(result, reference)
    assert scored["question_number_recall"] == scored["boundary_accuracy"] == 1
    assert scored["option_boundary_accuracy"] == 1 and scored["reading_order_errors"] == 0
    # An unnumbered proposal has made no number prediction, so is not a false numbered label.
    import copy

    extra = copy.deepcopy(result["candidates"][0])
    extra["id"] = "unknown"
    extra["number"] = None
    result["candidates"].append(extra)
    assert evaluate(result, reference)["question_number_precision"] == 1
    result["candidates"].pop()
    # Correct numeric value at the wrong source location is not a verified detection.
    saved = result["candidates"][0]["source_regions"][0]["bbox_points"]
    result["candidates"][0]["source_regions"][0]["bbox_points"] = [0, 10, 20, 20]
    assert evaluate(result, reference)["question_number_precision"] == 0
    result["candidates"][0]["source_regions"][0]["bbox_points"] = saved
    # Missing reference questions/options must lower scores, never disappear from denominators.
    reference["questions"].append(
        {
            "number": 18,
            "spans": [{"page": 1, "bbox_points": [0, 10, 600, 90]}],
            "options": [{"position": 1, "spans": [{"page": 1, "bbox_points": [20, 40, 80, 60]}]}],
        }
    )
    scored = evaluate(result, reference)
    assert scored["question_number_recall"] == scored["boundary_accuracy"] == 0.5
    assert scored["option_boundary_accuracy"] == 0.8
    reference["source_sha256"] = "0" * 64
    with pytest.raises(ValueError, match="checksum"):
        evaluate(result, reference)
    reference["source_sha256"] = ir["source"]["sha256"]
    reference["independent_of_ocr"] = False
    with pytest.raises(ValueError, match="provenance"):
        evaluate(result, reference)


@pytest.mark.parametrize("change", ["bbox", "confidence"])
def test_reject_invalid_region_geometry_or_confidence(tmp_path, change):
    ir = document(tmp_path)
    r = {
        "id": "bad",
        "text": "text",
        "reading_order": 0,
        "bbox_points": [10, 10, 0, 20] if change == "bbox" else [0, 0, 10, 10],
        "confidence": float("nan") if change == "confidence" else None,
    }
    with pytest.raises(ValueError):
        normalize_region(r, ir["pages"][0], {})


def make_ocr_files(tmp_path):
    ir = document(tmp_path)
    ltr_question(ir)
    pdf = Path(ir["source"]["pdf"])
    with pymupdf.open(pdf) as doc:
        image = tmp_path / "sample.png"
        doc[0].get_pixmap().save(image)
    sample = {
        "page_number": 1,
        "page_rect_points": [0, 0, 600, 800],
        "rotation": 0,
        "image_path": str(image),
        "image_sha256": digest(image),
    }
    native = [
        {
            "id": r["id"],
            "text": r["text"],
            "bbox_points": r["bbox_points"],
            "confidence": r["ocr_confidence"],
            "reading_order": i,
        }
        for i, r in enumerate(ir["regions"])
    ]
    result = {
        "sample": sample,
        "status": "completed",
        "regions": native,
        "output_directory": str(tmp_path),
    }
    (tmp_path / "result.json").write_text(json.dumps(result), encoding="utf-8")
    summary = {"manifest": {"source": {"sha256": digest(pdf)}}, "results": [result]}
    path = tmp_path / "summary.json"
    path.write_text(json.dumps(summary), encoding="utf-8")
    return path, pdf


def test_cli_real_interfaces_and_no_overwrite(tmp_path, capsys):
    summary, pdf = make_ocr_files(tmp_path)
    before = {p: digest(p) for p in tmp_path.iterdir() if p.is_file()}
    args = ["--summary", str(summary), "--pdf", str(pdf), "--output", str(tmp_path / "output")]
    assert main(args) == 0
    assert json.loads(capsys.readouterr().out)["coverage"]["four_option_candidates"] == 1
    assert all(digest(p) == v for p, v in before.items())
    with pytest.raises(SystemExit):
        main(args)
    assert not list((tmp_path / "output").glob("*.zip"))


def test_input_tampering(tmp_path):
    summary, pdf = make_ocr_files(tmp_path)
    result = json.loads((tmp_path / "result.json").read_text())
    result["regions"][0]["text"] = "tampered"
    (tmp_path / "result.json").write_text(json.dumps(result))
    with pytest.raises(ValueError, match="differs"):
        load_regions(summary, pdf)


def test_reference_boundary_scores_do_not_hide_extra_pages():
    assert (
        span_iou(
            [
                {"page": 1, "bbox_points": [0, 0, 100, 100]},
                {"page": 2, "bbox_points": [0, 0, 100, 100]},
            ],
            [{"page": 1, "bbox_points": [0, 0, 100, 100]}],
        )
        == 0
    )


def test_extra_disjoint_band_reduces_boundary_iou():
    assert (
        span_iou(
            [
                {"page": 1, "bbox_points": [0, 0, 10, 10]},
                {"page": 1, "bbox_points": [20, 0, 30, 10]},
            ],
            [{"page": 1, "bbox_points": [0, 0, 10, 10]}],
        )
        == 0.5
    )


def test_failed_page_breaks_continuation(tmp_path):
    summary, pdf = make_ocr_files(tmp_path)
    raw = json.loads(summary.read_text())
    raw["results"][0].update(status="failed", regions=[], error={"message": "native crash"})
    (tmp_path / "result.json").write_text(json.dumps(raw["results"][0]))
    summary.write_text(json.dumps(raw))
    ir = load_regions(summary, pdf)
    assert ir["failed_ocr_pages"] == [{"page": 1, "error": {"message": "native crash"}}]
    assert segment(ir)["candidates"] == []


def test_unknown_boundary_does_not_invent_question_number(tmp_path):
    ir = document(tmp_path)
    add(ir, "متن پرسش دارای شماره ناخوانا در این سامانه", [40, 80, 560, 100])
    for n in [1, 2]:
        add(ir, f"{n}) عبارت پاسخ نمونه", [100, 110 + n * 25, 510, 128 + n * 25])
    add(ir, "متن پرسش تازه در یک سامانه متفاوت است", [40, 230, 560, 250])
    result = segment(ir)
    assert [c["number"] for c in result["candidates"]] == [None, None]
    assert all("question_number_unreadable" in c["warnings"] for c in result["candidates"])


def test_expected_inventory_never_changes_segmentation(tmp_path):
    ir = document(tmp_path)
    ltr_question(ir, number=78)
    result = segment(ir)
    a = coverage(result, [1, 2, 3])
    b = coverage(result, [78, 79])
    assert result["candidates"][0]["number"] == 78
    assert a["missing_expected_numbers"] == [1, 2, 3] and b["missing_expected_numbers"] == [79]


def test_rotated_source_coordinate_roundtrip(tmp_path):
    summary, pdf = make_ocr_files(tmp_path)
    with pymupdf.open(pdf) as doc:
        doc[0].set_rotation(90)
        data = doc.tobytes()
    pdf.write_bytes(data)
    raw = json.loads(summary.read_text())
    raw["manifest"]["source"]["sha256"] = digest(pdf)
    sample = raw["results"][0]["sample"]
    sample.update(rotation=90, page_rect_points=[0, 0, 800, 600])
    with pymupdf.open(pdf) as doc:
        doc[0].get_pixmap().save(sample["image_path"])
    sample["image_sha256"] = digest(sample["image_path"])
    (tmp_path / "result.json").write_text(json.dumps(raw["results"][0]))
    summary.write_text(json.dumps(raw))
    ir = load_regions(summary, pdf)
    assert ir["pages"][0]["rect_points"] == [0, 0, 600, 800]
    result = segment(ir)
    retain_evidence(result, ir, tmp_path)
    assert result["candidates"][0]["source_evidence"][0]["width"] <= 1200


def test_bidi_controls_and_absent_ocr_confidence_preserved(tmp_path):
    ir = document(tmp_path)
    original = "\u200f۲۳ـ عبارت پرسش در مورد سامانه چیست؟"
    rid = add(ir, original, [40, 100, 560, 120], confidence=None)
    for n in [1, 2, 3, 4]:
        add(ir, f"\u200f{n}) گزینه نمونه", [70, 130 + n * 25, 510, 148 + n * 25])
    (c,) = segment(ir)["candidates"]
    assert c["number"] == 23 and len(c["options"]) == 4
    assert ir["regions"][0]["text"] == original
    assert c["number_evidence"]["region_id"] == rid
    assert "ocr_confidence_unavailable" in ir["regions"][0]["uncertainty"]
