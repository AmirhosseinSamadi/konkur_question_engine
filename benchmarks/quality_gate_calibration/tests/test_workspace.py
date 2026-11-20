"""Synthetic label checks and frozen-evidence integrity; these are not human accuracy labels."""

import copy
import json

import pytest

from prepare import (
    BASE,
    CONTROL_FIELDS,
    WARNING_IDS,
    labels_template,
    make_dataset,
    overlaps,
    prepare,
    read,
    render_html,
    validate_labels,
)


@pytest.fixture
def inputs():
    return read(BASE / "evidence-ir.json"), read(BASE / "warnings.json")


@pytest.fixture
def dataset(inputs):
    return make_dataset(*inputs)


def test_balanced_actual_sample_covers_active_rules_and_questions(dataset, inputs):
    records, warnings = inputs
    assert len(records) == 30 and len(warnings["warnings"]) == 73
    assert len(WARNING_IDS) == 18 and len(CONTROL_FIELDS) == 10
    assert len(dataset["cases"]) == 28
    assert len({c["question"] for c in dataset["cases"]}) == 9
    assert {c["warning"]["rule"] for c in dataset["cases"] if c["warning"]} == {
        w["rule"] for w in warnings["warnings"]
    }


def test_controls_are_field_unflagged_without_claiming_record_correctness(dataset, inputs):
    _, warnings = inputs
    for c in dataset["cases"]:
        if c["kind"] == "unflagged_field":
            assert not any(
                w["record"] == c["record_id"] and overlaps(w["field"], c["field"])
                for w in warnings["warnings"]
            )
    assert any(c.get("other_record_warning_ids") for c in dataset["cases"])


def test_evidence_and_warning_bytes_not_reinterpreted(inputs):
    records, warnings = inputs
    original = json.dumps(inputs, sort_keys=True, ensure_ascii=False)
    dataset = make_dataset(records, warnings)
    assert json.dumps(inputs, sort_keys=True, ensure_ascii=False) == original
    for c in dataset["cases"]:
        assert c["evidence"] == next(r for r in records if r["id"] == c["record_id"])
        assert c["source"]["pdf_sha256"] and c["source"]["page"]
        assert c["source"]["bbox_points"]
        assert c["images"]
        assert c["review"] is None
    assert make_dataset(records, warnings) == make_dataset(records, warnings)


def test_template_is_empty_not_ground_truth(dataset):
    doc = labels_template(dataset)
    assert validate_labels(dataset, doc) == doc
    assert all(not v["verified"] and v["verdict"] is None for v in doc["labels"])
    assert dataset["full_dataset_precision_or_recall_allowed"] is False


def test_escape_source_text_prevents_script_and_keeps_controls(dataset):
    modified = copy.deepcopy(dataset)
    text = '</script><img src=x onerror="alert(1)">\x0c\r'
    modified["cases"][0]["evidence"]["fields"][0]["text"] = text
    html = render_html(modified)
    assert "</script><img src=x" not in html
    payload = html.split('<script id="dataset" type="application/json">')[1].split("</script>")[0]
    assert json.loads(payload)["cases"][0]["evidence"]["fields"][0]["text"] == text
    assert "connect-src 'none'" in html


@pytest.mark.parametrize("change", ["dataset", "duplicate", "missing", "schema", "history"])
def test_invalid_imports_rejected(dataset, change):
    doc = labels_template(dataset)
    if change == "dataset":
        doc["dataset_id"] = "another-run"
    elif change == "duplicate":
        doc["labels"][1] = doc["labels"][0]
    elif change == "missing":
        doc["labels"].pop()
    elif change == "schema":
        doc["schema_version"] = "unknown"
    else:
        doc["history"] = None
    with pytest.raises(ValueError):
        validate_labels(dataset, doc)


@pytest.mark.parametrize(
    "missing", ["reviewer", "notes", "reviewed_at", "source_checked", "independent_source_judgment"]
)
def test_verification_is_explicit_and_requires_evidence(dataset, missing):
    doc = labels_template(dataset)
    v = doc["labels"][0]
    v.update(
        verdict="no_error_found",
        impact="none",
        verified=True,
        reviewer="Synthetic test reviewer",
        notes="Synthetic fixture only",
        reviewed_at="2026-11-18T10:00:00+00:00",
        source_checked=True,
        independent_source_judgment=True,
    )
    v[missing] = False if missing.endswith("checked") or missing.startswith("independent") else ""
    with pytest.raises(ValueError):
        validate_labels(dataset, doc)


def test_missed_error_requires_catalog_check_and_error_id(dataset):
    doc = labels_template(dataset)
    v = doc["labels"][0]
    v.update(
        verdict="missed_error",
        impact="critical",
        verified=True,
        reviewer="Synthetic test reviewer",
        notes="Synthetic source evidence",
        reviewed_at="2026-11-18T10:00:00Z",
        source_checked=True,
        independent_source_judgment=True,
        error_id="synthetic-issue",
    )
    with pytest.raises(ValueError, match="catalog"):
        validate_labels(dataset, doc)
    v["catalog_checked"] = True
    assert validate_labels(dataset, doc) == doc
    v["error_id"] = ""
    with pytest.raises(ValueError, match="deduplication"):
        validate_labels(dataset, doc)


def test_wrong_scope_verdict_cannot_be_verified(dataset):
    doc = labels_template(dataset)
    doc["labels"][0]["verdict"] = "false_alarm"
    with pytest.raises(ValueError, match="scope"):
        validate_labels(dataset, doc)


@pytest.mark.parametrize("value", ["nonsense", "2026-11-18T10:00:00", True])
def test_invalid_verified_timestamp_rejected(dataset, value):
    doc = labels_template(dataset)
    doc["labels"][0].update(
        verdict="no_error_found",
        impact="none",
        verified=True,
        reviewer="Synthetic",
        notes="Synthetic",
        reviewed_at=value,
        source_checked=True,
        independent_source_judgment=True,
    )
    with pytest.raises(ValueError, match="time"):
        validate_labels(dataset, doc)


def test_prepare_refuses_to_overwrite_existing_workspace(tmp_path):
    sentinel = tmp_path / "keep.json"
    sentinel.write_text("original")
    with pytest.raises(FileExistsError):
        prepare(tmp_path)
    assert sentinel.read_text() == "original"
