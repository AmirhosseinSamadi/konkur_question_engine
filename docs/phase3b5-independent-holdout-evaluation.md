# Phase 3B.5 — Independent holdout evaluation

Date: 2026-11-18. **Evaluation complete. Unattended automated pipeline integration: BLOCKED.**
Source-traced draft generation remains useful with mandatory human review. No extractor change,
threshold change, annotation correction, key extraction, import/export implementation or review-record edit was made.

## Verified references and frozen execution

The saved `annotation-workspace/holdout-annotations.json` contains **23 questions / 92 options**
on primary PDF pages **5, 8, 14, 18, 22** (5/4/5/4/5 questions). Its `number` values 1–23 are
opaque annotation IDs. They were preserved exactly and never matched to candidate question numbers.
Page4 is Reading context only; its five predictions/twenty options are excluded from scoring.

All question and option rectangles are finite, nondegenerate, inside their source pages, and
all four unique option slots occur for each question. Option bounds are contained by their
question bounds. No duplicate/materially overlapping question annotations, structural errors or
border warnings were found by the frozen audit. The five page overlays were also inspected:
the boxes distinguish complete source stems/options and include visual choices. No reference
was repaired or silently excluded. All 23 references are eligible under the registered policy.

Human verification is recorded in the original file: reviewer **امیرحسین صمدی**,
verified at `2026-11-18T07:05:23.195Z`, `verified: true`, `independent_of_ocr: true`, scope
`complete_selected_pages`. A second named source checker is not recorded. These are the
reviewer's attestations; file hashes alone cannot prove blindness or academic correctness.
The separate, unfilled attestation template was not promoted into a completed attestation.

Annotation SHA-256: `507e2f3e1fbb47fd353f25b5a660d25d0fae94f353409ba69be5d55abd357f6c`.
Source PDF SHA-256: `1c3ef609bcf5c6c7b2a4339f78c6f3af9676ab6c8d01f97b649c8941b8511e6c`.
Frozen baseline: `72dbfc3c44c16908ccea3e7d65541ebe7d44fa420bc1298c02ef4f9559083c43`. All **99** frozen files and **395** recorded input
hashes match. The recorded production executable, Python version and package inventory match
the executing environment with **zero differences**. Git commit remains unavailable because
this checkout has no Git repository; the content-addressed snapshot is the baseline identity.

The reference hash and audit were locked before extraction/scoring. Frozen modules were loaded
from `data/benchmarks/1405-phase3b5-20261111/frozen/src`, not the newer Review Studio source.
The actual extractor received only the original OCR summary, original PDF, registered page list
and a fresh output path. No annotations, question records, reference text, expected numbers or
answer keys were passed to extraction. Original OCR was reused; no OCR model was rerun.
The frozen run's `evaluation_reference` is null and every candidate remains unreviewed.

This is a **prospective within-document holdout**, not an independent examination. All pages
had prior unsupervised OCR/inference; the new verified regions were excluded from known
development references. The current evaluation did not tune on or revise these labels.

## Development versus holdout results

Matching is exactly the preregistered frozen policy: source page + rectangle-union geometry,
one-to-one maximum-cardinality then maximum-IoU assignment; detection IoU **0.50**, strict
minimum per-page boundary IoU **0.80**, ambiguity margin **0.05**. Extra predicted pages are
penalized by rectangle-union geometry. There are **zero ambiguous question/option pairs**.

| Metric | Earlier development: 32 Q / 128 options | Independent holdout: 23 Q / 92 options |
| --- | ---: | ---: |
| Question precision | 100.00% | 90.48% (19/21) |
| Question recall | 100.00% | 82.61% (19/23) |
| Strict question boundary agreement (IoU ≥0.80) | 81.25% | 73.91% (17/23) |
| Option precision | 95.31% | 95.24% (80/84) |
| Option recall | 95.31% | 86.96% (80/92) |
| Strict option boundary agreement (IoU ≥0.80) | 32.81% | 41.30% (38/92) |
| Correct question AND slot association | 95.31% | 78.26% (72/92) |
| Parent association conditional on detected question + option | 100.00% | 100.00% (72/72) |
| Correct slot conditional on detected option | 100.00% | 100.00% (80/80) |
| Four spatially correct question/slot associations | 29/32 (90.63%) | 15/23 (65.22%) |
| Four spatially correct with nonempty raw OCR | 28/32 (87.50%) | 15/23 (65.22%) |

The boundary measure called “exact” in earlier progress reports is **strict IoU≥0.80**, not
literal coordinate identity. Literal equality is **0/23**; it is separate from the registered
agreement metric. Only **2/23** questions satisfy strict question AND all four strict option
bounds. A complete academic reconstruction count remains **unavailable**; neither matching
boxes nor nonempty OCR proves fidelity of symbols, formulas, prose or diagrams.

The frozen evaluator uses annotated interiors as its scope. Here its 21 scoped candidates and
84 scoped options are exactly all predictions on the five fully annotated primary pages;
only the context-page predictions are outside scope. Thus no extra prediction from a primary
page disappears from these denominators. Whole-exam metrics remain unavailable.

This comparison uses **different samples with the same extractor/evaluator**, not a paired
before/after algorithm experiment. The holdout association rate is 17.05 percentage points
below development and question recall 17.39 points below. Strict option overlap is higher on
this sample; that is not evidence of an algorithm improvement. This small, same-document
sample does not establish accuracy on other exams.

All 23 annotated questions have single-page bounds. The Reading passage uses context from
pages4–5, but this sample does not provide a geometric accuracy test of cross-page questions.

## Missing, merged, extra and review workload

- Generated: **26** candidates / **104** option records over six processed pages.
- Evaluated primary scope: **21** candidates / **84** options.
- **4** annotated questions are unmatched at IoU0.50: **A8, A9, A10, A14**.
- **2** unmatched predicted candidates; **2** potential merges: **A8+A9** on page8 and
  **A10+A11** on page14. A11 still receives a loose match despite its merged stem; the merge
  diagnostic is retained. **0** potential splits under the registered diagnostic rule.
- **12** unmatched reference options; **4** unmatched predicted option regions. These are
  geometric errors, not proof that four new academic choices were invented.
- The **80** detected options all have the correct slot labels. Only **72** have a confirmed
  parent mapping: the other **8** belong to A9/A14 whose question boundaries do not match.
  This is a boundary/parent-mapping failure, not eight observed wrong slot numerals.
- **8/23** questions fail complete four-option association; **6/23** fail strict question
  boundary agreement. **All 23** still require content review; none was approved.

| PDF page | Questions detected | Strict question bounds | Options detected | Correct parent + slot | Four-option questions |
| --- | ---: | ---: | ---: | ---: | ---: |
| 5 | 5/5 | 5/5 | 19/20 | 19/20 | 4/5 |
| 8 | 2/4 | 2/4 | 12/16 | 8/16 | 2/4 |
| 14 | 3/5 | 2/5 | 15/20 | 11/20 | 2/5 |
| 18 | 4/4 | 4/4 | 14/16 | 14/16 | 2/4 |
| 22 | 5/5 | 4/5 | 20/20 | 20/20 | 5/5 |

## Source-linked failure analysis

All coordinates in machine diagnostics are unrotated PDF points, top-left origin. A labels
are opaque user annotation identifiers. Source overlays are red for human references and blue
for frozen predictions. These diagnoses were made **after** preserving the first scores.

- **merged-question-page8 — A8, A9.** The source has two separate stems/choice blocks. OCR p0008-r0038 starts with prose and omits the printed number; the candidate contains both stems and only the later four options.

- **merged-question-page14 — A10, A11.** The candidate contains the min-heap and hash-table stems. OCR p0014-r0009 begins the second stem without its printed number. A10's four options remain inside statement OCR; only A11's four option slots are output.

- **overextended-page-end-boundaries — A14, A23.** A14's reference ends at y765.192 but its prediction ends at y825.280 (IoU 0.4911); A23 ends at y739.492 but prediction ends at y825.280 (IoU 0.5353). Both retain all four option geometries; A14's parent mapping is unavailable at the registered threshold.

- **question-label-in-option — A3.** A3.O1 includes the printed question label in its OCR payload ('23-\nTwo different computer architectures') and a taller box containing stem-area ink; IoU 0.4133.

- **formula-option-truncated — A11.** A11.O4's predicted payload is only '۴'; the box mostly contains its marker and excludes the printed formula. IoU 0.1602.

- **diagram-contaminates-prose-option — A16.** A16.O2 absorbs state-diagram labels C, 1/0 and B. Its region stretches across the diagram and prose, producing IoU 0.1454.

- **diagram-option-partial-coverage — A17.** A17.O1's predicted region excludes the upper Software/ISA portion of the visual option (IoU 0.4690). Those labels appear in the candidate statement OCR. Other diagram choices also have non-strict extents despite passing IoU0.50.

- **unscored-content-fidelity-losses — A8, A11, A14, A15, A17, A19.** Source inspection shows formulas/circuit structure while candidate OCR contains fragmented symbols and diagram labels. A14's source contains SVM but its statement OCR omits that identifier. A19's left sizing-formula column extends beyond the predicted question box; its broader source crop remains available. No independent text/math references exist to quantify these observations.

Annotation/source inspection found no material annotation error to correct. This finding is
limited to the checks above and does not certify academic text. Future annotation corrections,
if necessary, must preserve this original first evaluation and be scored separately.

## OCR content fidelity

**CER, WER, mathematical-symbol fidelity, formula-region precision/recall and figure/table
completeness accuracy are NOT TESTED.** The saved annotations provide verified geometry only;
`transcriptions.template.json` remains empty and unverified, with zero question, option, math
or visual-region transcriptions. No trustworthy paired content references exist in this
holdout workspace. Qualitative OCR examples in `failure-taxonomy.json` are diagnostic output,
not independently verified transcription ground truth.

For example A11.O4's raw OCR is only `۴`, and A16.O2 includes diagram labels `C`, `1/0`, `B`.
A19's raw statement interleaves circuit/formula labels; A17's Software/ISA labels migrate into
the statement instead of complete visual options. Original source crops remain available;
retention of source pixels is separate from usable academic content reconstruction. OCR
confidence has not been interpreted as correctness. Generic `possible_content` hints are not
a verified formula detector and were not scored as one.

## Integrity, tests and reproducibility

Source trace validation passes: **26** source crops have matching checksums/PDF references,
all question/option spans are valid, and all candidate region IDs resolve in the preserved
OCR intermediate representation. All candidates are unreviewed and `ready_for_import: false`.
Original annotations (including timestamps), frozen code/configuration, source images/PDF,
current source and both 1404/1405 review records/history are unchanged. Detailed before/after
file hashes and logical database-table hashes are retained. No existing report or preparation
artifact was overwritten. The actual frozen extractor completed in **4.371s**,
including source crops; original OCR runtime is not included.

The frozen spatial evaluator's **10 tests passed**. Tests specifically cover opaque IDs,
unverified references, maximum assignment, unannotated scope, merges, splits, ambiguity,
wrong option positions, invalid bounds and checksum-bound attestation. No broad production
regression/PostgreSQL run was needed or claimed; no production implementation changed.

From `D:\Test Engine`, extraction and scoring were run once with these commands (captured
verbatim with environment and exit codes in `extractor.execution.json` / `evaluator.execution.json`):

```powershell
$env:PYTHONPATH = (Resolve-Path data/benchmarks/1405-phase3b5-20261111/frozen/src).Path
$env:PYTHONDONTWRITEBYTECODE = '1'
.\.venv\Scripts\python.exe -X utf8 -B -m konkur.segmentation --summary data/benchmarks/1405-phase3a-20261110/attempt-02/paddle-300/summary.json --pdf data/raw/1405/exam.pdf --pages 4,5,8,14,18,22 --output data/benchmarks/1405-phase3b5-evaluation-20261118/frozen-extraction
.\benchmarks\ocr_eval\.venv\Scripts\python.exe -X utf8 -B data/benchmarks/1405-phase3b5-20261111/frozen/scripts/evaluate_spatial_annotations.py --annotations data/benchmarks/1405-phase3b5-20261111/annotation-workspace/holdout-annotations.json --baseline data/benchmarks/1405-phase3b5-evaluation-20261118/frozen-extraction/candidates.json --pdf data/raw/1405/exam.pdf --output data/benchmarks/1405-phase3b5-evaluation-20261118/spatial-evaluation
```

The actual orchestration restored the recorded environment for `OCR_EVAL_DETECTOR`,
`OMP_NUM_THREADS`, `MKL_NUM_THREADS` (all absent), using child-process environments only.
To reproduce, use fresh output paths; the existing commands deliberately refuse overwrites.
`run_evaluation.py prepare` locks/audits inputs; `execute` invokes the frozen commands.
`analyze_results.py` and `write_report.py` produce post-score diagnostics only. None is a
segmentation feature or an extraction input. Annotation and prediction JSONs stay separate.

Evidence directory: `D:\Test Engine\data\benchmarks\1405-phase3b5-evaluation-20261118`.

- `preflight-reference-lock.json`, `annotation-audit-before-scoring.json`
- `frozen-extraction/`: actual candidates, source crops, normalized OCR, decisions and run evidence
- `spatial-evaluation/`: unchanged evaluator output, per-question matches, five page overlays,
  focused per-annotation overlays and `overlays.html`
- `development-holdout-comparison.json`, `per-page-results.json`, `per-question-diagnostics.json`
- `failure-taxonomy.json`, `text-fidelity.json`, `source-trace-validation.json`, `assessment.json`
- `preservation-before.json`, `preservation-after.json`, `evaluator-tests.xml`, final checksums

## Final assessment and priorities

Independent geometric performance **does not support unattended automated pipeline integration**
or treating extracted records as complete educational content. Two merges, four unmatched
questions, twelve unmatched option regions and unverified OCR/math/visual fidelity are
material blockers. No numeric production-readiness cutoff had been preregistered; this decision
is based on observed destructive content/boundary failures and missing content evidence.

1. Review/correct the specific source-traced drafts; preserve this frozen first result.
2. For a future development phase, prioritize merged stems and page-end extents before further
   option-slot tuning: all 80 matched slots are already correctly numbered on this holdout.
3. Address question-anchor leakage, diagram/prose interference, marker-only formulas and
   incomplete visual-choice bounds; keep original pixels and uncertainty.
4. Obtain independently checked text/math/visual references before making fidelity claims.
5. Any subsequent tuning on these examples converts this holdout into development material;
   reserve a fresh untouched split and ultimately a different exam for another generalization test.

Stop after this evaluation. No new model, UI, answer-key or integration feature was implemented.

## Per-question index

| Annotation ID | PDF page | Matched candidate | Question IoU | Correct parent + slot options |
| --- | ---: | --- | ---: | ---: |
| A1 | 5 | candidate-p0005-r0015 | 0.9492 | 4/4 |
| A2 | 5 | candidate-p0005-r0022 | 0.9562 | 4/4 |
| A3 | 5 | candidate-p0005-r0030 | 0.9298 | 3/4 |
| A4 | 5 | candidate-p0005-r0036 | 0.9519 | 4/4 |
| A5 | 5 | candidate-p0005-r0048 | 0.8426 | 4/4 |
| A6 | 8 | candidate-p0008-r0003 | 0.9778 | 4/4 |
| A7 | 8 | candidate-p0008-r0016 | 0.9701 | 4/4 |
| A8 | 8 | unmatched | — | 0/4 |
| A9 | 8 | unmatched | — | 0/4 |
| A10 | 14 | unmatched | — | 0/4 |
| A11 | 14 | candidate-p0014-r0003 | 0.6329 | 3/4 |
| A12 | 14 | candidate-p0014-r0022 | 0.9604 | 4/4 |
| A13 | 14 | candidate-p0014-r0030 | 0.9246 | 4/4 |
| A14 | 14 | unmatched | — | 0/4 |
| A15 | 18 | candidate-p0018-r0003 | 0.9417 | 4/4 |
| A16 | 18 | candidate-p0018-r0028 | 0.9331 | 3/4 |
| A17 | 18 | candidate-p0018-r0043 | 0.8858 | 3/4 |
| A18 | 18 | candidate-p0018-r0069 | 0.9167 | 4/4 |
| A19 | 22 | candidate-p0022-r0003 | 0.875 | 4/4 |
| A20 | 22 | candidate-p0022-r0036 | 0.9014 | 4/4 |
| A21 | 22 | candidate-p0022-r0041 | 0.8973 | 4/4 |
| A22 | 22 | candidate-p0022-r0046 | 0.9369 | 4/4 |
| A23 | 22 | candidate-p0022-r0051 | 0.5353 | 4/4 |
