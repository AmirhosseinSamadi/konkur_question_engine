import copy
import json
import zipfile
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from konkur.review.app import create_app
from konkur.review.contract import validate_content
from konkur.review.quality import Tables, assess_content, visual_audit
from konkur.review.schemas import SaveReview
from konkur.review.source import digest
from konkur.review.store import ReviewError
from konkur.review.visual_completion import complete_visuals

ROOT = Path(__file__).resolve().parents[1]
HANDOFF = ROOT / "data/handoff/1404/Konkur1404_Phase1"
HEADERS = {"X-Review-Studio": "1"}
REVIEWER = "AUTOMATED VISUAL FIXTURE — NOT INDEPENDENT APPROVAL"


@pytest.fixture(scope="module")
def completed(tmp_path_factory):
    app = create_app(HANDOFF, tmp_path_factory.mktemp("visual-quality") / "workspace")
    content = app.state.content
    originals = copy.deepcopy(content.source.records)
    results = complete_visuals(content, REVIEWER)
    yield app, content, originals, results
    content.store.engine.dispose()


def test_full115_audit_and_source_coverage(completed):
    _, content, _, _ = completed
    audit = visual_audit()
    assert len(audit["questions"]) == 115
    for qid, entry in audit["questions"].items():
        assert entry["id"] == qid and entry["source"]["pdf_page_one_based"] >= 2
        assert not entry["independently_verified"]
        assert (
            digest(content.source.assets[entry["source"]["question_image"]])
            == entry["source"]["question_image_sha256"]
        )
    # Metadata flags do not turn a literal program or SQL schema into a figure/table.
    for number in (40, 84, 88, 89, 109, 112):
        assert not audit["questions"][f"ce-msc-1404-{number}"]["figures"]
    assert not audit["questions"]["ce-msc-1404-109"]["tables"]


def test_existing_approved_discrepancy_and_manual_edits_are_preserved(tmp_path):
    app = create_app(HANDOFF, tmp_path / "approved-fixture")
    content = app.state.content
    qid = "ce-msc-1404-28"
    # Reproduce an approval saved before the new audit existed; no real approval.
    content.store.save(
        qid,
        SaveReview(
            revision=0,
            record=content.source.records[qid],
            status="verified",
            reviewer=REVIEWER,
            reviewer_notes="TEST prior review",
        ),
    )
    before = content.store.get(qid)
    history = content.store.audit(qid)
    content.approve(qid, before["revision"], content.token(qid))
    result = complete_visuals(content, REVIEWER)
    assert next(r for r in result if r["id"] == qid)["action"] == "preserved-approved-review"
    assert content.store.get(qid) == before and content.store.audit(qid) == history
    assert content.completeness(qid)["status"] == "content-incomplete"
    with pytest.raises(ReviewError, match="Reviewed export requires complete source content"):
        content.package("reviewed")
    content.store.engine.dispose()


def test_visual_drafts_preserve_official_values_and_are_idempotent(completed):
    _, content, originals, result = completed
    assert len([r for r in result if r["action"] == "draft-saved"]) == 26
    events = {qid: content.store.audit(qid) for qid in originals}
    history = {qid: content.history("question", qid) for qid in originals}
    repeat = complete_visuals(content, REVIEWER)
    assert all(r["action"] == "already-applied" for r in repeat)
    assert {qid: content.store.audit(qid) for qid in originals} == events
    assert {qid: content.history("question", qid) for qid in originals} == history
    for qid, old in originals.items():
        current = content.store.get(qid)
        assert current["record"]["answer"] == old["answer"]
        assert current["record"]["images"] == old["images"]
        assert current["status"] != "verified"
        if old["number"] != 85:
            for index, option in enumerate(old["options"]):
                assert current["record"]["options"][index].startswith(option)
    assert content.source.records == originals


def test_required_circuit80_all_crop_regions_and_option_plot_placement(completed):
    _, content, _, _ = completed
    row = content.project("ce-msc-1404-80")
    assert row["text"].count("{{img:0}}") == 1 and len(row["images"]) == 1
    assert assess_content(row, content.image_root)["coverage_complete"]
    row["images"] = []
    assert assess_content(row, content.image_root)["status"] == "content-incomplete"
    for qid, entry in visual_audit()["questions"].items():
        for figure in entry["figures"]:
            if figure.get("existing"):
                continue  # Q69 is tested in its own existing crop regression.
            asset = next(a for a in content.question(qid)["assets"] if a["path"] == figure["path"])
            assert asset["sha256"] == figure["asset_sha256"]
            assert asset["source_rect_pixels"] == figure["rect"]
            assert asset["source_sha256"] == figure["source_sha256"]
            assert 0 < asset["width"] <= 1200 and asset["height"] > 0
    row = content.project("ce-msc-1404-51")
    assert len(row["images"]) == 5
    assert all("{{img:" in option for option in row["options"])
    row["options"][0] = row["options"][0].replace("{{img:1}}", "")
    row["text"] += "{{img:1}}"
    assert not assess_content(row, content.image_root)["coverage_complete"]
    entry = visual_audit()["questions"]["ce-msc-1404-93"]
    assert entry["figures"][0]["source"] == "source_images/pages/page_22.png"


def test_source_tables_cells_and_formula_discrepancies_are_separate(completed):
    _, content, _, _ = completed
    total = 0
    for qid, entry in visual_audit()["questions"].items():
        row = content.project(qid)
        for table in entry["tables"]:
            value = (
                row["options"][int(table["field"][-1])]
                if table["field"].startswith("options.")
                else row["text"]
            )
            parsed = Tables().finish(value)
            assert not parsed.errors and table["rows"] in parsed.tables
            total += 1
    assert total == 9
    row = content.project("ce-msc-1404-33")
    assert assess_content(row, content.image_root)["status"] == "human-review-required"
    changed = copy.deepcopy(row)
    changed["text"] = changed["text"].replace("21.5", "99.5")
    assert not assess_content(changed, content.image_root)["coverage_complete"]
    report = validate_content([changed], content.image_root)
    assert report["valid"] and report["structurally_valid"]
    assert report["content_summary"] == {"content-incomplete": 1}
    for number in (28, 38, 43):
        assessment = content.completeness(f"ce-msc-1404-{number}")
        assert assessment["status"] == "human-review-required"
        assert assessment["human_review_required"]
        original = content.project(
            f"ce-msc-1404-{number}", content.source.records[f"ce-msc-1404-{number}"]
        )
        assert assess_content(original, content.image_root)["status"] == "content-incomplete"
    # Enlarged PDF checks ruled out these initial low-resolution suspicions.
    for number in (35, 49, 56, 75):
        qid = f"ce-msc-1404-{number}"
        assert content.store.get(qid)["record"] == content.source.records[qid]


@pytest.mark.parametrize(
    "value",
    [
        "<table><tr><td>a</td></tr>",
        "<table><tr><td>a</td></tr><tr><td>b</td><td>c</td></tr></table>",
        "<table><td>a</td></table>",
        "<table><tr><td></td></tr></table>",
        "<td>orphan cell</td>",
        "</tr>",
    ],
)
def test_malformed_tables_fail_structural_validation(completed, value):
    _, content, _, _ = completed
    row = content.project("ce-msc-1404-1") | {"text": value}
    assert not validate_content([row], content.image_root)["valid"]


def test_quality_filters_approval_guard_and_frozen_draft_package(completed):
    app, content, _, _ = completed
    with TestClient(app, base_url="http://localhost") as api:
        listing = api.get("/api/studio/questions").json()
        assert listing["total"] == 115
        assert all(item["content_status"] for item in listing["items"])
        for kind in ("visual", "table", "formula", "structured"):
            result = api.get("/api/studio/questions", params={"review_kind": kind}).json()
            assert result["items"]
            assert all(kind in item["review_kinds"] for item in result["items"])
        assert api.get("/api/studio/questions?content_status=invalid").status_code == 422
        assert (
            api.get("/api/studio/content-audit").json()["questions"].keys()
            == visual_audit()["questions"].keys()
        )
        qid = "ce-msc-1404-28"
        snapshot = content.store.get(qid)
        body = {
            key: snapshot[key]
            for key in ("revision", "record", "reviewer_notes", "acknowledged_flags")
        } | {"status": "verified", "reviewer": REVIEWER}
        body["record"] = content.source.records[qid]
        assert (
            api.put("/api/studio/questions/" + qid, json=body, headers=HEADERS).status_code == 422
        )
        result = content.package("draft")
        with zipfile.ZipFile(result["package_path"]) as archive:
            rows = json.loads(archive.read("questions.json"))
            report = json.loads(archive.read("validation.json"))
            audit = json.loads(archive.read("visual-audit.json"))
            assert len(rows) == len(audit["questions"]) == 115
            assert report["valid"] and report["structurally_valid"]
            # This disposable fresh workspace intentionally has no existing Q69 crop.
            assert report["content_summary"]["content-incomplete"] == 1
            assert any(
                w["id"] == "ce-msc-1404-69" and w.get("status") == "content-incomplete"
                for w in report["warnings"]
            )
            assert json.loads(archive.read("import-policy.json"))["publication_status"] == "draft"
            for path, checksum in json.loads(archive.read("checksums.json")).items():
                import hashlib

                assert hashlib.sha256(archive.read(path)).hexdigest() == checksum
