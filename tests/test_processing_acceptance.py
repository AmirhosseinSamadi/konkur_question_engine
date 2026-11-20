"""Regressions for printed-number coverage, key provenance and the live wire schema."""

import json
from pathlib import Path

import pymupdf
import pytest

from konkur.processing.coverage import add_coverage, source_inventory
from konkur.processing.providers import generation_schema
from konkur.processing.review import KeyConfirmation
from konkur.review.source import digest


def test_spatial_coverage_keeps_ocr_separate_and_recovers_missing_and_merges(tmp_path):
    pdf = tmp_path / "booklet.pdf"
    with pymupdf.open() as doc:
        doc.new_page(width=400, height=600)
        doc.save(pdf)
    markers = [{"number": i, "page": 1, "point": [350, 100 * i]} for i in range(1, 5)]
    source = {
        "markers": markers,
        "pdf_sha256": digest(pdf),
        "expected_count": 4,
        "basis": "fixture",
    }

    def candidate(label, number, top, bottom):
        return {
            "id": label,
            "number": number,
            "source_evidence": [
                {"page": 1, "bbox_points": [0, top, 400, bottom], "sha256": "a" * 64, "lane": 0}
            ],
        }

    data = {
        "selected_pages": [1],
        "candidates": [candidate("arbitrary-A", 9, 90, 202), candidate("arbitrary-B", 9, 190, 350)],
    }
    report = add_coverage(data, pdf, tmp_path, source)
    assert report["question_counts"] == {"wrong_number": 1, "merged": 2, "missing": 1}
    assert report["duplicate_ocr_labels"] == {"9": 2}
    assert report["questions"][1]["overlapping_reference_edges"] == ["arbitrary-A", "arbitrary-B"]
    assert len(data["candidates"]) == 5
    for q in data["candidates"][2:]:
        assert q["statement"] == "" and q["options"] == [] and q["coverage"]["role"] == "intake"
        crop = q["source_evidence"][0]
        assert digest(tmp_path / crop["path"]) == crop["sha256"]
    assert data["candidates"][0]["number"] == 9


def test_real_inventory_matches_pdf_and_cover():
    pdf = Path("data/raw/1405/exam.pdf")
    if not pdf.is_file():
        pytest.skip("Local real PDF unavailable")
    inv = source_inventory(digest(pdf))
    assert [m["number"] for m in inv["markers"]] == list(range(1, 116))
    assert {m["page"] for m in inv["markers"]} == set(range(2, 27))
    assert source_inventory("0" * 64) is None


def test_blank_key_requires_explicit_withdrawal():
    params = dict(
        revision=0,
        question_revision=0,
        number=17,
        answer=[],
        reviewer="QA",
        notes="read source",
        confirmed=True,
    )
    with pytest.raises(ValueError):
        KeyConfirmation(**params)
    assert KeyConfirmation(**params, disposition="withdrawn").answer == []


def test_wire_schema_has_no_refs_and_preserves_nullable_tables():
    wire = generation_schema()
    assert "$ref" not in json.dumps(wire)
    assert wire["properties"]["statement"]["type"] == ["string", "null"]
    region = wire["properties"]["regions"]["items"]["properties"]
    assert region["rows"]["items"]["items"]["type"] == ["string", "null"]
