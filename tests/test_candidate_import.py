"""Importer tests use segmentation outputs, never evaluation/holdout references."""

import copy
import json
import sqlite3
import zipfile
from pathlib import Path

import pymupdf
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import event

from konkur.review import candidates as module
from konkur.review.app import create_app
from konkur.review.candidates import CandidateSource, draft_id, import_candidates, initialize
from konkur.review.contract import validate_content
from konkur.review.import_cli import recovery
from konkur.review.source import digest

ROOT = Path(__file__).resolve().parents[1]
ACTUAL = ROOT / "data/benchmarks/1405-phase3b4-20261111/release-03/candidates.json"
HEADERS = {"X-Review-Studio": "1"}
META = {"field": "it", "level": "phd", "year": 1410, "booklet_type": "B"}


def write(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False), encoding="utf-8")
    return path


@pytest.fixture
def inputs(tmp_path):
    pdf = tmp_path / "source.pdf"
    with pymupdf.open() as document:
        page = document.new_page(width=600, height=850)
        page.insert_text((50, 70), "Synthetic source for importer tests only")
        document.save(pdf)
        page.get_pixmap().save(tmp_path / "source.png")
    sha = digest(pdf)
    image = {
        "page": 1,
        "image": str(tmp_path / "source.png"),
        "sha256": digest(tmp_path / "source.png"),
    }
    rows = []
    for identifier, number, slots in [
        ("arbitrary / label 001", None, [2, 4]),
        ("not-the-question-number", 19, [1, 2, 3, 4]),
    ]:
        rows.append(
            {
                "id": identifier,
                "number": number,
                "statement": "متن OCR <script>unsafe</script>" + r" \(x<y\)",
                "options": [
                    {
                        "position": slot,
                        "text": f"option {slot}",
                        "source_spans": [
                            {"page": 1, "bbox_points": [50, 100 + slot * 10, 200, 110 + slot * 10]}
                        ],
                    }
                    for slot in slots
                ],
                "source_pages": [1],
                "source_spans": [{"page": 1, "bbox_points": [40, 40, 550, 300]}],
                "source_regions": [{"page": 1, "bbox_points": [50, 50, 300, 80], "id": "r1"}],
                "warnings": ["synthetic uncertainty"],
                "source_evidence": [],
                "confidence_signals": {"ocr": {"text_accuracy": None}},
            }
        )
    document = {
        "schema_version": "question-candidates/1",
        "source": {"sha256": sha},
        "candidates": rows,
        "page_evidence": [image],
    }
    return pdf, write(tmp_path / "candidates.json", document), document


@pytest.fixture
def workspace(tmp_path, inputs):
    directory = tmp_path / "new-exam"
    initialize(directory, META, inputs[0])
    return directory


def body(client, qid, **changes):
    detail = client.get("/api/studio/questions/" + qid).json()
    result = {
        key: detail[key]
        for key in (
            "record",
            "revision",
            "reviewer_notes",
            "acknowledged_flags",
        )
    }
    result.update(reviewer="Automated fixture only", status="draft")
    result.update(changes)
    return result


def put(client, qid, payload):
    return client.put("/api/studio/questions/" + qid, json=payload, headers=HEADERS)


def test_generic_initialization_no_overwrite_optional_key(tmp_path, inputs):
    directory = tmp_path / "generic"
    key = tmp_path / "optional-key.txt"
    key.write_text("Reference only, not authenticated", encoding="utf-8")
    before = digest(inputs[0])
    manifest = initialize(directory, META, inputs[0], key)
    assert manifest["exam"] == META
    assert manifest["official_key"]["answers_applied"] is False
    assert digest(inputs[0]) == before
    with pytest.raises(ValueError, match="already exists"):
        initialize(directory, META, inputs[0])
    assert CandidateSource(directory).records == {}


def test_dry_run_is_read_only_sparse_drafts_and_trace(workspace, inputs):
    # SQLite may create transient WAL locking sidecars on a read-only connection.
    before = {
        p.relative_to(workspace): digest(p)
        for p in workspace.rglob("*")
        if p.is_file() and not p.name.endswith(("-wal", "-shm"))
    }
    report = import_candidates(workspace, inputs[1], dry_run=True)
    after = {
        p.relative_to(workspace): digest(p)
        for p in workspace.rglob("*")
        if p.is_file() and not p.name.endswith(("-wal", "-shm"))
    }
    assert report["valid"] and report["counts"] == {"add": 2}
    assert before == after and CandidateSource(workspace).records == {}
    assert import_candidates(workspace, inputs[1])["committed"] == 2
    source = CandidateSource(workspace)
    qid = draft_id(inputs[2]["candidates"][0]["id"])
    record = source.records[qid]
    assert record["number"] is None and record["option_positions"] == [2, 4]
    assert record["options"] == ["option 2", "option 4"]
    assert record["answer"] == [] and record["key_status"] == "unresolved"
    assert "&lt;script&gt;" in record["text"]
    assert r"\(x<y\)" in record["text"]
    assert source.provenance_for(record)["candidate"] == inputs[2]["candidates"][0]
    source.verify()


def test_incomplete_edit_restart_source_and_audit(workspace, inputs):
    import_candidates(workspace, inputs[1])
    qid = draft_id(inputs[2]["candidates"][0]["id"])
    app = create_app(workspace=workspace)
    with TestClient(app, base_url="http://localhost") as client:
        detail = client.get("/api/studio/questions/" + qid).json()
        assert detail["content"]["import_draft"] and not detail["structural_validation"]["valid"]
        assert client.get("/assets/" + detail["source_image"]).content.startswith(b"\x89PNG")
        payload = body(client, qid)
        payload["record"]["number"] = 7
        payload["record"]["text"] = "ویرایش پیش‌نویس"
        assert put(client, qid, payload).json()["revision"] == 1
        assert put(client, qid, payload).status_code == 409
        payload = body(
            client, qid, status="verified", acknowledged_flags=True, reviewer_notes="Test only"
        )
        assert put(client, qid, payload).status_code == 422
        payload = body(client, qid)
        payload["record"]["candidate_id"] = "new ID"
        assert put(client, qid, payload).status_code == 422
        payload = body(client, qid)
        payload["record"]["answer"] = [1]
        assert put(client, qid, payload).status_code == 422
    restarted = create_app(workspace=workspace)
    with TestClient(restarted, base_url="http://localhost") as client:
        detail = client.get("/api/studio/questions/" + qid).json()
        assert detail["record"]["number"] == 7
        assert detail["record"]["option_positions"] == [2, 4]
        assert detail["original"]["number"] is None
        assert len(client.get("/api/studio/questions/" + qid + "/history").json()["items"]) == 1
        assert client.get("/api/studio/questions?year=1410").json()["total"] == 2


def test_idempotency_conflicts_and_reviewed_record_protection(workspace, inputs):
    import_candidates(workspace, inputs[1])
    qid = draft_id(inputs[2]["candidates"][1]["id"])
    app = create_app(workspace=workspace)
    with TestClient(app, base_url="http://localhost") as client:
        payload = body(
            client,
            qid,
            status="verified",
            acknowledged_flags=True,
            reviewer_notes="Automated fixture, not real approval",
        )
        assert put(client, qid, payload).status_code == 200
        before = client.get("/api/studio/questions/" + qid).json()
        repeated = import_candidates(workspace, inputs[1])
        assert repeated["counts"] == {"unchanged": 2} and repeated["committed"] == 0
        altered = copy.deepcopy(inputs[2])
        altered["candidates"][1]["statement"] = "changed upstream"
        path = write(inputs[1].with_name("changed.json"), altered)
        conflict = import_candidates(workspace, path)
        assert not conflict["valid"] and conflict["counts"]["conflict"] == 1
        assert client.get("/api/studio/questions/" + qid).json() == before


@pytest.mark.parametrize("defect", ["pdf", "checksum", "box", "duplicate", "escape"])
def test_invalid_import_never_publishes_a_partial_batch(workspace, inputs, defect):
    data = copy.deepcopy(inputs[2])
    if defect == "pdf":
        data["source"]["sha256"] = "bad"
    elif defect == "checksum":
        data["page_evidence"][0]["sha256"] = "bad"
    elif defect == "box":
        data["candidates"][1]["source_spans"][0]["bbox_points"][2] = 9999
    elif defect == "duplicate":
        data["candidates"].append(data["candidates"][0])
    else:
        data["candidates"][0]["source_evidence"] = [
            {
                "pdf_sha256": data["source"]["sha256"],
                "path": "../source.png",
            }
        ]
    path = write(inputs[1].with_name("invalid.json"), data)
    try:
        assert import_candidates(workspace, path)["valid"] is False
    except ValueError:
        assert defect == "pdf"
    assert CandidateSource(workspace).records == {}


def test_copy_failure_and_transaction_rollback_recover(workspace, inputs, monkeypatch):
    real = module.atomic_blob
    calls = 0

    def fail_copy(*args):
        nonlocal calls
        calls += 1
        if calls == 2:
            raise OSError("Injected copy failure")
        return real(*args)

    monkeypatch.setattr(module, "atomic_blob", fail_copy)
    with pytest.raises(OSError, match="Injected"):
        import_candidates(workspace, inputs[1])
    assert not CandidateSource(workspace).records
    assert len(recovery(workspace)["failed_receipts"]) == 1
    monkeypatch.setattr(module, "atomic_blob", real)
    real_store = module.ReviewStore

    def fault_store(*args):
        store = real_store(*args)

        def fail_commit(connection, cursor, statement, parameters, context, executemany):
            if statement.startswith("INSERT INTO candidate_imports"):
                raise RuntimeError("Injected transaction failure after candidate inserts")

        event.listen(store.engine, "before_cursor_execute", fail_commit)
        return store

    monkeypatch.setattr(module, "ReviewStore", fault_store)
    with pytest.raises(RuntimeError, match="Injected transaction"):
        import_candidates(workspace, inputs[1])
    assert not CandidateSource(workspace).records
    monkeypatch.setattr(module, "ReviewStore", real_store)
    assert import_candidates(workspace, inputs[1])["committed"] == 2
    assert recovery(workspace)["visible_candidates"] == 2


def test_structural_export_filters_missing_duplicate_and_orders_slots(workspace, inputs):
    # Configuration beside review data must never be copied into an educational ZIP.
    dotenv_secret = b"synthetic-export-exclusion-fixture"
    dotenv_path = workspace / ".env"
    dotenv_path.write_bytes(b"GEMINI_API_KEY=" + dotenv_secret + b"\n")
    import_candidates(workspace, inputs[1])
    app = create_app(workspace=workspace)
    qid = draft_id(inputs[2]["candidates"][0]["id"])
    with TestClient(app, base_url="http://localhost") as client:
        response = client.post("/api/studio/packages", json={"mode": "draft"}, headers=HEADERS)
        assert response.status_code == 200
        report = response.json()
        assert report["count"] == 1 and report["excluded_count"] == 1
        with zipfile.ZipFile(report["package_path"]) as archive:
            for member in archive.namelist():
                assert not any(
                    part == ".env" or part.startswith(".env.") for part in Path(member).parts
                )
                assert dotenv_secret not in archive.read(member)
            records = json.loads(archive.read("questions.json"))
            assert records[0]["number"] == 19 and records[0]["answer"] == []
            assert records[0]["explanation"] is None and "candidate_id" not in records[0]
            assert validate_content(records, workspace / "content-images")["valid"]
        assert dotenv_path.read_bytes() == b"GEMINI_API_KEY=" + dotenv_secret + b"\n"
        payload = body(client, qid)
        payload["record"]["number"] = 19
        payload["record"]["option_positions"] = [4, 2, 1, 3]
        payload["record"]["options"] = ["four", "two", "one", "three"]
        assert put(client, qid, payload).status_code == 200
        blocked = client.post("/api/studio/packages", json={"mode": "draft"}, headers=HEADERS)
        assert blocked.status_code == 422
        payload = body(client, qid)
        payload["record"]["number"] = 7
        assert put(client, qid, payload).status_code == 200
        projection = client.get("/api/studio/content/" + qid).json()["contract_record"]
        assert projection["options"] == ["one", "two", "three", "four"]


def test_crop_links_reuses_existing_content_history(workspace, inputs):
    import_candidates(workspace, inputs[1])
    app = create_app(workspace=workspace)
    qid = draft_id(inputs[2]["candidates"][1]["id"])
    with TestClient(app, base_url="http://localhost") as client:
        detail = client.get("/api/studio/questions/" + qid).json()
        ref = detail["source_image"]
        before = digest(app.state.store.source.assets[ref])
        crop = {
            "revision": 0,
            "reviewer": "Automated test",
            "source": ref,
            "x": 30,
            "y": 40,
            "width": 300,
            "height": 120,
            "alt": "آزمایش",
        }
        result = client.post("/api/studio/content/" + qid + "/crops", json=crop, headers=HEADERS)
        assert result.status_code == 200
        saved = result.json()
        assert saved["asset"]["path"].startswith("1410/")
        payload = body(client, qid)
        payload["record"]["text"] += "\n{{img:0}}"
        assert put(client, qid, payload).status_code == 200
        content = client.get("/api/studio/content/" + qid).json()
        assert content["validation"]["valid"]
        assert client.get("/content-images/" + saved["asset"]["path"]).status_code == 200
        assert digest(app.state.store.source.assets[ref]) == before
        assert app.state.content.history("question", qid)


def test_generic_exam_does_not_inherit_unrelated_1404_visual_audit(tmp_path, inputs):
    directory = tmp_path / "different-booklet"
    initialize(
        directory, {"field": "ce", "level": "msc", "year": 1404, "booklet_type": "B"}, inputs[0]
    )
    data = copy.deepcopy(inputs[2])
    data["candidates"] = [data["candidates"][1]]
    data["candidates"][0]["number"] = 80
    path = write(inputs[1].with_name("different-booklet.json"), data)
    import_candidates(directory, path)
    with TestClient(create_app(workspace=directory), base_url="http://localhost") as client:
        qid = draft_id(data["candidates"][0]["id"])
        detail = client.get("/api/studio/content/" + qid).json()
        assert detail["validation"]["valid"]
        assert not detail["completeness"]["missing"]
        payload = body(
            client,
            qid,
            status="verified",
            acknowledged_flags=True,
            reviewer_notes="Synthetic fixture; not real academic approval",
        )
        assert put(client, qid, payload).status_code == 200
        assert (
            client.post(
                "/api/studio/packages", json={"mode": "reviewed"}, headers=HEADERS
            ).status_code
            == 200
        )


def test_changed_immutable_evidence_blocks_export(workspace, inputs):
    import_candidates(workspace, inputs[1])
    app = create_app(workspace=workspace)
    source = app.state.store.source
    ref = next(iter(source.assets.values()))
    ref.write_bytes(b"corrupted synthetic fixture")
    with TestClient(app, base_url="http://localhost") as client:
        result = client.post("/api/studio/packages", json={"mode": "draft"}, headers=HEADERS)
        assert result.status_code == 409
    assert not (workspace / "packages").exists()


@pytest.mark.skipif(not ACTUAL.is_file(), reason="Real B4 candidate fixture unavailable")
def test_real_1405_integration_and_1404_protection(tmp_path):
    protected = ROOT / "data/handoff/1404/Konkur1404_Phase1/export/exchange.all.json"
    database = ROOT / "data/review-studio/1404/reviews.sqlite3"
    before = digest(protected)
    with sqlite3.connect(database.as_uri() + "?mode=ro", uri=True) as connection:
        old_rows = connection.execute("SELECT * FROM reviews ORDER BY question_id").fetchall()
    original_sha = digest(ACTUAL)
    directory = tmp_path / "actual-1405"
    metadata = {"field": "ce", "level": "msc", "year": 1405, "booklet_type": "A"}
    initialize(directory, metadata, ROOT / "data/raw/1405/exam.pdf")
    report = import_candidates(directory, ACTUAL)
    data = json.loads(ACTUAL.read_text(encoding="utf-8"))
    assert report["committed"] == len(data["candidates"]) == 106
    source = CandidateSource(directory)
    for candidate in data["candidates"]:
        record = source.records[draft_id(candidate["id"])]
        assert record["candidate_id"] == candidate["id"]
        assert record["number"] == candidate["number"]
        assert len(record["options"]) == len(candidate["options"])
        assert source.provenance_for(record)["candidate"] == candidate
    assert not app_snapshots(directory)
    assert import_candidates(directory, ACTUAL)["committed"] == 0
    assert digest(ACTUAL) == original_sha and digest(protected) == before
    with sqlite3.connect(database.as_uri() + "?mode=ro", uri=True) as connection:
        assert (
            old_rows == connection.execute("SELECT * FROM reviews ORDER BY question_id").fetchall()
        )


def app_snapshots(directory):
    with sqlite3.connect(directory / "reviews.sqlite3") as connection:
        return connection.execute("SELECT * FROM reviews").fetchall()
