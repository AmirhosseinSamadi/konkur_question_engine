import copy
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from konkur.review.app import create_app
from konkur.review.schemas import SaveReview
from konkur.review.source import Handoff
from konkur.review.store import ReviewStore

ROOT = Path(__file__).resolve().parents[1]
HANDOFF = ROOT / "data/handoff/1404/Konkur1404_Phase1"


@pytest.fixture(scope="module")
def source():
    return Handoff(HANDOFF)


def test_reference_roles_come_from_asset_provenance_not_question_number(source):
    for number in (33, 43, 69, 112):
        record = source.records[f"ce-msc-1404-{number}"]
        metadata = source.presentation(record)
        assert metadata["images"]
        assert all(image["role"] == "source_reference" for image in metadata["images"].values())
        assert all(
            image["source"].startswith("questions/") for image in metadata["images"].values()
        )


def test_shared_passages_are_not_hidden_as_full_page_reference_images(source):
    record = source.records["ce-msc-1404-11"]
    images = source.presentation(record)["images"]
    assert len(images) == 2
    assert all(image["role"] == "shared_passage" for image in images.values())
    without_context = copy.deepcopy(record)
    without_context["ctx"] = None
    assert all(
        image["role"] == "source_reference"
        for image in source.presentation(without_context)["images"].values()
    )


def test_unclassified_genuine_figure_is_kept_even_with_source_like_filename(source):
    record = copy.deepcopy(source.records["ce-msc-1404-112"])
    record["images"] = ["books/1404/figures/q112-source.png"]
    assert source.presentation(record)["images"][record["images"][0]]["role"] == "content"


def test_derived_metadata_never_rewrites_records_history_or_exchange(source, tmp_path):
    original = copy.deepcopy(source.records["ce-msc-1404-112"])
    store = ReviewStore(source, tmp_path / "workspace")
    body = SaveReview.model_validate(
        {
            "record": original,
            "revision": 0,
            "reviewer": "TEST ONLY",
            "status": "needs_review",
            "reviewer_notes": "Preserve the supplied answer/ambiguity; not content approval",
        }
    )
    store.save("ce-msc-1404-112", body)
    before = store.get("ce-msc-1404-112")
    history = store.audit("ce-msc-1404-112")
    detail = store.detail("ce-msc-1404-112")
    assert detail["presentation"]["images"][original["images"][0]]["role"] == "source_reference"
    assert detail["record"] == before["record"]
    assert detail["record"]["answer"] == 2
    assert detail["record"]["options"] == original["options"]
    assert detail["record"]["text"] == original["text"]
    assert store.get("ce-msc-1404-112") == before
    assert store.audit("ce-msc-1404-112") == history
    assert source.records["ce-msc-1404-112"] == original
    assert source.exporter.validate([original], source.root / "export", 1)["valid"]
    store.engine.dispose()


def test_preview_metadata_is_outside_exchange_and_static_renderer_is_local(tmp_path):
    app = create_app(HANDOFF, tmp_path / "workspace")
    with TestClient(app, base_url="http://localhost") as client:
        response = client.get("/api/studio/questions/ce-msc-1404-112").json()
        assert "presentation" not in response["record"]
        assert response["record"] == response["original"]
        assert client.get("/static/preview.js").status_code == 200
        assert "/static/preview.js" in client.get("/").text


def test_q112_export_stays_original_and_valid_with_reference_manifest(source, tmp_path):
    store = ReviewStore(source, tmp_path / "TEST-ONLY-workspace")
    record = copy.deepcopy(source.records["ce-msc-1404-112"])
    request = SaveReview.model_validate(
        {
            "revision": 0,
            "record": record,
            "status": "verified",
            "reviewer": "AUTOMATED EXPORT FIXTURE — NOT HUMAN CONTENT APPROVAL",
            "reviewer_notes": "Test provenance preservation only",
            "acknowledged_flags": True,
        }
    )
    store.save("ce-msc-1404-112", request)
    result = store.export("reviewed")
    rows = source.exporter.load(
        store.directory / "exports" / result["release_id"] / "exchange.import-ready.json"
    )
    assert result["validation"]["valid"] and len(rows) == 1
    for key in ("text", "options", "answer", "images", "key_status"):
        assert rows[0][key] == record[key]
    assert "presentation" not in rows[0]
    assert source.exporter.validate(rows, store.directory / "exports" / result["release_id"], 1)[
        "valid"
    ]
    store.engine.dispose()
