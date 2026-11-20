# OCR question segmentation diagnostics

All candidates are unreviewed. This directory contains intermediate artifacts.

Normalized regions: 5. Candidates: 1. Four-option candidates: 1.

Accuracy evaluation: **not_scored**. Independent matches: 0.

Source crops are reference evidence; they can include other questions. They are not contract content images. Possible equations, circuits, tables and diagrams remain in source pixels. Missing option labels and numbers are never filled from sequence or expected counts. Plain OCR is HTML-escaped in contract_fragment; missing options remain null there. No LaTeX, official answer, verified passage or asset placeholder is manufactured.

## Coverage

```json
{
  "candidate_count": 1,
  "numbered_candidates": 1,
  "unique_observed_numbers": [
    17
  ],
  "unnumbered_candidates": 0,
  "missing_expected_numbers": [],
  "out_of_expected_range": null,
  "duplicate_observed_numbers": {},
  "four_option_candidates": 1,
  "four_option_coverage": 1.0,
  "content_status_counts": {
    "human-review-required": 1
  },
  "human_review_required": 1,
  "autoapproved_count": 0,
  "region_assignment_counts": {
    "question": 5
  },
  "source_traceability_coverage": 1.0,
  "meaning": "Machine coverage only; OCR numbers can be truncated/wrong. No accuracy claim.",
  "candidates_with_native_order_changed": 0,
  "reading_order_error_count": null,
  "failed_ocr_pages": []
}
```

## Warning counts

```json
{
  "source_visuals_and_reading_order_require_review": 1,
  "answer_key_not_processed": 1
}
```

## Candidates

| Candidate | Number | Pages | Options | Status |
|---|---|---|---|---|
| candidate-p0001-p0001-r0000 | 17 | [1] | [1, 2, 3, 4] | human-review-required |

See candidates.json for text, decisions, source references and shared context. regions.json retains every input region, including margins and unassigned content.
