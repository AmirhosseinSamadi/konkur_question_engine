import pytest
from ocr_eval.metrics import score, text_errors


def reference(kind="text", text="سلام"):
    return {
        "source_sha256": "test",
        "pages": [
            {
                "page_number": 6,
                "regions": [
                    {
                        "id": "sample-reference",
                        "kind": kind,
                        "bbox_points": [0, 0, 100, 100],
                        "reference_text": text,
                        "verified": True,
                        "reviewer": "synthetic_test_fixture",
                        "verified_at": "2026-11-05T00:00:00Z",
                        "hypothesis_joiner": " ",
                    }
                ],
            }
        ],
    }


def output(text="سلام"):
    return [
        {
            "status": "completed",
            "sample": {"page_number": 6},
            "regions": [
                {"text": text, "confidence": 1.0, "reading_order": 0, "bbox_points": [0, 0, 20, 20]}
            ],
        }
    ]


def test_no_truth_means_no_accuracy_even_with_high_confidence():
    metrics = score(output(), None, "test")
    assert metrics["status"] == "not_scored"
    assert metrics["cer"] is metrics["wer"] is metrics["math_exact_match"] is None
    assert metrics["answer_cell_exact_match"] is None


@pytest.mark.parametrize("verified", [False, None, "false", "true", 1])
def test_only_explicit_boolean_verification_is_eligible(verified):
    truth = reference()
    truth["pages"][0]["regions"][0]["verified"] = verified
    assert score(output(), truth, "test")["status"] == "not_scored"


def test_character_and_word_errors_are_separate_and_preserve_variants():
    metrics = text_errors("cat dog", "cat dig")
    assert metrics["cer"] == 1 / 7
    assert metrics["wer"] == 1 / 2
    assert text_errors("۱۲", "12")["cer"] == 1
    assert text_errors("می‌رود", "میرود")["character_errors"] == 1
    assert text_errors("é", "e\u0301")["cer"] == 0


def test_zero_denominators_are_not_reported_as_perfect_accuracy():
    assert text_errors("", "anything")["cer"] is None
    assert text_errors("", "anything")["wer"] is None


def test_wrong_source_or_missing_reviewer_rejected():
    with pytest.raises(ValueError, match="checksum"):
        score(output(), reference(), "different")
    truth = reference()
    truth["pages"][0]["regions"][0]["reviewer"] = None
    with pytest.raises(ValueError, match="reviewer"):
        score(output(), truth, "test")


def test_ambiguous_answer_cells_are_not_coerced_to_one_option():
    truth = reference("answer_cell", "۲،۳")
    assert score(output("۲"), truth, "test")["answer_cell_exact_match"] == 0
    assert score(output("۲،۳"), truth, "test")["answer_cell_exact_match"] == 1
    assert (
        score(output("حذف"), reference("answer_cell", "حذف"), "test")["answer_cell_exact_match"]
        == 1
    )


def test_formula_fidelity_is_separate_from_prose_and_not_semantic_equivalence():
    metrics = score(output("x+x"), reference("math", "2x"), "test")
    assert metrics["math_exact_match"] == 0
    assert metrics["cer"] is metrics["wer"] is None


def test_bboxes_select_reference_scope_without_reordering_engine_text():
    data = output("second")
    data[0]["regions"].extend(
        [
            {"text": "first", "reading_order": 1, "bbox_points": [20, 20, 30, 30]},
            {"text": "excluded", "reading_order": 2, "bbox_points": [200, 200, 300, 300]},
        ]
    )
    metrics = score(data, reference("text", "second first"), "test")
    assert metrics["cer"] == metrics["wer"] == 0
    assert metrics["regions"][0]["hypothesis"] == "second first"


def test_duplicate_resolution_results_cannot_be_silently_mixed():
    with pytest.raises(ValueError, match="duplicate"):
        score(output() + output(), reference(), "test")
