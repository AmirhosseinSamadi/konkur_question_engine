# Phase 3B.5 — Frozen baseline, independent holdout and content fidelity

**Completion update, 2026-11-18:** The verified 23-question / 92-option holdout has now
been evaluated with the unchanged frozen extractor. See the
[final holdout evaluation](phase3b5-independent-holdout-evaluation.md) for measured results,
overlays and the integration decision. The preparation record and original null results
below are retained as historical evidence of the preregistered split and protocol.

Date: 2026-11-11. **Status: PREPARATION COMPLETE; EVALUATION BLOCKED pending independent human annotations.** The user explicitly requested stopping before evaluating or modifying the frozen model if new labels are required. No extraction, OCR rerun, holdout scoring, model change or answer-key/import/export implementation was performed in this phase.

## Frozen implementation

Freeze ID: `72dbfc3c44c16908ccea3e7d65541ebe7d44fa420bc1298c02ef4f9559083c43`. The snapshot contains **99 files**, including current source, tests, migration/configuration files, dependency locks, the spatial evaluator and the content standard. Copies and current files match their SHA-256 manifest. Phase 3B.4 delivered source hashes match exactly. [Frozen baseline record](../data/benchmarks/1405-phase3b5-20261111/frozen-baseline.json), [file manifest](../data/benchmarks/1405-phase3b5-20261111/frozen/SHA256SUMS.json).

**Git commit: unavailable.** `git rev-parse HEAD`, repository-root lookup and status all report that `D:\Test Engine` is not a Git repository. No repository was initialized and no commit was fabricated. The actual command evidence is in [git-state.json](../data/benchmarks/1405-phase3b5-20261111/git-state.json); the content-addressed snapshot identifies this baseline instead.

Installed versions were recorded separately for production, OCR core, Paddle and MinerU environments without running OCR. Production Python: `3.12.12 (main, Oct 28 2025, 14:15:42) [MSC v.1944 64 bit (AMD64)]`; PyMuPDF `1.26.6`; FastAPI `0.121.0`; SQLAlchemy `2.0.44`. [Full dependency/runtime inventories](../data/benchmarks/1405-phase3b5-20261111/environment-versions.json) and copied lock/configuration files preserve exact versions. A private `.env` is absent; no credential values were copied.

PDF SHA-256: `1c3ef609bcf5c6c7b2a4339f78c6f3af9676ab6c8d01f97b649c8941b8511e6c`. [Input hashes](../data/benchmarks/1405-phase3b5-20261111/input-hashes.json) include the original PDF, all 391 preserved Phase 3A manifest entries, source-region metadata and original development reference/attestation. The saved extraction plan and fixed IoU thresholds are registered before first holdout evaluation.

## Reference availability

The inspected repository/benchmark references and relevant Downloads files contain **zero new verified 1405 geometric holdout references and zero verified 1405 text-transcription regions**. The 32 user-attested question geometries are development data. The remaining 1405 files are empty/unverified templates. Three attributed 1404 content approvals are previously developed content-only references, not a fresh geometric holdout; they are not used here. [Reference inventory](../data/benchmarks/1405-phase3b5-20261111/reference-inventory.json).

Original draft flags, dates, identities, annotations and attestation were preserved. Their existence alone was not treated as verification. New templates contain no question records, boxes, transcription text, guessed words or reviewer identity.

## Reserved within-document holdout

Source-only screening after freezing reserved **23 source questions**, approximately the requested20, by taking complete pages rather than cherry-picking successful machine candidates:

| Primary PDF page | Planning count, not verified labels | Source characteristics |
|---|---:|---|
| 5 | 5 | English Reading, LTR, long/multiline options, two/four-column choice rows |
| 8 | 4 | Persian probability/statistics, fractions, piecewise expressions, superscripts |
| 14 | 5 | Persian, binomial formulas, mixed identifiers and subscripts, two-column choices |
| 18 | 4 | LUT circuit, state diagram, table-like visual options and mixed Latin labels |
| 22 | 5 | Transistor circuit, sizing expressions, underlined prose, section transition |

**Page4 is context-only**, providing the start of the Reading passage continued on page5. Its questions are not targets and drawing is disabled there. No original 32-question development region overlaps the selected pages. Earlier OCR benchmark pages3/6/15/20/27, development pages2/6/11/12/16/20/23/26, known diagnostic pages10/25, and conservatively treated continuation/exposure pages17/24 are excluded. [Selection and exposure ledger](../data/benchmarks/1405-phase3b5-20261111/holdout-selection.json).

This is a **prospective same-document holdout**, not an independent examination. All 27 pages already had OCR and whole-exam candidate generation in earlier phases; that prior unsupervised processing is disclosed. The chosen source regions have no recorded use as verified development examples, and their old predictions are not annotation inputs. Absence of prior developer/annotator exposure cannot be proven by hashes. The source-only workspace and reviewer exposure attestation protect the new labels; a reviewer who used predictions must disclose it and that reference must not be presented as an untouched holdout.

## Human annotation workspace

Open [annotation-workspace/index.html](../data/benchmarks/1405-phase3b5-20261111/annotation-workspace/index.html). It contains **six byte-identical 300-DPI source images**, including context page4, and no model boxes, candidate text or OCR suggestions. The page selector starts on target page5. The existing annotation tool is reused; only this generated copy changes wording to **Annotation ID**, clarifies target scope and disables context-only drawing. Neither production nor frozen UI/model source was edited.

[Persian/English instructions](../data/benchmarks/1405-phase3b5-20261111/annotation-workspace/START-HERE.md) explain the complete workflow:

1. Draw whole-question and four option regions for every question on pages5,8,14,18,22. Include all lines, notation and genuine figures. Use arbitrary IDs1–23; they do not need to equal printed question numbers. The planning count is not a forced ground-truth count.
2. Work from original images without predictions. Keep uncertain/unreadable areas explicitly flagged. Save drafts under new names; never overwrite sources or the initial templates.
3. Independently source-check the geometry, then provide reviewer identity/date and truthful independence/scope attestations. A second source checker is preferred; an existing flag cannot prove that the work is correct.
4. For content scores, fill [transcriptions.template.json](../data/benchmarks/1405-phase3b5-20261111/annotation-workspace/transcriptions.template.json) using [empty record shapes](../data/benchmarks/1405-phase3b5-20261111/annotation-workspace/content-record-shapes.json). Keep statement, each option, shared context, math and visual references separate. Copy the exact printed text, not OCR output. Preserve paragraphs, ZWNJ, punctuation, digits, emphasis/underlines and symbol order. Unreadable text stays null/unverified. Do not infer an answer or write a solution.
5. Return independently checked geometry and, if completed, content references plus the [review attestation template](../data/benchmarks/1405-phase3b5-20261111/annotation-workspace/review-attestation.template.json). Their hashes must be locked before the first prospective score.

## Holdout evaluation results

| Gate / result | Status | Actual evidence |
|---|---|---|
| Frozen code/configuration/dependencies/input hashes | PASS | Snapshot and input manifests verified |
| Current Git commit | NOT AVAILABLE | Directory is not a Git repository |
| New source-only holdout workspace | PASS | 23 planned targets, six source images, empty unverified records |
| Independent holdout geometry | BLOCKED | Awaiting human drawing/checking |
| Independent text/math/visual references | BLOCKED | Awaiting verified source transcriptions/regions |
| Frozen pipeline run for this prospective split | NOT RUN | Stopped per user instruction |
| Holdout precision/recall/boundary/association/four-option accuracy | NOT TESTED | All metrics null |
| Holdout CER/WER/math/expression/figure/table accuracy | NOT TESTED | All metrics null |
| Original data and model preservation | PASS | Hashes, times and 1404 logical history unchanged |

[Machine-readable null results](../data/benchmarks/1405-phase3b5-20261111/holdout-results.json) deliberately contain no invented zeros or accuracy values. The previous95.31% is a **development-set geometric result** and is not a holdout or text-fidelity result.

## OCR content fidelity and failure analysis

No trustworthy paired 1405 transcriptions currently permit CER/WER or mathematical-symbol scores. No holdout extraction errors can be observed before the planned frozen run, and missing annotations must not be counted as model failures. The following are source-linked **challenges to annotate**, not observed new pipeline failures:

- OCR recognition: [page5 source](../data/benchmarks/1405-phase3b5-20261111/annotation-workspace/pages/p0005.png), punctuation, quoted words, paragraph references and long English option text.
- Reading order: [page14 source](../data/benchmarks/1405-phase3b5-20261111/annotation-workspace/pages/p0014.png), RTL prose, Latin identifiers and horizontal choice rows. Native OCR order is not a verified reading-order reference.
- Question segmentation: [page22 source](../data/benchmarks/1405-phase3b5-20261111/annotation-workspace/pages/p0022.png), large visual content followed by a new subject-section heading and several prose questions.
- Option segmentation: [page18 source](../data/benchmarks/1405-phase3b5-20261111/annotation-workspace/pages/p0018.png), four diagram/table-like choices. A marker and a fragment of its diagram cannot establish a complete option.
- Mathematical notation: [page8 source](../data/benchmarks/1405-phase3b5-20261111/annotation-workspace/pages/p0008.png), piecewise formulas, fractions and mixed superscripts/subscripts; [page14](../data/benchmarks/1405-phase3b5-20261111/annotation-workspace/pages/p0014.png), binomial notation. None is transcribed or scored by this preparation.
- Visual content: [page18](../data/benchmarks/1405-phase3b5-20261111/annotation-workspace/pages/p0018.png) LUT/state diagrams and [page22](../data/benchmarks/1405-phase3b5-20261111/annotation-workspace/pages/p0022.png) transistor circuitry. Retaining a full reference crop is separate from reconstructing a figure/table as usable content.

Known **development-only** evidence remains in [the Phase3B.4 report](phase3b4-option-extraction-report.md): one image-only/empty OCR payload, fraction-region disagreements, and unverified mathematical text. These are not new holdout findings. Keep prediction-containing reports outside the annotator's workspace.

After labels arrive, distinguish six extraction categories (recognition, order, question boundaries, option boundaries, notation, visuals) from annotation defects (invalid/missing bounds, incomplete scope, unreadable/unverified text, inconsistent formats, reviewer or independence gaps). Preserve original labels and every correction; do not silently repair references to improve a score. If a post-score annotation error is discovered, retain the original first result and report any corrected-reference result separately.

## Registered measurement policy

[First-evaluation protocol](../data/benchmarks/1405-phase3b5-20261111/first-evaluation-protocol.json) fixes geometry matching by page/bbox, no number equality, IoU0.50, strict per-page IoU0.80 and ambiguity margin0.05. Missing/extra/merged/split candidates and source traceability must be reported, with unannotated context areas unassessed. Complete four-option geometry must remain separate from verified academic reconstruction.

Primary content scores will use exact reference payloads: CER=Levenshtein edits/reference Unicode codepoints; WER=word-edit distance/reference whitespace-delimited words. Preserve raw differences in Persian/Arabic letters, digits, ZWNJ, punctuation and line breaks; disclose any secondary normalization separately. Exclude printed question/slot labels consistently from payloads. Score shared Reading context once, separately. Report unreadable/unverified coverage rather than inventing missing references.

Mathematical fidelity requires explicitly verified symbol/order references in a compatible Unicode or LaTeX representation; comparing incompatible representations is not valid. Exact matches do not prove symbolic equivalence or academic correctness. The frozen pipeline has **no dedicated verified formula-region detector**; broad `possible_content` source-reference hints must not be scored as exact formula predictions. Human figure/table boxes are required to distinguish source-reference coverage from usable visual reconstruction.

## Reproducible commands — future evaluation only after verified labels

Preparation was actually executed with the frozen annotation module; [exact command record](../data/benchmarks/1405-phase3b5-20261111/workspace-command.json). It only verified/copies source imagery and emitted empty forms. The following frozen extraction/scoring commands have **not** been run and must wait until the human references are independently checked and hash-locked:

```powershell
cd 'D:\Test Engine'
$env:PYTHONPATH = (Resolve-Path data/benchmarks/1405-phase3b5-20261111/frozen/src).Path
.\.venv\Scripts\python.exe -X utf8 -B -m konkur.segmentation `
  --summary data/benchmarks/1405-phase3a-20261110/attempt-02/paddle-300/summary.json `
  --pdf data/raw/1405/exam.pdf --pages 4,5,8,14,18,22 `
  --output data/benchmarks/1405-holdout-first-run-NEW
Remove-Item Env:PYTHONPATH

# Reference is supplied only to a separate evaluator after candidate generation.
.\benchmarks\ocr_eval\.venv\Scripts\python.exe -X utf8 -B `
  data/benchmarks/1405-phase3b5-20261111/frozen/scripts/evaluate_spatial_annotations.py `
  --annotations PATH-TO-INDEPENDENTLY-VERIFIED-GEOMETRY.json `
  --baseline data/benchmarks/1405-holdout-first-run-NEW/candidates.json `
  --pdf data/raw/1405/exam.pdf `
  --output data/benchmarks/1405-holdout-first-evaluation-NEW
```

Page4 is processed only for the Reading context; its unannotated questions must not enter holdout denominators. No reference file is passed into extraction. Do not tune code or thresholds on this split before its first locked evaluation. Any later tuning makes this split development data and requires a new untouched holdout for further generalization claims.

## Verification and next step

Preparation checks passed: all99 frozen/current files match, 395 input hashes match, all six source images decode/hash correctly, JavaScript syntax parses, target/context scope and empty unverified templates are correct, and the workspace contains no predictions/OCR text. Existing source, CONTENT_STANDARD.md, datasets, review history and prior artifacts are unchanged. [Detailed preparation verification](../data/benchmarks/1405-phase3b5-20261111/preparation-verification.json).

No new pytest/model-regression run or PostgreSQL integration was performed; no model source changed. Prior Phase3B.4 test results remain historical evidence, not tests executed for this new phase.

Priorities: **(1)** complete and independently check blind geometry/content references, **(2)** lock reference hashes and run the unchanged frozen baseline exactly once, **(3)** separate raw OCR losses from grouping/visual failures using source evidence, **(4)** only then propose measured improvements and independent-exam validation. Current readiness for answer-key integration/automated export is **BLOCKED** by missing independent performance and verified text/math/visual fidelity. Stop here for human annotation.
