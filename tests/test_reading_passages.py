"""Real source-derived drafts are fixtures, never independently approved ground truth."""

import copy
import json
import zipfile
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from konkur.review.app import create_app
from konkur.review.content import ContentWorkspace, events
from konkur.review.store import ReviewStore, history, reviews

ROOT = Path(__file__).resolve().parents[1]
HANDOFF = ROOT / "data/handoff/1404/Konkur1404_Phase1"
HEADERS = {"X-Review-Studio": "1"}
REVIEWER = "AUTOMATED PERSISTENCE FIXTURE — NOT INDEPENDENT APPROVAL"


@pytest.mark.parametrize("passage_number,start", [(2, 16), (3, 21)])
def test_real_reading_drafts_persist_without_question_or_review_mutation(
    tmp_path, passage_number, start
):
    app = create_app(HANDOFF, tmp_path / "workspace")
    content = app.state.content
    originals = copy.deepcopy(content.source.records)
    preceding = [content.passage(name) for name in ("1404-cloze-test", "1404-reading-passage-1")]
    text = (ROOT / f"examples/review/1404-reading-{passage_number}.draft.html").read_text(
        encoding="utf-8"
    )
    group = f"1404-reading-passage-{passage_number}"
    with TestClient(app, base_url="http://localhost") as api:
        before = {qid: api.get(f"/api/studio/questions/{qid}").json() for qid in originals}
        body = dict(revision=0, reviewer=REVIEWER, text=text, status="draft", notes="Source draft")
        saved = api.put(f"/api/studio/passages/{group}", json=body, headers=HEADERS)
        assert saved.status_code == 200 and saved.json()["status"] == "draft"
        assert (
            api.put(f"/api/studio/passages/{group}", json=body, headers=HEADERS).status_code == 409
        )
        reloaded = ContentWorkspace(ReviewStore(content.source, content.directory))
        current = reloaded.passage(group)
        assert current["status"] == "draft" and current["revision"] == 1
        assert current["members"] == list(range(start, start + 5))
        assert current["text"].encode() == text.encode()
        for number in range(start, start + 5):
            qid = f"ce-msc-1404-{number}"
            row = reloaded.project(qid)
            assert row["passage"].encode() == text.encode() and row["lang"] == "english"
            assert row["answer"] == content.answers(originals[qid]["answer"])
            assert row["options"] == originals[qid]["options"]
            assert row["explanation"] is None and row["authored"] is False
        assert current["source_images"] == [
            f"source_images/pages/page_{passage_number + offset:02}.png" for offset in (2, 3)
        ]
        for qid, old in before.items():
            new = api.get(f"/api/studio/questions/{qid}").json()
            for key in ("record", "original", "status", "revision", "flags"):
                assert new[key] == old[key]
        assert [
            content.passage(name) for name in ("1404-cloze-test", "1404-reading-passage-1")
        ] == preceding
        assert content.source.records == originals
        with content.store.engine.connect() as connection:
            assert connection.execute(select(reviews)).fetchall() == []
            assert connection.execute(select(history)).fetchall() == []
            assert len(connection.execute(select(events)).fetchall()) == 1
        reloaded.store.engine.dispose()


def test_all_reading_groups_export_exact_drafts_and_legacy_validator_survives(tmp_path):
    app = create_app(HANDOFF, tmp_path / "workspace")
    content = app.state.content
    cloze = copy.deepcopy(content.passage("1404-cloze-test"))
    with TestClient(app, base_url="http://localhost") as api:
        for number in (1, 2, 3):
            text = (ROOT / f"examples/review/1404-reading-{number}.draft.html").read_text(
                encoding="utf-8"
            )
            response = api.put(
                f"/api/studio/passages/1404-reading-passage-{number}",
                json=dict(revision=0, reviewer=REVIEWER, text=text, status="draft", notes="TEST"),
                headers=HEADERS,
            )
            assert response.status_code == 200
        package = api.post("/api/studio/packages", json={"mode": "draft"}, headers=HEADERS)
        assert package.status_code == 200, package.text
        with zipfile.ZipFile(next((content.directory / "packages").glob("*.zip"))) as archive:
            rows = json.loads(archive.read("questions.json"))
            report = json.loads(archive.read("validation.json"))
            assert report["valid"] and len(rows) == len(report["d12_requires_draft"]) == 115
            for number, start in ((1, 11), (2, 16), (3, 21)):
                text = (ROOT / f"examples/review/1404-reading-{number}.draft.html").read_text(
                    encoding="utf-8"
                )
                members = [row for row in rows if start <= row["number"] < start + 5]
                assert len(members) == 5
                assert {row["passage"].encode() for row in members} == {text.encode()}
                assert {row["lang"] for row in members} == {"english"}
            assert {row["passage"] for row in rows if 8 <= row["number"] <= 10} == {cloze["text"]}
            assert all(
                row["answer"] == content.official[f"ce-msc-1404-{row['number']}"]["answer"]
                for row in rows
            )
        assert content.passage("1404-cloze-test") == cloze
        # Run the original Phase 1 exporter/validator through its frozen API.
        legacy = list(content.source.records.values())
        assert content.source.exporter.validate(legacy, HANDOFF / "export", 115)["valid"]
