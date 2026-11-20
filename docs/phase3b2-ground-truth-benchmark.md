# Phase 3B.2: ground-truth audit and segmentation comparison

Date: 2026-11-11 (Asia/Tehran). **Acceptance: BLOCKED.** Reusable segmentation defects were corrected and paired regression checks pass. Measurable real-exam question-detection and option-association improvement has **not** been established: independently verified geometric references remain unavailable. Candidate counts and native OCR confidence are not accuracy metrics.

## Evaluation material audit

Read the existing 1404 Review Studio database in read-only mode. Three current attributed human content approvals were found: **Q26 revision3, Q27 revision1, Q28 revision4**, reviewer **امیرحسین صمدی**, dated 2026-11-08. Approval revision/token checks match current content. Q28's reviewer correction is retained. The dataset records snapshots, reviewer notes, effective approvals and source PDF/page/image hashes.

Stored `verified` records Q1, Q69 and Q79 have reviewer names explicitly disclaiming independent verification. They were excluded from the independent-content set. Drafts, source-compared assistant work and machine outputs were not promoted to references. Stored reviewer attribution is the available audit evidence; it does not independently authenticate identity beyond that trail.

[Verified evaluation inventory](../data/benchmarks/1405-phase3b2-20261111/verified-evaluation-set.json) contains these **3 content-only references**, **0 verified segmentation boundary references**, and **0 verified1405 references**. They are separated from both extractors. Their text/options are reviewed content, not independently annotated bboxes, complete-page coverage or reading order. No matching1404 OCR result exists in the input corpus. Consequently they cannot provide the requested geometric segmentation metrics. No official answer data is fed into the extractor.

## Source-only annotation workflow

An unverified blind annotation tool and samples are ready:

- [1405 source pages](../data/benchmarks/1405-phase3b2-20261111/annotation-1405-final/index.html):2,3,6,11,12,16,20,23,26.
- [1404 source pages](../data/benchmarks/1405-phase3b2-20261111/annotation-1404/index.html):6,7, containing the attributed approved content.
- [Independent-review instructions](segmentation-reference-annotation.md).

The tool shows only original page pixels and transforms, not predictions or supplied answer text. Reviewers draw complete question and option spans, save/resume drafts, and explicitly attest independence/exhaustive coverage only after checking. Missing page/question/option coverage and options outside their question block verification. Generated references start empty and `verified:false`; no person or accuracy score is fabricated. Test-only browser drafts remain unverified. The sample covers English/Persian, RTL/LTR, horizontal and two-column options, math, state-table/diagram/circuit content, code, multiline options and cross-page source material. No verified real two-column question layout was found; synthetic fixtures cover that case. This is a development sample, not a held-out random evaluation set.

## Paired benchmark on exactly the same inputs

Before changing production source, froze the entire B.1 segmentation package under [baseline-code](../data/benchmarks/1405-phase3b2-20261111/baseline-code). The frozen CLI was executed again using `PYTHONPATH` pointing to that copy. Its candidates are **byte-for-byte identical** to the original B.1 release; checksums are in [baseline-reproduction.json](../data/benchmarks/1405-phase3b2-20261111/baseline-reproduction.json). Improved CLI uses the same PDF hash, OCR summary/page results/sample images, pages2–26, and diagnostic expected range1–115. `regions.json` is byte-identical between runs. Neither version reads evaluation records while segmenting.

PDF SHA-256: `1c3ef609bcf5c6c7b2a4339f78c6f3af9676ab6c8d01f97b649c8941b8511e6c`. No OCR model was changed or rerun. No number or option was filled from the expected inventory.

| Machine coverage measure | B.1 unchanged | B.2 |
|---|---:|---:|
| Candidate proposals | 82 | 87 |
| Numbered proposals | 60 | 60 |
| Unnumbered proposals | 22 | 27 |
| Four observed nonempty options | 14 | 13 |
| Human-review items | 82 | 87 |
| Traceability coverage | 1.0 | 1.0 |
| Unique observed numbers |35|35|
| Missing expected labels |80|80|
| Reference PNG crops |93|94|
| Native-order changes |32|36|
| Question-number precision / recall |unavailable|unavailable|
| Boundary accuracy |unavailable|unavailable|
| Correct option association |unavailable|unavailable|
| Reading-order error rate |unavailable|unavailable|
| Independently verified geometric matches |not evaluated|not evaluated|

Four-option coverage is **17.07% → 14.94%** of machine candidates. This decrease is reported explicitly. One baseline apparent four-option candidate merged text/options across questions on page15; source review exposed why a higher count did not establish correctness. Changes can also introduce false splits or option detections. Without independent references, net quality/regression rates are unknown. Review queue size increased; no person-hour estimate is invented.

Duplicate observed labels remain `{'1': 3, '2': 4, '3': 10, '6': 3, '8': 5, '9': 5, '19': 2}`. All87 improved candidates are unreviewed. Full missing-label lists and accuracy-null fields are in [comparison.json](../data/benchmarks/1405-phase3b2-20261111/comparison.json). [Per-question before/after diagnostics](../data/benchmarks/1405-phase3b2-20261111/per-question-diagnostics.json) preserve both versions' pages, spans, warnings, option associations and crops. New/removed candidates are represented explicitly rather than matched by array order or guessed question number.

## Diagnosed failure taxonomy

The following are assistant code/source observations, **not independently verified reference annotations**. Exact raw text, region IDs, PDF coordinates, result/sample hashes and source links for all eight categories are in [failure-taxonomy.json](../data/benchmarks/1405-phase3b2-20261111/failure-taxonomy.json).

| Category | Concrete source example (unrotated PDF points) | Outcome |
|---|---|---|
| OCR text recognition |page6 `p0006-r0004`, bbox237.4,117.4,540.7,141.4 | Leading printed question digit and math lost; no speculative repair |
| Reading order |page12 `p0012-r0043`234.2,666.2,285.6,684 and r0044 440.4,665.5,512.4,684 | v1 emitted left-hand observed4 before right-hand3; v2 uses corroborated labels for RTL math-row order |
| Column detection |page20 r0007 325.7,105.8,510.7,121.2 and r0012 130.8,138.2,218.4,155.8 | Mixed diagram/prose zones still uncertain; spanning-heading/gutter fix tested on synthetic question columns |
| Question numbering |page25 r0025 | Truncated prefix observed19 retained with sequence warnings; expected109 not inserted |
| Boundary segmentation |page15 r0025 267.1,405.4,539.5,421.9 and r0033 55.9,563.8,539.0,579.8 | Earlier candidate had later question options; new boundary proposal remains unverified |
| Option markers |page10 r0030 193.7,569.3,510.7,585.8 | Observed compact Persian4 prefix recognized with warning, without inventing1/2 |
| Option association |page11 r0017 301.4,363.1,510,378.7 and r0018 223.2,384.2,510,397.7 | Compact4 previously appended to a3 block; now retained separately, parent boundaries still require review |
| Non-text interference |page20 formula/diagram labels and page10 footer r0041 | Figure semantics remain unresolved; spatial neighbors of repeated margin rows are retained separately |

## Reusable changes

1. Section/context headings are processed as flow bands, allowing real prose gutters below spanning headings; x/y lane boundaries also bound reference crops.
2. Explicit/corroborated option positions establish row direction for mathematical text. Original characters and native order remain available.
3. Observed compact Persian prefixes and bare math suffix markers require corroborating labels; uncertain cases retain warnings. Missing labels are never reconstructed.
4. Separate label/text fragments and multiline continuations use spatial adjacency/expanded option bounds. Question-label regions cannot become option text.
5. Nonpositive question labels are rejected; short Cloze rows can use explicit option evidence. Expected numbers never affect detection.
6. Repeated-margin baseline neighbors account for variable logo OCR while retaining every source region. Possible merge/split warnings are additive; diagrams/formulas stay in immutable page references and padded crops.

Changed implementation: `src/konkur/segmentation/engine.py`, `evidence.py`, `evaluation.py`, `__main__.py`; added `annotate.py`, `annotation.html`, `tests/test_segmentation_improvements.py`, and documentation. No generic importer/exporter or answer-key extraction was added. `CONTENT_STANDARD.md`, Review Studio interfaces and receiving platform were untouched.

## Tests and evidence

- Full existing+new suite: **140 passed,3 skipped,0 failed,0 errors**. This includes35 segmentation tests (14 added in this phase). PostgreSQL-only checks skipped; no PostgreSQL integration pass claimed.
- Ruff check/format:PASS,74 Python files formatted.
- Paired developer-known synthetic cases: **1/11 baseline → 11/11 improved**. These reproduce label-fragment, RTL math, heading/column, crop-band and number defects. They are not independent exam ground truth or an accuracy benchmark. [Paired fixtures](../data/benchmarks/1405-phase3b2-20261111/paired-synthetic-final.json).
- Real browser: desktop1280×1000/mobile390×844, draft draw/export/resume, source-page navigation and no mobile overflow passed. No verified reference was created. [Evidence](../data/benchmarks/1405-phase3b2-20261111/browser/results.json), [desktop](../data/benchmarks/1405-phase3b2-20261111/browser/annotation-desktop.png), [mobile](../data/benchmarks/1405-phase3b2-20261111/browser/annotation-mobile.png).
- Every one of1,745 raw regions is accounted for; both versions' crop checksums/dimensions and all391 frozen Phase3A artifacts remain intact. Original PDF and source images remain unchanged. 1404 records, human corrections, official answers, flags and audit history match the pre-run logical snapshot.

[Verification and preservation](../data/benchmarks/1405-phase3b2-20261111/verification.json). Source coordinates/crops from B.1 remain preserved alongside new outputs; no previous run was overwritten.

## Reproduction and deliverables

```powershell
cd "D:\Test Engine"
# Baseline: use frozen source, fresh output.
$env:PYTHONPATH = 'D:\Test Engine\data\benchmarks\1405-phase3b2-20261111\baseline-code'
.\.venv\Scripts\python.exe -X utf8 -B -m konkur.segmentation `
  --summary data/benchmarks/1405-phase3a-20261110/attempt-02/paddle-300/summary.json `
  --pdf data/raw/1405/exam.pdf --pages 2-26 --expected-numbers 1-115 `
  --output data/benchmarks/1405-baseline-NEW
Remove-Item Env:PYTHONPATH
# Improved: same fixed inputs, current implementation.
.\.venv\Scripts\python.exe -X utf8 -B -m konkur.segmentation `
  --summary data/benchmarks/1405-phase3a-20261110/attempt-02/paddle-300/summary.json `
  --pdf data/raw/1405/exam.pdf --pages 2-26 --expected-numbers 1-115 `
  --output data/benchmarks/1405-improved-NEW
```

[New1405 candidates and source traces](../data/benchmarks/1405-phase3b2-20261111/release/candidates.json), [machine diagnostics](../data/benchmarks/1405-phase3b2-20261111/release/diagnostics.json), [unscored evaluation](../data/benchmarks/1405-phase3b2-20261111/release/evaluation.json), [review queue](../data/benchmarks/1405-phase3b2-20261111/release/review-queue.json), [run metadata](../data/benchmarks/1405-phase3b2-20261111/release/run.json).

**Acceptance remains BLOCKED.** Observed implementation defects have regression fixes, but trustworthy before/after question precision, recall, boundaries and option association cannot yet be demonstrated. Complete independent source annotation, then run both frozen and improved implementations against the same verified scope; retain a separate held-out sample before tuning further. No claim of real-exam accuracy improvement is made.
