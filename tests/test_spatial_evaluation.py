"""Evaluation-only tests with opaque annotation IDs and known synthetic rectangles."""

import copy

import pytest

from konkur.segmentation.spatial_evaluation import (
    audit_annotations,
    evaluate_spatial,
    maximum_assignment,
)


def span(y0=10, y1=110, page=1, x0=10, x1=110):
    return {"page": page, "bbox_points": [x0, y0, x1, y1]}


def annotation(identifier="sequential-500", box=None):
    return {
        "number": identifier,
        "spans": [box or span()],
        "options": [{"position": 1, "spans": [span(50, 70)]}],
    }


def candidate(identifier="candidate-original", box=None, number=999):
    box = box or span()
    return {
        "id": identifier,
        "number": number,
        "source_spans": [box],
        "source_regions": [{"id": "start", "page": box["page"], "bbox_points": box["bbox_points"]}],
        "options": [{"position": 1, "text": "synthetic option", "source_spans": [span(50, 70)]}],
    }


def audit(rows, verified=True):
    reference = {
        "source_sha256": "pdf",
        "verified": False,
        "independent_of_ocr": True,
        "reviewer": "synthetic author",
        "pages": [1, 2],
        "questions": rows,
    }
    evidence = (
        {"reviewed": True, "independent_of_ocr": True, "annotation_sha256": "original-bytes"}
        if verified
        else None
    )
    return audit_annotations(
        reference, {1: [0, 0, 600, 800], 2: [0, 0, 600, 800]}, "pdf", "original-bytes", evidence
    )


def test_id_and_printed_number_have_no_matching_effect():
    rows = [annotation()]
    predictions = {"candidates": [candidate(number=-999)]}
    saved = copy.deepcopy((rows, predictions))
    result = evaluate_spatial(predictions, audit(rows))
    assert result["metrics"]["question_detection_recall_annotated"] == 1
    assert result["question_diagnostics"][0]["annotation_id"] == "sequential-500"
    assert (rows, predictions) == saved
    predictions["candidates"][0]["number"] = None
    rows[0]["number"] = "unrelated-id"
    assert evaluate_spatial(predictions, audit(rows))["metrics"] == result["metrics"]


def test_unverified_draft_never_produces_accuracy_scores():
    result = evaluate_spatial({"candidates": [candidate()]}, audit([annotation()], verified=False))
    assert all(value is None for value in result["metrics"].values())
    assert result["question_diagnostics"][0]["match"]["iou"] == 1


def test_maximum_assignment_not_greedy_and_allows_abstention():
    assert set(maximum_assignment([[0.9, 0.8], [0.85, 0.0]])) == {(0, 1), (1, 0)}
    assert maximum_assignment([[]]) == []
    assert maximum_assignment([[0.49]]) == []


def test_unannotated_area_predictions_are_not_false_positives():
    far = candidate("outside", span(300, 400))
    result = evaluate_spatial({"candidates": [candidate(), far]}, audit([annotation()]))
    assert result["counts"]["predictions_outside_scope_not_errors"] == 1
    assert result["metrics"]["question_detection_precision_scoped"] == 1
    assert result["metrics"]["whole_exam_precision"] is None


def test_merge_and_wrong_parent_are_separate_from_option_detection():
    a = annotation("first", span(10, 110))
    b = annotation("second", span(120, 220))
    b["options"][0]["spans"] = [span(160, 180)]
    merged = candidate("merged", span(10, 220))
    merged["options"].append(
        {"position": 1, "text": "second option", "source_spans": [span(160, 180)]}
    )
    result = evaluate_spatial({"candidates": [merged]}, audit([a, b]))
    assert result["counts"]["potential_merge_candidates"] == 1
    assert result["metrics"]["question_detection_recall_annotated"] == 0
    assert result["metrics"]["option_detection_recall_annotated"] == 1
    assert result["metrics"]["end_to_end_correct_parent_and_position"] == 0


def test_splits_and_ambiguous_ties_not_assumed_correct():
    predictions = {
        "candidates": [candidate("top", span(10, 60)), candidate("bottom", span(60, 110))]
    }
    result = evaluate_spatial(predictions, audit([annotation()]))
    assert result["counts"]["potential_split_annotations"] == 1
    assert result["counts"]["ambiguous_question_pairs"] == 1
    assert result["metrics"]["question_detection_recall_annotated"] == 0


def test_option_geometry_matching_does_not_hide_wrong_position():
    prediction = candidate()
    prediction["options"][0]["position"] = 4
    result = evaluate_spatial({"candidates": [prediction]}, audit([annotation()]))
    assert result["metrics"]["option_detection_recall_annotated"] == 1
    assert result["metrics"]["option_label_accuracy_given_detected"] == 0
    assert result["metrics"]["end_to_end_correct_parent_and_position"] == 0


def test_saved_geometry_errors_and_minor_borders_are_explicit():
    a = annotation()
    a["options"][0]["spans"] = [span(100, 112)]
    checked = audit([a])
    assert checked["rows"][0]["warnings"][1]["severity"] == "minor_border"
    assert checked["valid_questions"][0]["spans"] == [span()]
    a["options"][0]["spans"] = [span(100, 130)]
    checked = audit([a])
    assert not checked["valid_questions"]
    assert "question_boundary_materially_excludes_option" in checked["rows"][0]["errors"]


def test_invalid_and_duplicate_annotations_not_repaired():
    a = annotation()
    a["spans"] = []
    checked = audit([a])
    assert checked["rows"][0]["errors"] == ["missing_or_invalid_question_boundary"]
    with pytest.raises(ValueError, match="unique"):
        audit([annotation(), annotation()])


def test_source_checksum_and_attestation_are_bound_to_original_bytes():
    reference = {"source_sha256": "pdf", "verified": False, "questions": [annotation()]}
    checked = audit_annotations(
        reference,
        {1: [0, 0, 600, 800]},
        "pdf",
        "exact",
        {"reviewed": True, "independent_of_ocr": True, "annotation_sha256": "different"},
    )
    assert checked["eligible_for_accuracy"] is False
    with pytest.raises(ValueError, match="checksum"):
        audit_annotations(reference, {1: [0, 0, 600, 800]}, "other", "exact")
