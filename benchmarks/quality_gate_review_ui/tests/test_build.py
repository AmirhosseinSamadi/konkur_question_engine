import copy
import json
import sys

import pytest

from build_ui import SOURCE, label_helpers, render_html, validate_labels


def test_label_helpers_are_exact_legacy_schema_and_validation():
    from build_ui import ROOT

    old = (ROOT / "benchmarks/quality_gate_calibration/review.js").read_text("utf8")
    assert (
        label_helpers()
        == '"use strict";\n' + old[old.index("const data =") : old.index("let state=")]
    )
    assert "quality-gate-labels/1" in label_helpers()


def test_transport_decodes_once_preserving_backslashes_and_controls():
    raw = {"text": r"\frac{\rho}{\pi} \\ \sqrt{8}", "literal": "C:\\notes", "bad": "x\x0crac"}
    document = render_html(json.dumps(raw))
    encoded = document.split('<script id="dataset" type="application/json">')[1].split("</script>")[
        0
    ]
    assert json.loads(encoded) == raw


def test_html_does_not_execute_source_markup():
    raw = {"text": '</script><script>throw Error("unsafe")</script>'}
    document = render_html(json.dumps(raw))
    assert "</script><script>throw Error" not in document
    assert "connect-src 'none'" in document
    assert "script-src 'self'" in document
    assert "unsafe-eval" not in document


def test_existing_label_template_accepted_without_rewriting():
    data = json.loads((SOURCE / "review-dataset.json").read_text("utf8"))
    labels = json.loads((SOURCE / "labels.template.json").read_text("utf8"))
    original = copy.deepcopy(labels)
    assert validate_labels(data, labels) == original
    assert labels == original


def test_existing_verified_label_fields_are_compatible():
    data = json.loads((SOURCE / "review-dataset.json").read_text("utf8"))
    labels = json.loads((SOURCE / "labels.template.json").read_text("utf8"))
    labels["labels"][0].update(
        verdict="no_error_found",
        impact="none",
        reviewer="Synthetic compatibility fixture",
        notes="Synthetic test, not a real source review",
        source_checked=True,
        independent_source_judgment=True,
        verified=True,
        reviewed_at="2026-11-18T00:00:00Z",
    )
    before = copy.deepcopy(labels)
    assert validate_labels(data, labels) == before


def test_builder_refuses_to_overwrite_existing(tmp_path):
    from build_ui import build

    sentinel = tmp_path / "original.json"
    sentinel.write_text("preserve")
    with pytest.raises(FileExistsError):
        build(SOURCE, tmp_path)
    assert sentinel.read_text() == "preserve"


def test_builder_does_not_load_cloud_or_credential_clients():
    assert "google.genai" not in sys.modules
    assert "dotenv" not in sys.modules
