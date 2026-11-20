import copy
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from jsonschema import Draft202012Validator
from sqlalchemy import select

from konkur.review.app import create_app
from konkur.review.content import ContentWorkspace, events
from konkur.review.content_schemas import CropRequest
from konkur.review.contract import ContentQuestion, validate_content
from konkur.review.source import Handoff, digest, load
from konkur.review.store import ReviewStore

ROOT = Path(__file__).resolve().parents[1]
HANDOFF = ROOT / "data/handoff/1404/Konkur1404_Phase1"
HEADERS = {"X-Review-Studio": "1"}
REVIEWER = "AUTOMATED FIXTURE — NOT CONTENT APPROVAL"


@pytest.fixture(scope="module")
def source():
    return Handoff(HANDOFF)


@pytest.fixture
def client(tmp_path):
    app = create_app(HANDOFF, tmp_path / "workspace")
    with TestClient(app, base_url="http://localhost") as value:
        yield value, app.state.content


def crop_body(**changes):
    body = dict(
        revision=0,
        reviewer=REVIEWER,
        source="source_images/questions/q069.png",
        x=24,
        y=136,
        width=566,
        height=430,
        alt="درخت جستجوی سؤال ۶۹",
        purpose="figure",
    )
    return body | changes


def test_115_contract_records_identity_arrays_d12_booklet_and_originals(client):
    api, content = client
    before = copy.deepcopy(content.source.records)
    rows = [content.project(qid) for qid in before]
    report = validate_content(rows, content.image_root, expected=115, official=content.official)
    assert report["valid"] and len(report["d12_requires_draft"]) == 115
    assert report["publication_status"] == "draft"
    schema = ContentQuestion.model_json_schema()
    for row in rows:
        Draft202012Validator(schema).validate(row)
        model = ContentQuestion.model_validate(row)
        assert model.stable_id in before
        assert row["answer"] == content.answers(before[model.stable_id]["answer"])
        assert row["authored"] is False and row["booklet_type"] == "C"
        assert row["course"] is None and row["chapter"] is None
        assert row["explanation"] is None and len(row["options"]) == 4
    assert content.source.records == before
    assert api.get("/api/studio/questions").json()["total"] == 115


@pytest.mark.parametrize(
    "change",
    [
        {"options": ["a", "b", "c"]},
        {"options": ["a", "b", "", "d"]},
        {"answer": [0]},
        {"answer": [5]},
        {"answer": [True]},
        {"answer": [1, 1]},
        {"explanation": ""},
        {"explanation": "   "},
        {"booklet_type": "335C"},
        {"authored": True},
        {"authored": 0},
        {"authored_id": "auth-dsa-0001"},
        {"text": r"Unclosed \(x"},
        {"text": '<b style="color:red">bad</b>'},
        {"text": "<svg><script>alert(1)</script></svg>"},
        {"text": '<svg><line x1="0" href="https://evil.invalid"/></svg>'},
        {"text": '<img src="https://evil.invalid/a.png">'},
        {"text": "{{img:0}}", "images": ["../evil.png"]},
    ],
)
def test_contract_rejects_structural_or_unsafe_records(client, change):
    _, content = client
    row = content.project("ce-msc-1404-1") | change
    assert not validate_content([row], content.image_root)["valid"]


def test_deleted_answers_and_allowed_html_svg_and_null_explanation(client):
    _, content = client
    row = content.project("ce-msc-1404-1")
    row.update(
        answer=[],
        key_status="official",
        explanation=None,
        text="<b>Text</b><br><u>word</u><table><tr><td>x</td></tr></table>"
        '<svg viewBox="0 0 100 50"><rect x="1" y="1" width="90" height="40" '
        'fill="none" stroke="black"/><line x1="1" y1="2" x2="3" y2="4"/>'
        '<text x="10" y="20">A</text></svg>',
    )
    report = validate_content([row], content.image_root)
    assert report["valid"] and report["d12_requires_draft"] == ["ce-msc-1404-1"]
    assert not validate_content([row, row], content.image_root)["valid"]
    row["answer"] = [2]
    assert not validate_content([row], content.image_root, official=content.official)["valid"]


def test_crop_real69_source_preservation_idempotency_alt_and_restart(client):
    api, content = client
    path = content.source.assets[crop_body()["source"]]
    before = digest(path)
    response = api.post(
        "/api/studio/content/ce-msc-1404-69/crops", json=crop_body(), headers=HEADERS
    )
    assert response.status_code == 200, response.text
    result = response.json()
    assert result["index"] == 0 and result["asset"]["width"] == 566
    assert result["asset"]["height"] == 430
    repeat = api.post(
        "/api/studio/content/ce-msc-1404-69/crops", json=crop_body(), headers=HEADERS
    ).json()
    assert repeat["existing"] and len(repeat["content"]["assets"]) == 1
    body = dict(revision=1, reviewer=REVIEWER, alt="شرح فارسی اصلاح‌شده")
    assert (
        api.put(
            "/api/studio/content/ce-msc-1404-69/assets/0", json=body, headers=HEADERS
        ).status_code
        == 200
    )
    reloaded = ContentWorkspace(ReviewStore(content.source, content.directory))
    assert reloaded.question("ce-msc-1404-69")["assets"][0]["alt"] == body["alt"]
    assert api.get("/content-images/" + result["asset"]["path"]).content.startswith(b"\x89PNG")
    assert digest(path) == before
    assert len(content.history("question", "ce-msc-1404-69")) == 2
    reloaded.store.engine.dispose()


def test_crop_caps_width_rejects_bounds_sources_and_stale_revision(client):
    api, content = client
    response = api.post(
        "/api/studio/content/ce-msc-1404-69/crops",
        json=crop_body(x=0, y=0, width=1375, height=607),
        headers=HEADERS,
    )
    assert response.status_code == 200 and response.json()["asset"]["width"] == 1200
    for changes in [
        dict(x=1400),
        dict(source="../x.png"),
        dict(source="source_images/questions/q001.png"),
    ]:
        assert (
            api.post(
                "/api/studio/content/ce-msc-1404-69/crops",
                json=crop_body(**changes),
                headers=HEADERS,
            ).status_code
            == 422
        )
    assert (
        api.post(
            "/api/studio/content/ce-msc-1404-69/crops", json=crop_body(), headers=HEADERS
        ).status_code
        == 409
    )
    assert api.get("/content-images/%2e%2e%2freviews.sqlite3").status_code == 404
    assert len(content.question("ce-msc-1404-69")["assets"]) == 1


def test_placeholders_missing_duplicate_and_tampered_assets(client):
    api, content = client
    asset = api.post(
        "/api/studio/content/ce-msc-1404-69/crops", json=crop_body(), headers=HEADERS
    ).json()["asset"]
    row = content.project("ce-msc-1404-69")
    row["text"] += "\n{{img:0}}"
    row["images"] = [asset["path"]]
    assert validate_content([row], content.image_root)["valid"]
    row["text"] += "{{img:0}}"
    assert not validate_content([row], content.image_root)["valid"]
    row["text"] = "{{img:2}}"
    assert not validate_content([row], content.image_root)["valid"]
    path = content.image_root / asset["path"]
    path.write_bytes(b"not a PNG")
    assert not validate_content([row], content.image_root)["valid"]
    assert api.get("/content-images/" + asset["path"]).status_code == 409


def test_shared_passage_boundaries_equality_english_revision_and_drafts(client):
    api, content = client
    expected = [
        (range(11, 16), "1404-reading-passage-1"),
        (range(16, 21), "1404-reading-passage-2"),
        (range(21, 26), "1404-reading-passage-3"),
    ]
    for numbers, group in expected:
        assert content.passage(group)["members"] == list(numbers)
        text = "<b><u>TEST passage</u></b><br><br>Paragraph one.<br>____ (1)"
        body = dict(revision=0, reviewer=REVIEWER, text=text, status="draft", notes="TEST only")
        assert (
            api.put("/api/studio/passages/" + group, json=body, headers=HEADERS).status_code == 200
        )
        assert (
            api.put("/api/studio/passages/" + group, json=body, headers=HEADERS).status_code == 409
        )
        rows = [content.project(f"ce-msc-1404-{number}") for number in numbers]
        assert {row["passage"] for row in rows} == {text}
        assert {row["lang"] for row in rows} == {"english"}
        assert content.passage(group)["status"] == "draft"
        assert len(content.history("passage", group)) == 1
    assert api.get("/api/studio/passages/missing").status_code == 404
    assert content.store.audit("ce-msc-1404-11") == []


def test_content_changes_invalidate_effective_approval_without_erasing_old_history(client):
    api, content = client
    detail = api.get("/api/studio/questions/ce-msc-1404-1").json()
    body = {
        key: detail[key] for key in ["record", "revision", "reviewer_notes", "acknowledged_flags"]
    }
    body.update(reviewer=REVIEWER, status="verified")
    assert (
        api.put("/api/studio/questions/ce-msc-1404-1", json=body, headers=HEADERS).status_code
        == 200
    )
    assert not content.needs_review("ce-msc-1404-1")
    history = content.store.audit("ce-msc-1404-1")
    assert (
        api.put(
            "/api/studio/content/ce-msc-1404-1",
            json=dict(revision=0, reviewer=REVIEWER, course=None, lang="english"),
            headers=HEADERS,
        ).status_code
        == 200
    )
    assert content.needs_review("ce-msc-1404-1")
    assert content.store.audit("ce-msc-1404-1") == history
    assert content.store.get("ce-msc-1404-1")["status"] == "verified"


def test_draft_package_all115_current_contract_and_legacy_compatibility(client):
    api, content = client
    response = api.post("/api/studio/packages", json={"mode": "draft"}, headers=HEADERS)
    assert response.status_code == 200, response.text
    package = response.json()
    folder = content.directory / "packages" / package["release_id"]
    rows = load(folder / "questions.json")
    assert len(rows) == 115 and package["validation"]["valid"]
    assert all(row["explanation"] is None for row in rows)
    assert len(load(folder / "import-policy.json")["d12_requires_draft"]) == 115
    assert load(folder / "provenance.json")["standard_sha256"] == digest(
        ROOT / "docs/CONTENT_STANDARD.md"
    )
    assert not content.store.snapshots()
    assert api.get(package["download_url"]).status_code == 200
    assert (
        api.post("/api/studio/packages", json={"mode": "complete"}, headers=HEADERS).status_code
        == 422
    )
    assert api.post("/api/studio/exports", json={}, headers=HEADERS).status_code == 422
    assert not validate_content(list(content.source.records.values()), content.image_root)["valid"]


def test_current_package_blocks_invalid_saved_draft_and_atomic_audit_failure(client, monkeypatch):
    from sqlalchemy.engine import Connection

    api, content = client
    detail = api.get("/api/studio/questions/ce-msc-1404-1").json()
    body = {
        key: detail[key] for key in ["record", "revision", "reviewer_notes", "acknowledged_flags"]
    }
    body.update(reviewer=REVIEWER, status="draft")
    body["record"]["options"][0] = ""
    assert (
        api.put("/api/studio/questions/ce-msc-1404-1", json=body, headers=HEADERS).status_code
        == 200
    )
    assert (
        api.post("/api/studio/packages", json={"mode": "draft"}, headers=HEADERS).status_code == 422
    )
    original = Connection.execute

    def fail(connection, statement, *args, **kwargs):
        if getattr(getattr(statement, "table", None), "name", None) == "phase2b_history":
            raise RuntimeError("audit failure")
        return original(connection, statement, *args, **kwargs)

    monkeypatch.setattr(Connection, "execute", fail)
    with pytest.raises(RuntimeError, match="audit failure"):
        content.crop("ce-msc-1404-69", CropRequest.model_validate(crop_body()))
    assert content.question("ce-msc-1404-69")["assets"] == []
    with content.store.engine.connect() as connection:
        assert connection.execute(select(events)).all() == []
