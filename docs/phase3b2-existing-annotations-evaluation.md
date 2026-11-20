# Phase 3B.2 — Evaluation using existing annotations

Date: 2026-11-11. Scope: evaluation only; no new extraction features, importer, answer-key processing, or academic-content edits.

## Decision

**Evaluation completed. The existing improved segmenter shows measured gains on the 32 reviewed questions, but remains unsuitable for unattended structured extraction.** This is a positive-only, user-selected sample; the scores below are not whole-exam accuracy or text accuracy. The former lack of verified references is resolved for these 32 geometries only, through the user's explicit confirmation. No candidate or answer was approved.

## Annotation provenance and audit

- Original: `C:/Users/p Lenovo/Downloads/reference.draft.json`, 43,908 bytes. SHA-256: `cdd5aa6139cc7995f4a83cb722ea37eb69f5ab0e5f33b900d084b4ce7370fe1c`.
- [Byte-identical snapshot](../data/evaluations/1405-annotations-20261111/original-annotations.json). The original file, IDs, order, coordinates, `verified: false`, and `verified_at: null` were preserved.
- Reviewer recorded in the file: **امیرحسین صمدی**; original `independent_of_ocr: true`. The user separately confirmed: “همین ۳۲ مورد را بازبینی و تأیید کرده‌ام”. [SHA-bound attestation](../data/evaluations/1405-annotations-20261111/user-attestation.json) records that confirmation without backdating or rewriting the draft metadata.
- The `number` fields are **opaque annotation identifiers A1–A32**, not printed exam question numbers. No renumbering, actual-number requirement, or number-equality matching was used.
- All 32 question rectangles and 128 option rectangles are present, finite, inside the correct PDF bounds, uniquely identified, and have distinct option positions 1–4. Coordinates use unrotated PDF points with top-left origin. All eight annotated source pages were visually inspected against overlays.
- Actual pages: **2, 6, 11, 12, 16, 20, 23, 26**. The saved declared-page list additionally includes page 3 and says `complete_selected_pages`; this does not establish exhaustive annotations. Page 3 has no annotated questions and contributes no accuracy denominator.
- **23 minor option/parent border warnings**, maximum **2.278 PDF points**. No missing/invalid boundary, material parent exclusion, or materially overlapping question annotation was found. These slight edge discrepancies remain unchanged and are disclosed because strict small-option IoU is sensitive to edges. [Full annotation audit](../data/evaluations/1405-annotations-20261111/final-results/annotation-audit.json).

Source PDF: `data/raw/1405/exam.pdf`, 27 pages. SHA-256: `1c3ef609bcf5c6c7b2a4339f78c6f3af9676ab6c8d01f97b649c8941b8511e6c`. Original PDF and source images remain immutable.

## Reproducibility and matching policy

Two genuinely different existing versions were rerun on the **same saved Phase 3A OCR summary and original PDF**, using pages 2–26 and the same existing CLI arguments. V1 uses the frozen `data/benchmarks/1405-phase3b2-20261111/baseline-code`; V2 uses the existing current segmenter. No extraction source was edited. Both `candidates.json` and `regions.json` reproduced their respective previous releases byte-for-byte. Annotation data was not passed to either segmenter. The unchanged `--expected-numbers 1-115` is original extractor configuration, not a mapping to the user's annotation IDs.

[Exact version commands, environment and timings](../data/evaluations/1405-annotations-20261111/version-replays.json): V1 4.74 seconds, V2 4.56 seconds. Both exit 0. Whole outputs contain 82 and 87 candidates respectively; these counts are not accuracy metrics.

Question matching uses source page and exact rectangle-union IoU with one-to-one maximum-cardinality, then maximum-IoU assignment. No printed numbers, statements, answer text or option labels enter the assignment cost. All candidate pages and margins count in the union, so a candidate continuing onto unrelated pages is penalized rather than clipped to truth. Saved source coordinates already determine these matches; a reading-order tie-break was unnecessary.

Detection threshold is **IoU ≥ 0.50**. Strict boundary accuracy requires **minimum per-page IoU ≥ 0.80**, retaining all 32 questions or 128 options in the denominator. Alternative admissible matches within 0.05 IoU are ambiguous and do not count as confirmed true positives. There were **zero near-tied admissible question or option pairs** in this sample. Merged/low-overlap cases remain separately reported; this does not make them correct matches.

Since the pages are only partially annotated, precision is explicitly **scoped**: a prediction is considered only if its source anchor/box center falls inside an annotated question interior or it covers at least half of one annotated question. This also brings oversized merged bands into scope. Candidates outside that scope are unassessed, never assumed false positives. No whole-page or whole-exam precision/recall is reported.

Options are first matched globally by geometry, without requiring equal option positions or equal parent IDs. Parent association is then checked against the independently spatially matched question candidate, and option position is checked separately. This avoids hiding a misplaced option merely by restricting the match to its predicted parent.

## Before/after results

| Measure | Existing V1 baseline | Existing improved V2 |
|---|---:|---:|
| Question candidates in annotated ROI scope | 22 | 25 |
| Confirmed question matches, IoU ≥ 0.50 | 11/32 | 16/32 |
| Scoped question precision | 11/22 = 50.00% | 16/25 = 64.00% |
| Question recall on annotated sample | 11/32 = 34.38% | 16/32 = 50.00% |
| Strict question boundary accuracy | 4/32 = 12.50% | 6/32 = 18.75% |
| Missing question matches at detection threshold | 21 | 16 |
| Unmatched extra question candidates in scope | 11 | 9 |
| Potential merged candidates | 8 | 5 |
| Potential split annotations under declared rule | 0 | 0 |
| Option predictions in scope | 45 | 58 |
| Confirmed option matches, IoU ≥ 0.50 | 32/128 | 45/128 |
| Scoped option precision | 32/45 = 71.11% | 45/58 = 77.59% |
| Option recall on annotated sample | 32/128 = 25.00% | 45/128 = 35.16% |
| Strict option boundary accuracy | 7/128 = 5.47% | 10/128 = 7.81% |
| Missing option matches at detection threshold | 96 | 83 |
| Unmatched extra option predictions in scope | 13 | 13 |
| Correct parent given both question and option detected | 23/23 = 100% | 35/35 = 100% |
| Correct option position given spatially detected option | 32/32 = 100% | 45/45 = 100% |
| End-to-end correct parent AND option position | **23/128 = 17.97%** | **35/128 = 27.34%** |
| Unassessed question candidates outside annotated scope | 60 | 62 |

The conditional 100% scores exclude missing detections; **35/128 end-to-end** is the relevant overall association result. A geometrically missed boundary can still contain most of the text: “missing” above means no acceptable spatial match, not necessarily no extracted characters. Gains are +14.00 percentage points in scoped question precision, +15.63 in question recall, +10.16 in option recall, and +9.38 in end-to-end association. No question match was lost; new spatial matches are annotation IDs A8, A9, A10, A12, A27. Four-option geometric coverage remains limited: 5 → 5 of 32 have all four options spatially detected.

Split rule: at least two candidates each have ≥50% of their own area inside a reference and each cover ≥10% of it. Merge rule: a candidate covers ≥50% of each of at least two reference questions. These are diagnostic rules, not guarantees that all split/merge types were detected.

[Machine-readable comparison](../data/evaluations/1405-annotations-20261111/final-results/comparison.json), [full per-question and per-option diagnostics](../data/evaluations/1405-annotations-20261111/per-question-diagnostics.json), and [ambiguous/merged cases](../data/evaluations/1405-annotations-20261111/final-results/ambiguous-and-merged-cases.json).

## Prioritized failure analysis

1. **Merged boundaries remain the first priority.** On page 11, A1 `[115.803,302.594,552.668,399.863]`, A2 `[47.167,400.188,552.993,516.651]`, and A3 `[47.818,518.278,553.644,646.452]` are swallowed by `candidate-p0011-r0014`; best IoUs are 0.204, 0.288 and 0.317. The source visibly has separate question blocks. Page 12 A5/A6 still share `candidate-p0012-r0003`; A6 is close to threshold at 0.494 but remains a merged candidate. Remaining merges also include A28/A29, A30–A32 on page 6 and A17/A18 on page 26.
2. **Incorrect continuation causes very large boundaries.** A11 on page 16 `[43.264,627.258,551.692,776.253]` overlaps `candidate-p0016-r0101`, which continues onto page 17; global IoU is 0.118 despite page-16-only IoU 0.565. A20 on page 23 `[40.661,586.919,541.283,781.458]` is included in `candidate-p0023-r0033` extending over pages 24–25; global IoU 0.109 versus 0.615 on page 23 alone. Extra-page regions remain in the evidence and score.
3. **Option detection/extent remains weak, especially mathematical and multiline layouts.** In V2, 83 options lack a match. A7, A14, A15 and A16 have acceptable question boundaries but zero option matches. For circuit question A13 on page 20 `[33.830,551.785,547.138,703.382]`, only option position 4 matches; the band also extends too far, yielding question IoU 0.419. This separates weak option geometry from boundary failure. Missing OCR labels, fragmented formulas and line attachment are plausible causes, not verified character-level diagnoses.
4. **Generous full-column bands and trailing whitespace limit exact boundaries.** Ten of the 16 detected V2 questions miss strict IoU 0.80. For example, A12's IoU is 0.799, so it is detected but fails the declared strict threshold. Reference padding should eventually be distinguished from a question-boundary proposal; figures must not be trimmed away to improve scores.
5. **Extras and annotation edge noise need targeted review.** Nine question and 13 option predictions in the annotated scope are unmatched. They are listed separately from outside-scope candidates. The 23 slight annotation-border excursions are disclosed, not silently repaired. No near-tied admissible pair was scored as verified.

Recommended next improvement: reusable next-boundary/continuation checks, followed by option marker/line association with separate RTL and LTR layout tests. Re-evaluate against these unchanged rectangles with fixed thresholds and inspect regressions on source overlays. This step made **no extraction changes**. [Prioritized machine-readable evidence with exact coordinates](../data/evaluations/1405-annotations-20261111/prioritized-failures.json).

## Per-question results

“A” means original annotation ID. Options columns give counts out of four; no printed exam number mapping is present. All source rectangles, candidate IDs, individual option positions and overlaps are in the linked diagnostics.

| Annotation ID | PDF page | V1 question match | V2 question match | V2 matched IoU | Options detected V1 → V2 | Correct parent+position V1 → V2 |
|---|---:|---|---|---:|---:|---:|
| A1 | 11 | no | no | — | 0 → 1 | 0 → 0 |
| A2 | 11 | no | no | — | 0 → 1 | 0 → 0 |
| A3 | 11 | no | no | — | 0 → 0 | 0 → 0 |
| A4 | 11 | yes | yes | 0.606 | 0 → 1 | 0 → 1 |
| A5 | 12 | no | no | — | 0 → 0 | 0 → 0 |
| A6 | 12 | no | no | — | 0 → 0 | 0 → 0 |
| A7 | 12 | yes | yes | 0.829 | 0 → 0 | 0 → 0 |
| A8 | 12 | no | yes | 0.773 | 0 → 2 | 0 → 2 |
| A9 | 12 | no | yes | 0.572 | 1 → 2 | 0 → 2 |
| A10 | 16 | no | yes | 0.809 | 0 → 2 | 0 → 2 |
| A11 | 16 | no | no | — | 0 → 1 | 0 → 0 |
| A12 | 20 | no | yes | 0.799 | 0 → 2 | 0 → 2 |
| A13 | 20 | no | no | — | 1 → 1 | 0 → 0 |
| A14 | 23 | yes | yes | 0.829 | 0 → 0 | 0 → 0 |
| A15 | 23 | yes | yes | 0.833 | 0 → 0 | 0 → 0 |
| A16 | 26 | yes | yes | 0.816 | 0 → 0 | 0 → 0 |
| A17 | 26 | no | no | — | 0 → 0 | 0 → 0 |
| A18 | 26 | no | no | — | 0 → 2 | 0 → 0 |
| A19 | 26 | no | no | — | 2 → 2 | 0 → 0 |
| A20 | 23 | no | no | — | 0 → 0 | 0 → 0 |
| A21 | 2 | yes | yes | 0.699 | 4 → 4 | 4 → 4 |
| A22 | 2 | yes | yes | 0.778 | 4 → 4 | 4 → 4 |
| A23 | 2 | yes | yes | 0.780 | 3 → 3 | 3 → 3 |
| A24 | 2 | yes | yes | 0.796 | 4 → 4 | 4 → 4 |
| A25 | 2 | yes | yes | 0.803 | 4 → 4 | 4 → 4 |
| A26 | 2 | yes | yes | 0.797 | 4 → 4 | 4 → 4 |
| A27 | 2 | no | yes | 0.758 | 3 → 3 | 0 → 3 |
| A28 | 6 | no | no | — | 0 → 0 | 0 → 0 |
| A29 | 6 | no | no | — | 2 → 2 | 0 → 0 |
| A30 | 6 | no | no | — | 0 → 0 | 0 → 0 |
| A31 | 6 | no | no | — | 0 → 0 | 0 → 0 |
| A32 | 6 | no | no | — | 0 → 0 | 0 → 0 |

## Visual evidence

[Side-by-side overlays for all eight annotated pages](../data/evaluations/1405-annotations-20261111/final-results/overlays.html). Red is the user's saved geometry, blue V1, green V2, gray unassessed candidate bands; thin boxes are options. Labels use only original annotation IDs and stable candidate region IDs. 16 full-page PNGs and 64 focused PNGs were generated from the original PDF at 144 DPI. Focus filenames use input-row indices for filenames only; annotations are not remapped.

Examples: [page 11 V1](../data/evaluations/1405-annotations-20261111/final-results/overlays/page-11-baseline.png), [page 11 V2](../data/evaluations/1405-annotations-20261111/final-results/overlays/page-11-improved.png), [page 12 V2](../data/evaluations/1405-annotations-20261111/final-results/overlays/page-12-improved.png), [page 20 V2](../data/evaluations/1405-annotations-20261111/final-results/overlays/page-20-improved.png).

## Verification and preservation

- Full existing + new regression suite: **150 passed, 0 failed, 0 errors, 3 skipped**, 80.569 seconds. The three skips require `TEST_DATABASE_URL`; **PostgreSQL integration was not rerun in this evaluation**. [JUnit results](../data/evaluations/1405-annotations-20261111/regression.xml).
- Ten new evaluation tests passed, including opaque IDs, unverified annotations, spatial assignment, ambiguity, splits/merges, wrong parent/option position, untouched inputs, scope and checksum binding.
- `ruff check .`: passed. `ruff format --check .`: passed. [Recorded commands and outputs](../data/evaluations/1405-annotations-20261111/verification.json).
- 381 existing protected files retain identical SHA-256, size and modification time; all 1404 review database rows/history across five tables are logically unchanged. Original annotation bytes and modification time are unchanged.
- All 391 entries in the previous Phase 3A immutable manifest match. Frozen V1 files and eight existing extractor source hashes match their prior delivery. Replayed candidate/region JSON and source crops match the earlier release files.
- Source trace checks pass: V1 93 and V2 94 crops, source-region references and question/option coordinates remain linked to the original PDF. All 80 overlay PNGs decode, all 32 local HTML image/link targets exist, and the result checksums pass. [Evidence](../data/evaluations/1405-annotations-20261111/verification.json).

New repository files only:

- `src/konkur/segmentation/spatial_evaluation.py`: evaluation, not extraction.
- `scripts/evaluate_spatial_annotations.py`: reproducible evaluation/overlay CLI.
- `tests/test_spatial_evaluation.py`: ten regression tests.
- This report and separate artifacts under `data/evaluations/1405-annotations-20261111/`.

## Re-run

From `D:\Test Engine`, use a fresh output directory (the evaluator refuses to overwrite an existing one):

```powershell
.\benchmarks\ocr_eval\.venv\Scripts\python.exe -X utf8 -B scripts/evaluate_spatial_annotations.py `
  --annotations data/evaluations/1405-annotations-20261111/original-annotations.json `
  --attestation data/evaluations/1405-annotations-20261111/user-attestation.json `
  --baseline data/evaluations/1405-annotations-20261111/baseline-replay/candidates.json `
  --improved data/evaluations/1405-annotations-20261111/improved-replay/candidates.json `
  --pdf data/raw/1405/exam.pdf `
  --output data/evaluations/1405-annotations-rerun-NEW
```

The existing isolated OCR-evaluation runtime supplies image libraries; no dependencies were added to production. The CLI evaluates saved candidates and generates overlays; it does not rerun OCR or import records into Review Studio.

## Limits and remaining review

These references establish **geometry and option association only**. Persian/English character accuracy, formula fidelity, figure completeness, answers, missing printed numbers and actual exam numbering are unscored. Whole-exam precision/recall, unannotated page areas and general multi-page-reference performance are unavailable. Source bands continuing past a verified single-page question can be identified as oversize, but the next unannotated question is not assumed verified.

The sample is selected, not random; no confidence interval or significance claim is made. All candidates remain review-required. No additional all-exam annotation or renumbering is required for this evaluation. Further work should address the prioritized failures and rerun this fixed sample; independent holdout review can assess whether later changes generalize.
