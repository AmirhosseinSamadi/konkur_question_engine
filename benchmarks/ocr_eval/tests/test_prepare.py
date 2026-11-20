import pymupdf
import pytest
from ocr_eval.common import digest, polygon_to_points, read_json
from ocr_eval.prepare import prepare
from PIL import Image


def test_prepare_preserves_source_and_scales_coordinates(tmp_path):
    source = tmp_path / "fixture.pdf"
    with pymupdf.open() as document:
        page = document.new_page(width=144, height=216)
        page.insert_text((20, 40), "Synthetic rendering fixture")
        document.save(source)
    checksum = digest(source)
    manifest_path = prepare(source, tmp_path / "samples", [1], [150, 300])
    manifest = read_json(manifest_path)
    assert digest(source) == checksum == manifest["source"]["sha256"]
    low, high = manifest["samples"]
    assert Image.open(high["image_path"]).size == (600, 900)
    assert Image.open(low["image_path"]).size == (300, 450)
    points = polygon_to_points([[0, 0], [300, 300]], high)
    assert points[1] == pytest.approx([72, 72])
    truth = read_json(tmp_path / "samples/ground-truth.template.json")
    assert truth["pages"][0]["regions"][0]["reference_text"] is None
    assert truth["pages"][0]["regions"][0]["verified"] is False
    with pytest.raises(FileExistsError):
        prepare(source, tmp_path / "samples", [1], [300])
