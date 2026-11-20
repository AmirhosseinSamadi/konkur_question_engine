# OCR question segmentation diagnostics

All candidates are unreviewed. This directory contains intermediate artifacts.

Normalized regions: 1745. Candidates: 87. Four-option candidates: 13.

Accuracy evaluation: **not_scored**. Independent matches: 0.

Source crops are reference evidence; they can include other questions. They are not contract content images. Possible equations, circuits, tables and diagrams remain in source pixels. Missing option labels and numbers are never filled from sequence or expected counts. Plain OCR is HTML-escaped in contract_fragment; missing options remain null there. No LaTeX, official answer, verified passage or asset placeholder is manufactured.

## Coverage

```json
{
  "candidate_count": 87,
  "numbered_candidates": 60,
  "unique_observed_numbers": [
    1,
    2,
    3,
    4,
    5,
    6,
    7,
    8,
    9,
    10,
    11,
    12,
    13,
    14,
    15,
    16,
    17,
    18,
    19,
    20,
    21,
    22,
    23,
    24,
    25,
    33,
    67,
    83,
    89,
    90,
    94,
    98,
    99,
    103,
    108
  ],
  "unnumbered_candidates": 27,
  "missing_expected_numbers": [
    26,
    27,
    28,
    29,
    30,
    31,
    32,
    34,
    35,
    36,
    37,
    38,
    39,
    40,
    41,
    42,
    43,
    44,
    45,
    46,
    47,
    48,
    49,
    50,
    51,
    52,
    53,
    54,
    55,
    56,
    57,
    58,
    59,
    60,
    61,
    62,
    63,
    64,
    65,
    66,
    68,
    69,
    70,
    71,
    72,
    73,
    74,
    75,
    76,
    77,
    78,
    79,
    80,
    81,
    82,
    84,
    85,
    86,
    87,
    88,
    91,
    92,
    93,
    95,
    96,
    97,
    100,
    101,
    102,
    104,
    105,
    106,
    107,
    109,
    110,
    111,
    112,
    113,
    114,
    115
  ],
  "out_of_expected_range": [],
  "duplicate_observed_numbers": {
    "1": 3,
    "2": 4,
    "3": 10,
    "6": 3,
    "8": 5,
    "9": 5,
    "19": 2
  },
  "four_option_candidates": 13,
  "four_option_coverage": 0.14942528735632185,
  "content_status_counts": {
    "human-review-required": 13,
    "content-incomplete": 74
  },
  "human_review_required": 87,
  "autoapproved_count": 0,
  "region_assignment_counts": {
    "outside_selected_scope": 294,
    "repeated_margin": 140,
    "unassigned": 24,
    "section_heading": 6,
    "question": 1215,
    "shared_context": 66
  },
  "source_traceability_coverage": 1.0,
  "meaning": "Machine coverage only; OCR numbers can be truncated/wrong. No accuracy claim.",
  "candidates_with_native_order_changed": 36,
  "reading_order_error_count": null,
  "failed_ocr_pages": []
}
```

## Warning counts

```json
{
  "answer_key_not_processed": 87,
  "source_visuals_and_reading_order_require_review": 87,
  "duplicate_observed_number": 32,
  "uncertain_ocr_or_possible_math_visual_content": 72,
  "missing_options": 74,
  "unassigned_text_or_visual_labels": 30,
  "option_label_missing_punctuation": 22,
  "statement_missing_or_shared_context_required": 3,
  "weak_question_boundary": 60,
  "heuristic_boundary_requires_review": 27,
  "question_number_unreadable": 27,
  "possible_split_or_section_heading": 6,
  "number_sequence_discontinuity": 30,
  "possible_merged_questions_across_pages": 2,
  "cross_page_continuation_or_missing_boundary": 6,
  "duplicate_option_labels_possible_merged_questions": 6
}
```

## Candidates

| Candidate | Number | Pages | Options | Status |
|---|---|---|---|---|
| candidate-p0002-r0014 | 1 | [2] | [1, 2, 3, 4] | human-review-required |
| candidate-p0002-r0021 | 2 | [2] | [1, 2, 3, 4] | human-review-required |
| candidate-p0002-r0027 | 3 | [2] | [1, 2, 3] | content-incomplete |
| candidate-p0002-r0035 | 4 | [2] | [1, 2, 3, 4] | human-review-required |
| candidate-p0002-r0043 | 5 | [2] | [1, 2, 3, 4] | human-review-required |
| candidate-p0002-r0051 | 6 | [2] | [1, 2, 3, 4] | human-review-required |
| candidate-p0002-r0059 | 7 | [2] | [1, 2, 3] | content-incomplete |
| candidate-p0002-r0076 | 8 | [2] | [1, 2, 3] | content-incomplete |
| candidate-p0002-r0081 | 9 | [2] | [1, 2] | content-incomplete |
| candidate-p0002-r0086 | 10 | [2] | [1, 3, 4] | content-incomplete |
| candidate-p0003-r0020 | 11 | [3] | [1, 2, 3, 4] | human-review-required |
| candidate-p0003-r0026 | 12 | [3] | [1, 2, 3] | content-incomplete |
| candidate-p0003-r0032 | 13 | [3] | [1, 2, 3, 4] | human-review-required |
| candidate-p0003-r0038 | 14 | [3] | [1, 2, 3, 4] | human-review-required |
| candidate-p0003-r0044 | 15 | [3] | [1, 2, 3, 4] | human-review-required |
| candidate-p0004-r0015 | 16 | [4] | [1, 2, 3, 4] | human-review-required |
| candidate-p0004-r0021 | 17 | [4] | [1, 2, 3, 4] | human-review-required |
| candidate-p0004-r0029 | 18 | [4] | [1, 3, 4] | content-incomplete |
| candidate-p0004-r0035 | 19 | [4] | [1, 3, 4] | content-incomplete |
| candidate-p0004-r0044 | 20 | [4] | [1, 2, 3] | content-incomplete |
| candidate-p0005-r0015 | 21 | [5] | [1, 2, 3] | content-incomplete |
| candidate-p0005-r0022 | 22 | [5] | [1, 2, 3, 4] | human-review-required |
| candidate-p0005-r0030 | 23 | [5] | [1, 3] | content-incomplete |
| candidate-p0005-r0036 | 24 | [5] | [1, 2, 4] | content-incomplete |
| candidate-p0005-r0048 | 25 | [5] | [1, 2, 3, 4] | human-review-required |
| candidate-p0006-r0003 | None | [6] | [] | content-incomplete |
| candidate-p0006-r0004 | 6 | [6] | [3, 4] | content-incomplete |
| candidate-p0006-r0016 | None | [6, 7] | [1, 3, 3, 4, 4, 4] | content-incomplete |
| candidate-p0007-r0020 | None | [7] | [] | content-incomplete |
| candidate-p0007-r0026 | 33 | [7] | [] | content-incomplete |
| candidate-p0007-r0031 | 3 | [7] | [3, 4] | content-incomplete |
| candidate-p0008-r0003 | 3 | [8] | [4] | content-incomplete |
| candidate-p0008-r0016 | 3 | [8] | [4] | content-incomplete |
| candidate-p0008-r0023 | 3 | [8] | [] | content-incomplete |
| candidate-p0009-r0003 | 9 | [9] | [4] | content-incomplete |
| candidate-p0009-r0022 | 2 | [9] | [3, 4] | content-incomplete |
| candidate-p0009-r0059 | 3 | [9] | [] | content-incomplete |
| candidate-p0010-r0003 | None | [10] | [3, 4, 4] | content-incomplete |
| candidate-p0010-r0031 | None | [10] | [3, 4] | content-incomplete |
| candidate-p0011-r0003 | 8 | [11] | [1, 4] | content-incomplete |
| candidate-p0011-r0014 | None | [11] | [3, 3, 4, 4, 4] | content-incomplete |
| candidate-p0011-r0037 | 2 | [11] | [3, 4] | content-incomplete |
| candidate-p0012-r0003 | 3 | [12] | [4, 4] | content-incomplete |
| candidate-p0012-r0026 | None | [12] | [1, 4] | content-incomplete |
| candidate-p0012-r0038 | None | [12] | [3, 4] | content-incomplete |
| candidate-p0012-r0045 | None | [12] | [3, 4] | content-incomplete |
| candidate-p0013-r0003 | None | [13] | [3, 4] | content-incomplete |
| candidate-p0013-r0008 | None | [13] | [3, 4] | content-incomplete |
| candidate-p0013-r0016 | None | [13] | [3, 4] | content-incomplete |
| candidate-p0013-r0022 | None | [13] | [2, 3, 3, 4] | content-incomplete |
| candidate-p0013-r0038 | 3 | [13, 14] | [3] | content-incomplete |
| candidate-p0014-r0022 | 6 | [14] | [] | content-incomplete |
| candidate-p0014-r0030 | 67 | [14] | [] | content-incomplete |
| candidate-p0015-r0003 | 9 | [15] | [] | content-incomplete |
| candidate-p0015-r0009 | None | [15] | [] | content-incomplete |
| candidate-p0015-r0019 | None | [15] | [4] | content-incomplete |
| candidate-p0015-r0025 | 3 | [15] | [1] | content-incomplete |
| candidate-p0015-r0033 | None | [15] | [2, 3, 4] | content-incomplete |
| candidate-p0015-r0039 | None | [15] | [3, 4] | content-incomplete |
| candidate-p0016-r0004 | None | [16] | [3, 4] | content-incomplete |
| candidate-p0016-r0095 | None | [16] | [3, 4] | content-incomplete |
| candidate-p0016-r0101 | None | [16, 17] | [3, 4, 4] | content-incomplete |
| candidate-p0018-r0003 | None | [18] | [3, 4] | content-incomplete |
| candidate-p0018-r0028 | 8 | [18] | [] | content-incomplete |
| candidate-p0018-r0043 | 83 | [18] | [3, 4] | content-incomplete |
| candidate-p0018-r0069 | None | [18] | [2, 3, 4] | content-incomplete |
| candidate-p0019-r0003 | 8 | [19] | [] | content-incomplete |
| candidate-p0019-r0023 | 8 | [19] | [3, 4] | content-incomplete |
| candidate-p0020-r0003 | 89 | [20] | [] | content-incomplete |
| candidate-p0020-r0042 | 90 | [20] | [3, 4] | content-incomplete |
| candidate-p0020-r0047 | None | [20] | [4] | content-incomplete |
| candidate-p0021-r0003 | None | [21] | [3, 4] | content-incomplete |
| candidate-p0021-r0021 | None | [21] | [] | content-incomplete |
| candidate-p0021-r0036 | 94 | [21, 22] | [] | content-incomplete |
| candidate-p0022-r0036 | 9 | [22] | [3, 4] | content-incomplete |
| candidate-p0022-r0041 | 9 | [22] | [] | content-incomplete |
| candidate-p0022-r0046 | 98 | [22] | [3, 4] | content-incomplete |
| candidate-p0022-r0051 | 99 | [22, 23] | [] | content-incomplete |
| candidate-p0023-r0017 | 1 | [23] | [] | content-incomplete |
| candidate-p0023-r0026 | 2 | [23] | [] | content-incomplete |
| candidate-p0023-r0033 | 103 | [23, 24, 25] | [] | content-incomplete |
| candidate-p0025-r0018 | 108 | [25] | [4] | content-incomplete |
| candidate-p0025-r0025 | 19 | [25] | [1, 3] | content-incomplete |
| candidate-p0025-r0037 | None | [25] | [3, 4] | content-incomplete |
| candidate-p0026-r0003 | 1 | [26] | [] | content-incomplete |
| candidate-p0026-r0012 | 3 | [26] | [3, 4] | content-incomplete |
| candidate-p0026-r0024 | None | [26] | [2, 4] | content-incomplete |

See candidates.json for text, decisions, source references and shared context. regions.json retains every input region, including margins and unassigned content.
