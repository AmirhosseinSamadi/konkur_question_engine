# Phase 3B.4 — Robust option extraction and association

Date: 2026-11-11. Status: **implemented; measured development improvement; academic content still requires human review**.

## Benchmark discipline and decision

The original 32-question / 128-option annotations and their opaque sequential IDs are unchanged. The user-attested geometry is development data, as it has informed these rules. No independent geometric holdout is available in the inspected materials. Precision/recall below apply only to the annotated interiors, not the full exam or future documents. Character, formula, diagram and answer accuracy are unmeasured.

Both versions were actually rerun on the same original Phase 3A OCR summary and `data/raw/1405/exam.pdf`, pages 2–26. The frozen Phase 3B.3 baseline candidate JSON reproduces its prior release byte-for-byte and reproduces 43.75% option recall / 42.97% association. No annotation or reference transcription enters extraction. `--expected-numbers 1-115` remains diagnostic inventory only; annotation IDs are never matched by number equality.

Source PDF SHA-256: `1c3ef609bcf5c6c7b2a4339f78c6f3af9676ab6c8d01f97b649c8941b8511e6c`.
Annotation SHA-256: `cdd5aa6139cc7995f4a83cb722ea37eb69f5ab0e5f33b900d084b4ce7370fe1c`. Original draft flags and separate user-attestation remain preserved. Existing 23 minor annotation border warnings remain disclosed; thresholds are unchanged.

## Before/after results

| Measure | Phase 3B.3 | Phase 3B.4 |
|---|---:|---:|
| Scoped option precision | 86.15% | 95.31% |
| Option recall | 43.75% | 95.31% |
| Strict option boundary agreement (IoU ≥0.80) | 9.38% | 32.81% |
| Correct question AND slot association | 42.97% | 95.31% |
| Scoped question precision | 100.00% | 100.00% |
| Question recall | 100.00% | 100.00% |
| Strict question boundary agreement | 81.25% | 81.25% |
| Confirmed option matches | 56/128 | 122/128 |
| Unmatched reference option regions | 72 | 6 |
| Unmatched predicted option regions in scope (geometric FP) | 9 | 6 |
| Correct slot among geometrically matched options | 55/56 = 98.21% | 122/122 = 100% |
| Four spatially correct question/slot associations | 5/32 | 29/32 |
| Four spatially correct with nonempty raw OCR payloads | 5/32 | 28/32 |
| Question boundary regressions | — | 0 |
| Merged / split candidates under fixed diagnostic rules | 0 / 0 | 0 / 0 |

**“Four spatially correct” is an operational geometric measure, not proof that all mathematical text has been reconstructed correctly.** Verified academic completeness remains unavailable. A nonempty OCR string may omit symbols or contain recognition mistakes. All inferred slots are explicitly uncertain; no question was approved.

The unchanged evaluator uses rectangle-union IoU ≥0.50, strict per-page IoU ≥0.80, one-to-one maximum-cardinality then maximum-IoU assignment, and 0.05 ambiguity margin. Extra source pages count in the union. No near-tied admissible matches occurred in the final sample. All 106 question boundaries, source-region inventories and reference crops are identical to the baseline, beyond merely retaining the sample's scores.

There are 128 predicted option regions in evaluated scope. The other 272 option predictions are unassessed; they are not assumed correct or false. The six unmatched predicted regions are the complements of geometric matches at the fixed threshold and are not evidence of six fabricated academic choices.

[Machine benchmark](../data/benchmarks/1405-phase3b4-20261111/development-benchmark.json), [all per-question/option diagnostics](../data/benchmarks/1405-phase3b4-20261111/per-question-option-diagnostics.json), [regression/iteration ledger](../data/benchmarks/1405-phase3b4-20261111/regressions.json).

## Concrete failure evidence

All coordinates below are unrotated PDF points, top-left origin. A labels are the original annotation identifiers, never printed exam question numbers. Categories overlap; they are not artificially exclusive counts of academic errors.

- **missing OCR option markers:** Source page 11 A1 has four printed markers at x≈502–510. OCR r0015/r0016 retain prose but omit slots 1/2; page 23 A14 retains four prose rows without usable markers.

- **Persian Arabic numeral recognition:** Page 11 A3 r0033–r0035 contain conjoined numeric strings. Page 12 A7 r0031 reads ١( in the reviewed second slot; all four visible marker pairs support an uncertain spatial slot sequence without changing the raw OCR.

- **mixed RTL LTR:** Page 12 A8/A9 have Latin complexity formulas in RTL two-column choices. Page 26 A16 r0010 reads BCNF(۴است, while abbreviations are partly absent elsewhere; raw text is retained, never repaired from reference wording.

- **fragmented math superscripts subscripts:** Page 12 A6 has separate numerator, denominator and marker regions r0012–r0023. Page 6 A30 r0018–r0032 split π, coefficients and fraction pieces. Geometry groups fragments; no LaTeX or missing symbols are invented.

- **multiple choices on one line:** Page 12 A8 r0041 [239.0,645.4,286.6,665.8] and r0042 [442.3,649.0,510.7,663.4] belong to separate cells on one visual row. Page 2 A27 has four horizontal marker pairs.

- **multiline choices:** Page 11 A4 slot 3 spans r0040/r0041/r0042/r0043 from y703.7 to741.6; slot 4 continues onto r0045 at y763.4–781.9. Source coordinates and original fragments are preserved.

- **native reading order:** Page 12 A8 native OCR lists the left upper choice r0041 before the right upper choice r0042. This is incompatible with RTL slot order if consumed verbatim; the visual grid orders cells while preserving native order in provenance. No independent character-order accuracy is available.

- **option content mistaken for statement:** Before the first readable marker, the previous segmenter treated option payloads as statement text. A1 page11 r0015 [392.9,325.0,510.0,338.9] and r0016 [342.5,343.9,510.0,357.8] are concrete examples.

- **source region boundary overlap:** A2 page11 previously attached r0027 [477.8,522.7,487.0,529.4] from the next question to slot4. Page2 A23 option polygons touch the next stem; assigning by strict partition centers while retaining a raster safety margin avoids cutting marker ink.

[Machine-readable nine-category diagnosis with original region coordinates](../data/benchmarks/1405-phase3b4-20261111/failure-diagnosis.json). Actual OCR strings/coordinates are preserved in the candidates and diagnostics. The source-image inspection supports layout/marker diagnoses, not a verified transcription of unreadable formulas.

[Individual classification of all 73 baseline end-to-end failures](../data/benchmarks/1405-phase3b4-20261111/baseline-failure-classification.json) adds overlapping evidence tags for the 72 unmatched options and the one wrong slot. A geometry-extent tag is retained where recognition or reading-order causation cannot be established from the saved evidence.

## Implementation

- Added reusable `src/konkur/segmentation/options.py`. It reads existing OCR fragments and original PDF pixels inside an already segmented question. Connected ink components locate curved punctuation with an adjacent glyph. **It does not recognize that glyph's numeral or invent payload text.** Four visibly populated marker cells, consistent layout and enough OCR payload regions are required before conservative slot inference. Ambiguous grids abstain.
- Vertical, two-column and four-column grids derive slots from row/column geometry and the question stem's direction, corroborated by any surviving OCR markers. Persian, Arabic and Latin numeral evidence is preserved through the existing normalization/parser. Conflicting observed labels remain recorded alongside the inferred slot and an explicit warning.
- Fragment groups grow through nearby row geometry, joining numerator/denominator, superscript/subscript and mixed-script pieces. An explicit conflicting marker cannot grow into another slot. Lines spanning multiple cells are not split into fabricated text. Whole prose OCR bounds are retained to avoid swallowing adjacent stem ink.
- A next-question partition restricts fragment membership; a small existing raster safety margin preserves overlapping OCR glyphs. Cross-page candidates retain the previous reconstruction as a conservative fallback. Complete existing prose choices retain their associations. Question detection, number parsing and boundary generation are unchanged.
- Every inferred option keeps raw `source_fragments` (coordinates, raw text, OCR confidence and native order), `ocr_source_spans`, proposed `source_spans`, visible `marker_evidence`, immutable source-reference crops and warnings. Inference has no calibrated correctness probability. Unclaimed fragments remain in the original source inventory and explicit unassigned list.
- An image-only/empty payload stays incomplete and cannot create a complete options contract fragment. Text is escaped as before. No formula is redrawn or completed; generated candidate statements only remove fragments newly assigned as options.

Changed files: new `src/konkur/segmentation/options.py`, a small integration in `src/konkur/segmentation/evidence.py`, new `tests/test_option_recovery.py`, and this report. `engine.py`, the evaluator, CONTENT_STANDARD.md, production API/schema, approved records, receiving platform and dependency files are unchanged. No OCR framework, answer-key processing, generic importer or final exporter was added.

## Source-coordinate overlays

[Full-page before/after comparison](../data/benchmarks/1405-phase3b4-20261111/evaluation-release-03/overlays.html) includes 16 full-page and 64 focused PNGs. [Detailed option/fragment overlays](../data/benchmarks/1405-phase3b4-20261111/option-overlays.html) add 32 source crops: red reviewed option rectangles, green extracted regions, blue original OCR fragments, amber visible marker evidence. These are diagnostic annotations over original pixels; the PDF and source images are unchanged.

## Per-question association results

Counts measure correctly matched question+slot geometry, out of four.

| Original annotation ID | Source page | Before | After | Remaining unmatched slots |
|---|---:|---:|---:|---|
| A1 | 11 | 2/4 | 4/4 | — |
| A2 | 11 | 2/4 | 4/4 | — |
| A3 | 11 | 2/4 | 3/4 | 2 |
| A4 | 11 | 1/4 | 4/4 | — |
| A5 | 12 | 2/4 | 4/4 | — |
| A6 | 12 | 0/4 | 0/4 | 1, 2, 3, 4 |
| A7 | 12 | 1/4 | 3/4 | 3 |
| A8 | 12 | 2/4 | 4/4 | — |
| A9 | 12 | 2/4 | 4/4 | — |
| A10 | 16 | 2/4 | 4/4 | — |
| A11 | 16 | 1/4 | 4/4 | — |
| A12 | 20 | 2/4 | 4/4 | — |
| A13 | 20 | 2/4 | 4/4 | — |
| A14 | 23 | 0/4 | 4/4 | — |
| A15 | 23 | 0/4 | 4/4 | — |
| A16 | 26 | 0/4 | 4/4 | — |
| A17 | 26 | 0/4 | 4/4 | — |
| A18 | 26 | 2/4 | 4/4 | — |
| A19 | 26 | 2/4 | 4/4 | — |
| A20 | 23 | 0/4 | 4/4 | — |
| A21 | 2 | 4/4 | 4/4 | — |
| A22 | 2 | 4/4 | 4/4 | — |
| A23 | 2 | 3/4 | 4/4 | — |
| A24 | 2 | 4/4 | 4/4 | — |
| A25 | 2 | 4/4 | 4/4 | — |
| A26 | 2 | 4/4 | 4/4 | — |
| A27 | 2 | 3/4 | 4/4 | — |
| A28 | 6 | 0/4 | 4/4 | — |
| A29 | 6 | 2/4 | 4/4 | — |
| A30 | 6 | 1/4 | 4/4 | — |
| A31 | 6 | 0/4 | 4/4 | — |
| A32 | 6 | 1/4 | 4/4 | — |

## Regressions and remaining review

The final run loses **zero previously detected option matches**, has **zero new wrong question/slot matches** in the sample, and preserves every question boundary. The old A7 slot error is resolved through four visible marker cells; its original OCR `١(` remains in provenance with a conflict warning. Intermediate English prose/adjacent-choice regressions were fixed and remain visible in the iteration ledger.

Six reviewed regions still fail IoU ≥0.50: **A3 slot2 (page11), A6 slots1–4 (page12), A7 slot3 (page12)**. Their detected ink regions are narrower than the reviewed rectangles. They remain failures under the fixed policy; neither references nor thresholds were adjusted. These cases need targeted boundary review against the original source, particularly fractions and tiny numeric payloads.

**A28 slot1 has an empty OCR payload** even though its visible marker/source region is retained. Its image-only status and incomplete content are explicit. Of 32 sample questions, 29 have four spatially correct associations and 28 also have nonempty raw payloads; none is independently verified for complete mathematical/academic transcription.

All 106 machine candidates remain unreviewed/not ready for import. Diagram-heavy options and unannotated pages need human review; full-parent crops preserve their pixels even when option extents are partial. No whole-exam option accuracy is available. Next: targeted review of the remaining six regions, unreadable payloads and inferred marker conflicts, then an independently reviewed untouched holdout before claiming generalization.

## Tests and preservation

- Final complete suite: **179 passed, 0 failed, 0 errors, 3 skipped**, 81.921 seconds. PostgreSQL-only tests were skipped because `TEST_DATABASE_URL` was unset; no PostgreSQL integration pass is claimed. [JUnit](../data/benchmarks/1405-phase3b4-20261111/regression-release-03.xml).
- Sixteen new tests cover visual recovery, RTL/LTR and two/four-column layouts, missing evidence abstention, image-only payloads, conflicting OCR labels, math fragments, rotation, source partitions, multiline/crossing-line safety, nearby stem ink and stable complete prose associations. The focused segmentation suite has 74 passes. Existing cross-page and diagram-preservation regressions pass.
- Ruff lint and format checks pass. An existing Starlette/AnyIO deprecation warning remains unrelated to this change.
- Original annotations (bytes and time), all 1404 records/history, previous evaluation artifacts and all 391 original Phase 3A manifest entries remain unchanged. Frozen baseline is byte-reproduced. All 108 parent source crops are unchanged from Phase 3B.3.
- Source/fragment coordinates, raw text/confidence, crop checksums/dimensions, option references and all 112 diagnostic PNGs were checked. [Verification evidence](../data/benchmarks/1405-phase3b4-20261111/verification.json).

## Reproduction

From `D:\Test Engine`, always choose fresh output paths. Actual commands and timings are in `baseline-command.json` and `release-03-command.json`; extraction took approximately 7.87s baseline and 14.03s improved on this machine.

```powershell
.\.venv\Scripts\python.exe -X utf8 -B -m konkur.segmentation `
  --summary data/benchmarks/1405-phase3a-20261110/attempt-02/paddle-300/summary.json `
  --pdf data/raw/1405/exam.pdf --pages 2-26 --expected-numbers 1-115 `
  --output data/benchmarks/1405-phase3b4-NEW

# Frozen Phase 3B.3, in a separate process environment
$env:PYTHONPATH = (Resolve-Path data/benchmarks/1405-phase3b4-20261111/baseline-code).Path
.\.venv\Scripts\python.exe -X utf8 -B -m konkur.segmentation `
  --summary data/benchmarks/1405-phase3a-20261110/attempt-02/paddle-300/summary.json `
  --pdf data/raw/1405/exam.pdf --pages 2-26 --expected-numbers 1-115 `
  --output data/benchmarks/1405-phase3b4-baseline-NEW
Remove-Item Env:PYTHONPATH

.\benchmarks\ocr_eval\.venv\Scripts\python.exe -X utf8 -B scripts/evaluate_spatial_annotations.py `
  --annotations data/evaluations/1405-annotations-20261111/original-annotations.json `
  --attestation data/evaluations/1405-annotations-20261111/user-attestation.json `
  --baseline data/benchmarks/1405-phase3b4-20261111/baseline/candidates.json `
  --improved data/benchmarks/1405-phase3b4-20261111/release-03/candidates.json `
  --pdf data/raw/1405/exam.pdf `
  --output data/benchmarks/1405-phase3b4-evaluation-NEW
```

Stopped after Phase 3B.4. No canonical approvals, answer-key extraction, Review Studio importer or final export.
