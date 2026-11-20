import copy
import json
import zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from konkur.review.app import create_app
from konkur.review.schemas import SaveReview
from konkur.review.source import Handoff, digest
from konkur.review.store import ReviewError, ReviewStore, reviews

ROOT = Path(__file__).resolve().parents[1]
HANDOFF = ROOT / "data/handoff/1404/Konkur1404_Phase1"
HEADERS = {"X-Review-Studio": "1"}


@pytest.fixture(scope="module")
def handoff():
    return Handoff(HANDOFF)


@pytest.fixture
def studio(tmp_path):
    app = create_app(HANDOFF, tmp_path / "studio")
    with TestClient(app, base_url="http://localhost") as client:
        yield client, app.state.store


def payload(client, number=1, **changes):
    question = client.get(f"/api/studio/questions/ce-msc-1404-{number}").json()
    result = {
        key: question[key] for key in ("revision", "record", "reviewer_notes", "acknowledged_flags")
    }
    result.update(reviewer="AUTOMATED TEST ONLY — not human content approval", status="draft")
    result.update(changes)
    return result


def put(client, body, number=1):
    return client.put(f"/api/studio/questions/ce-msc-1404-{number}", json=body, headers=HEADERS)


def test_all_115_stable_identities_images_flags_and_search(studio, handoff):
    client, _ = studio
    listing = client.get("/api/studio/questions").json()
    assert len(listing["items"]) == listing["counts"]["unreviewed"] == 115
    assert len({item["id"] for item in listing["items"]}) == 115
    for item in listing["items"]:
        detail = client.get("/api/studio/questions/" + item["id"]).json()
        image = client.get("/assets/" + detail["source_image"])
        assert image.status_code == 200 and image.content.startswith(b"\x89PNG\r\n\x1a\n")
        assert detail["record"] == detail["original"] == handoff.records[item["id"]]
        assert detail["structural_validation"]["valid"]
    flagged = client.get("/api/studio/questions?flagged=true").json()["items"]
    assert {31, 79, 112, *range(11, 26)} <= {q["number"] for q in flagged}
    assert len(flagged) == 18
    assert client.get("/api/studio/questions?q=greenhouse").json()["items"][0]["number"] == 2
    assert len(client.get("/api/studio/questions?limit=5&offset=5").json()["items"]) == 5
    assert client.get("/api/studio/questions?status=bad").status_code == 422
    assert client.get("/api/studio/questions/unknown").status_code == 404


def test_persistence_across_app_restart_and_audit(studio):
    client, store = studio
    body = payload(client)
    original = copy.deepcopy(body["record"])
    body["record"]["text"] += " — edited draft"
    response = put(client, body)
    assert response.status_code == 200
    assert response.json()["revision"] == 1
    body = payload(client, status="needs_review", reviewer_notes="Check source")
    assert put(client, body).json()["status"] == "needs_review"
    body = payload(client, status="verified")
    assert put(client, body).json()["status"] == "verified"
    second = create_app(HANDOFF, store.directory)
    with TestClient(second, base_url="http://localhost") as reloaded:
        detail = reloaded.get("/api/studio/questions/ce-msc-1404-1").json()
        assert detail["record"]["text"].endswith("edited draft")
        assert detail["original"] == original
        assert detail["status"] == "verified" and detail["revision"] == 3
        audit = reloaded.get("/api/studio/questions/ce-msc-1404-1/history").json()["items"]
        assert [q["status"] for q in audit] == ["verified", "needs_review", "draft"]
        assert [q["revision"] for q in audit] == [3, 2, 1]
    handoff_before = digest(HANDOFF / "export/exchange.all.json")
    assert handoff_before == store.source.checksums["export/exchange.all.json"]


@pytest.mark.parametrize("number", [11, 31, 79, 112])
def test_flagged_verification_needs_explicit_review_and_keeps_flag(studio, number):
    client, _ = studio
    body = payload(client, number, status="verified")
    assert put(client, body, number).status_code == 422
    body["acknowledged_flags"] = True
    assert put(client, body, number).status_code == 422
    body["reviewer_notes"] = "TEST acknowledgement only; not subject-matter approval"
    assert put(client, body, number).status_code == 200
    detail = client.get(f"/api/studio/questions/ce-msc-1404-{number}").json()
    assert detail["flags"] and detail["status"] == "verified"
    if number == 31:
        assert detail["record"]["answer"] == 3 and detail["record"]["key_status"] == "conflict"


def test_official_keys_identity_and_passage_assets_cannot_be_changed(studio):
    client, _ = studio
    for field, value in [("answer", 2), ("key_status", "official"), ("number", 32)]:
        body = payload(client, 31)
        body["record"][field] = value
        assert put(client, body, 31).status_code == 422
    for field, value in [("ctx", None), ("images", [])]:
        body = payload(client, 11)
        body["record"][field] = value
        assert put(client, body, 11).status_code == 422
    body = payload(client)
    body["record"]["answer"] = True
    assert put(client, body).status_code == 422


def test_invalid_drafts_persist_but_cannot_be_approved_or_released(studio):
    client, _ = studio
    body = payload(client)
    body["record"]["options"][2] = ""
    response = put(client, body)
    assert response.status_code == 200
    assert response.json()["structural_validation"]["valid"] is False
    body = payload(client, status="verified")
    assert put(client, body).status_code == 422
    assert client.post("/api/studio/exports", json={}, headers=HEADERS).status_code == 422
    body = payload(client)
    body["record"]["options"].pop()
    assert put(client, body).status_code == 422


def test_optimistic_conflict_and_atomic_racing_saves(studio):
    client, store = studio
    body = payload(client)
    assert put(client, body).status_code == 200
    assert put(client, body).status_code == 409
    request = SaveReview.model_validate(payload(client))

    def attempt():
        try:
            return store.save("ce-msc-1404-1", request)["revision"]
        except ReviewError as error:
            return error.status

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(lambda _: attempt(), range(2)))
    assert sorted(results) == [2, 409]
    assert len(store.audit("ce-msc-1404-1")) == 2


def test_history_failure_rolls_back_current_review(studio, monkeypatch):
    from sqlalchemy.engine import Connection

    client, store = studio
    original_execute = Connection.execute

    def failing_execute(connection, statement, *args, **kwargs):
        if getattr(getattr(statement, "table", None), "name", None) == "history":
            raise RuntimeError("simulated audit failure")
        return original_execute(connection, statement, *args, **kwargs)

    monkeypatch.setattr(Connection, "execute", failing_execute)
    with pytest.raises(RuntimeError, match="audit failure"):
        store.save("ce-msc-1404-1", SaveReview.model_validate(payload(client)))
    assert store.get("ce-msc-1404-1")["revision"] == 0
    assert store.audit("ce-msc-1404-1") == []


def test_release_uses_phase1_exporter_and_validator_and_only_approved_edits(studio, monkeypatch):
    client, store = studio
    body = payload(client, status="verified")
    body["record"]["note"] += "\nTEST-only approved overlay"
    body["record"]["text"] += " Paired math $x^2$"
    assert put(client, body).status_code == 200
    body = payload(client, 2)
    body["record"]["text"] += "MUST NOT LEAK DRAFT"
    assert put(client, body, 2).status_code == 200
    calls = []
    original_export = store.source.exporter.export

    def tracked_export(args):
        calls.append(args.select)
        return original_export(args)

    monkeypatch.setattr(store.source.exporter, "export", tracked_export)
    assert (
        client.post("/api/studio/exports", json={"mode": "complete"}, headers=HEADERS).status_code
        == 422
    )
    response = client.post("/api/studio/exports", json={"mode": "reviewed"}, headers=HEADERS)
    assert response.status_code == 200, response.text
    result = response.json()
    assert result["count"] == 1 and result["validation"]["valid"]
    assert calls == ["archive"]
    exported = store.directory / "exports" / result["release_id"]
    rows = json.loads((exported / "exchange.import-ready.json").read_text(encoding="utf-8"))
    assert rows[0]["number"] == 1 and rows[0]["note"].endswith("approved overlay")
    assert rows[0]["text"].endswith(r"Paired math \(x^2\)")
    assert store.source.exporter.validate(rows, exported, 1)["valid"]
    assert (exported / "provenance.json").is_file()
    assert (exported / "review-history.json").is_file()
    response = client.get(result["download_url"])
    assert response.status_code == 200
    with zipfile.ZipFile(exported.with_suffix(".zip")) as archive:
        assert "books/1404/page_03.png" in archive.namelist()
        assert "checksums.json" in archive.namelist()
    assert digest(exported.with_suffix(".zip")) == result["sha256"]
    second = client.post("/api/studio/exports", json={}, headers=HEADERS).json()
    assert second["release_id"] != result["release_id"]


def test_corrupted_approved_workspace_is_revalidated_before_export(studio):
    client, store = studio
    body = payload(client, status="verified")
    assert put(client, body).status_code == 200
    snapshot = store.get("ce-msc-1404-1")
    snapshot["record"]["options"] = ["only one"]
    with store.engine.begin() as connection:
        connection.execute(
            reviews.update()
            .where(reviews.c.question_id == "ce-msc-1404-1")
            .values(snapshot=json.dumps(snapshot))
        )
    assert client.post("/api/studio/exports", json={}, headers=HEADERS).status_code == 422
    with store.engine.connect() as connection:
        assert connection.execute(select(reviews.c.revision)).scalar_one() == 1


@pytest.mark.parametrize(
    "unsafe",
    [
        "<script>alert(1)</script>",
        '<img src="https://evil.invalid/x" onerror="alert(1)">',
        '<a href="javascript:alert(1)">link</a>',
        r"\(\href{javascript:alert(1)}{x}\)",
    ],
)
def test_active_content_stays_draft_and_blocks_approval(studio, unsafe):
    client, _ = studio
    body = payload(client)
    body["record"]["text"] = unsafe
    assert put(client, body).status_code == 200
    body = payload(client, status="verified")
    assert put(client, body).status_code == 422


def test_literal_math_comparisons_validate_unchanged(handoff):
    record = copy.deepcopy(handoff.records["ce-msc-1404-38"])
    assert handoff.validate([record])["valid"]
    record["options"][0] = r"\(0<x<1,\quad \theta>0\)"
    assert handoff.validate([record])["valid"]


def test_host_origin_asset_paths_and_http_headers(studio):
    client, _ = studio
    body = payload(client)
    path = "/api/studio/questions/ce-msc-1404-1"
    assert client.put(path, json=body).status_code == 403
    assert (
        client.put(
            path, json=body, headers=HEADERS | {"Origin": "https://evil.invalid"}
        ).status_code
        == 403
    )
    assert client.get("/health", headers={"Host": "evil.invalid"}).status_code == 400
    assert client.get("/assets/books/1404/missing.png").status_code == 404
    assert client.get("/assets/%2e%2e%2foriginals/questions_1404.json").status_code == 404
    page = client.get("/")
    assert page.status_code == 200 and '<html lang="fa" dir="rtl">' in page.text
    assert "frame-ancestors 'none'" in page.headers["content-security-policy"]
    assert client.get("/static/vendor/tex-svg.js").status_code == 200
    assert client.get("/static/vendor/ui/safe.js").status_code == 200
    assert client.get("/openapi.json").status_code == 200


def test_workspace_cannot_be_inside_original_handoff(handoff):
    with pytest.raises(ValueError, match="immutable handoff"):
        ReviewStore(handoff, HANDOFF / "review")


def test_loading_handoff_never_writes_source_or_bytecode():
    before = {
        str(p.relative_to(HANDOFF)): (p.stat().st_size, p.stat().st_mtime_ns)
        for p in HANDOFF.rglob("*")
        if p.is_file()
    }
    Handoff(HANDOFF)
    after = {
        str(p.relative_to(HANDOFF)): (p.stat().st_size, p.stat().st_mtime_ns)
        for p in HANDOFF.rglob("*")
        if p.is_file()
    }
    assert before == after
