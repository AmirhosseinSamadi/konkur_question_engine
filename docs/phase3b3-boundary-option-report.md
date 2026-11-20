# Phase 3B.3 — Boundary and option association improvements

Date: 2026-11-11. Status: **implemented and tested on the development benchmark; unattended extraction remains incomplete**.

## Scope and evaluation discipline

The original 32-question / 128-option annotation file is unchanged, including its sequential identifiers, coordinates and original draft flags. User verification remains in the separately hash-bound Phase 3B.2 attestation. IDs are opaque annotation identifiers, not printed exam numbers. Source SHA-256: `1c3ef609bcf5c6c7b2a4339f78c6f3af9676ab6c8d01f97b649c8941b8511e6c`. Annotation SHA-256: `cdd5aa6139cc7995f4a83cb722ea37eb69f5ab0e5f33b900d084b4ce7370fe1c`.

This sample has informed the rules and is explicitly a **development benchmark**. No independent geometric holdout was found. The three existing 1404 content approvals do not provide geometric holdout truth. No whole-exam or generalized accuracy, CER/WER, formula correctness, answer correctness or significance claim is made. No additional all-115 annotation is required by this phase.

The previous improved Phase 3B.2 engine was frozen before edits and rerun on the same original OCR summary/PDF. Its candidate JSON is byte-identical to the previous evaluated release, and its measured metrics reproduce 64% precision / 50% recall. The improved engine receives only the original OCR summary and PDF, pages 2–26; annotations are read exclusively by the unchanged spatial evaluator after extraction. `--expected-numbers 1-115` remains a diagnostic inventory, not an input to detection or ID matching.

Matching policy is unchanged: source-page/rectangle-union IoU ≥0.50, strict minimum per-page IoU ≥0.80, one-to-one maximum-cardinality then maximum-IoU assignment; near-ties within 0.05 remain ambiguous. Extra candidate pages count in the union. Precision is limited to annotated interiors; outside-scope predictions are unassessed. None of the original 32 references was remapped, corrected, or used as an extractor template. Their 23 minor border warnings remain disclosed in the annotation audit.

## Actual failure diagnosis

[Per-question and per-option diagnosis](../data/benchmarks/1405-phase3b3-20261111/per-question-diagnosis.json) records source page/coordinates, raw OCR regions, primary cause, before/after matches, and overlay links for **all 32 questions and all 128 options**. [Failure taxonomy](../data/benchmarks/1405-phase3b3-20261111/failure-taxonomy.json) separates measured geometry errors from provisional OCR/marker causes.

- **Merged adjacent questions / missed boundaries:** A1–A3 on page 11 were covered by `candidate-p0011-r0014`; reversed marker fragments at `[508.3,402.0,539.5,415.9]` and `[515.5,526.1,539.0,539.3]` were not recognized as boundary evidence. The new parser uses such outer-edge fragments with prose peers as a boundary while leaving the number unknown. A17/A18 on page 26 lacked enough previously recognized option numbers to trigger the old boundary rule. A28/A29 and A30–A32 on page 6 also demonstrate unreadable markers and compact/formula choice blocks.
- **Incorrect cross-page continuation:** A11 `[43.264,627.258,551.692,776.253]`, page 16, and A20 `[40.661,586.919,541.283,781.458]`, page 23, were absorbed into candidates continuing over extra pages. Terminal-choice evidence now closes these continuations; genuine incomplete option sets still continue and are regression-tested.
- **Boundary extents:** broad reference bands were also used as question boundaries, including blank margins and trailing page space. This reduced IoU even where text was already present. The corrected architecture retains broad reference crops and separately proposes a source-ink boundary. A13 on page 20 and A18 on page 26 still have imperfect extents, despite acceptable detection overlap.
- **Missed option markers / OCR recognition failure:** on page 11, raw OCR regions `[488.2,569.3,512.2,584.6]`, `[487.7,588.7,512.9,604.1]`, `[487.7,607.9,513.4,623.5]` contain conjoined numeric strings. These are accepted only with ordered, aligned, explicitly punctuated peer evidence. At many other option locations the marker is absent or fused; those slots remain missing. A14's page-23 option prose survives, but marker characters are erased; no slot numbers are invented from four nearby paragraphs.
- **Incorrect option association / incomplete source extent:** formula pieces were not joined to readable markers when separated by a wider horizontal gap. The rule now permits short mathematical fragments with corroborated row geometry, without broadening ordinary prose attachment. Option OCR bounds remain separately preserved; limited pixel-based proposals are used for mathematical fragments only.
- **Column/reading order:** no primary column-order error was confirmed on the annotated pages, which mainly have full-width questions and multi-column options. Existing and new RTL/LTR synthetic tests cover actual two-column questions; no real held-out two-column accuracy is claimed.

These are source-layout diagnoses, not verified transcriptions. Some missing markers are recognition failures rather than segmentation errors. The diagnosis JSON states the uncertainty for each causal attribution.

## Reusable implementation

1. Outer-edge reversed label fragments support a boundary but never a guessed number. New boundaries can use a preceding aligned choice block, short damaged prose, or a detached formula followed by fresh prose. No exam number, page position, annotation coordinate, or academic phrase is hardcoded.
2. Terminal-choice evidence limits continuation into a new page/lane. Partial option sets remain eligible for cross-page continuation. Unclaimed regions remain in the assignment inventory and immutable page references; they are not discarded.
3. Weak Persian/English markers and conjoined numeric suffixes require spatial corroboration. Math fragments can attach across larger same-row gaps; ordinary prose keeps the narrower rule. No missing option payload is synthesized.
4. A four-slot inventory records observed, missing, ambiguous and marker-only slots. A readable marker with no payload is explicitly incomplete; it cannot produce a complete four-option fragment.
5. Question `source_spans` are unverified source-ink proposals; broader `source_evidence` crops remain available. Each option keeps `ocr_source_spans`, raw `region_ids`, and an unverified proposed `source_spans`. No OCR confidence is treated as correctness, and every candidate stays unreviewed / not ready for import.

Only `src/konkur/segmentation/engine.py` and `src/konkur/segmentation/evidence.py` changed in existing production source. Added `tests/test_boundary_option_refinements.py` and this report. Evaluation logic, API, CONTENT_STANDARD.md, exporter/validator, receiving platform and dependencies are unchanged. [Reviewable source diff](../data/benchmarks/1405-phase3b3-20261111/segmentation-changes.patch).

## Development benchmark before/after

| Measure | Phase 3B.2 baseline | Phase 3B.3 |
|---|---:|---:|
| Scoped question precision | 16/25 = 64.00% | 32/32 = 100.00% |
| Question recall on development references | 16/32 = 50.00% | 32/32 = 100.00% |
| Strict question boundary agreement, IoU ≥0.80 | 6/32 = 18.75% | 26/32 = 81.25% |
| Merged candidates under fixed diagnostic rule | 5 | 0 |
| Split annotations under fixed diagnostic rule | 0 | 0 |
| Unmatched questions / extra candidates in scope | 16 / 9 | 0 / 0 |
| Scoped option precision | 45/58 = 77.59% | 56/65 = 86.15% |
| Option recall | 45/128 = 35.16% | 56/128 = 43.75% |
| Strict option boundary agreement | 10/128 = 7.81% | 12/128 = 9.38% |
| Unmatched options / extra option predictions in scope | 83 / 13 | 72 / 9 |
| Correct parent, conditional on detected question+option | 35/35 = 100% | 56/56 = 100% |
| Correct slot, conditional on geometrically detected option | 45/45 = 100% | 55/56 = 98.21% |
| End-to-end correct parent AND slot | **35/128 = 27.34%** | **55/128 = 42.97%** |
| Questions with four end-to-end correct options | 5/32 | 5/32 |
| Total machine candidates (not an accuracy score) | 87 | 106 |
| Outside-scope question candidates (unassessed) | 62 | 74 |

**The development-set 100% detection scores do not establish generalized accuracy or complete academic content.** They reflect geometry matching on the same 32 examples used to guide development. Option recovery remains weak; only five sample questions have four correctly associated options. There were no near-tied admissible question/option matches at the fixed thresholds. Merge/split rules are unchanged and cannot prove every possible segmentation error absent.

**New regression:** A7, page 12, reviewed option slot 2 `[465.816,450.612,518.838,470.131]` now has a geometric detection, but its OCR marker reads `١(` and is assigned slot 1. It is marker-only / payload-unreadable. The reference is not used to silently relabel it. This reduces conditional slot accuracy to 98.21%. [Regression ledger](../data/benchmarks/1405-phase3b3-20261111/regressions.json). No previously matched question or option detection was lost in the final run. Intermediate iterations and their regressions are preserved, not hidden.

## Per-question evidence

Values are source overlap, not text accuracy. “A” is the user's original annotation ID.

| Annotation | Page | Baseline IoU | New IoU | Options detected before → after | Correct parent+slot before → after |
|---|---:|---:|---:|---:|---:|
| A1 | 11 | unmatched | 0.904 | 1 → 2 | 0 → 2 |
| A2 | 11 | unmatched | 0.861 | 1 → 2 | 0 → 2 |
| A3 | 11 | unmatched | 0.924 | 0 → 2 | 0 → 2 |
| A4 | 11 | 0.606 | 0.895 | 1 → 1 | 1 → 1 |
| A5 | 12 | unmatched | 0.924 | 0 → 2 | 0 → 2 |
| A6 | 12 | unmatched | 0.879 | 0 → 0 | 0 → 0 |
| A7 | 12 | 0.829 | 0.937 | 0 → 2 | 0 → 1 |
| A8 | 12 | 0.773 | 0.904 | 2 → 2 | 2 → 2 |
| A9 | 12 | 0.572 | 0.835 | 2 → 2 | 2 → 2 |
| A10 | 16 | 0.809 | 0.919 | 2 → 2 | 2 → 2 |
| A11 | 16 | unmatched | 0.714 | 1 → 1 | 0 → 1 |
| A12 | 20 | 0.799 | 0.859 | 2 → 2 | 2 → 2 |
| A13 | 20 | unmatched | 0.523 | 1 → 2 | 0 → 2 |
| A14 | 23 | 0.829 | 0.910 | 0 → 0 | 0 → 0 |
| A15 | 23 | 0.833 | 0.931 | 0 → 0 | 0 → 0 |
| A16 | 26 | 0.816 | 0.942 | 0 → 0 | 0 → 0 |
| A17 | 26 | unmatched | 0.908 | 0 → 0 | 0 → 0 |
| A18 | 26 | unmatched | 0.609 | 2 → 2 | 0 → 2 |
| A19 | 26 | unmatched | 0.876 | 2 → 2 | 0 → 2 |
| A20 | 23 | unmatched | 0.970 | 0 → 0 | 0 → 0 |
| A21 | 2 | 0.699 | 0.883 | 4 → 4 | 4 → 4 |
| A22 | 2 | 0.778 | 0.922 | 4 → 4 | 4 → 4 |
| A23 | 2 | 0.780 | 0.852 | 3 → 3 | 3 → 3 |
| A24 | 2 | 0.796 | 0.859 | 4 → 4 | 4 → 4 |
| A25 | 2 | 0.803 | 0.870 | 4 → 4 | 4 → 4 |
| A26 | 2 | 0.797 | 0.876 | 4 → 4 | 4 → 4 |
| A27 | 2 | 0.758 | 0.773 | 3 → 3 | 3 → 3 |
| A28 | 6 | unmatched | 0.924 | 0 → 0 | 0 → 0 |
| A29 | 6 | unmatched | 0.737 | 2 → 2 | 0 → 2 |
| A30 | 6 | unmatched | 0.972 | 0 → 1 | 0 → 1 |
| A31 | 6 | unmatched | 0.874 | 0 → 0 | 0 → 0 |
| A32 | 6 | unmatched | 0.789 | 0 → 1 | 0 → 1 |

[Machine-readable benchmark](../data/benchmarks/1405-phase3b3-20261111/development-benchmark.json). [Side-by-side overlays](../data/benchmarks/1405-phase3b3-20261111/evaluation-final/overlays.html): red reviewed boxes; blue baseline; green improved; gray unassessed candidates. All eight annotated source pages were visually inspected. Sixteen full-page plus 64 focused PNGs preserve the original page pixels beneath the overlays.

## Remaining manual-review workload

- All 106 generated candidates require review; none is approved or ready for import. Whole-exam completeness is unknown.
- On the sample, **72 options have no acceptable geometric match**, and one additional detected option has the wrong slot. **73/128 options are not end-to-end correct**.
- Strict question boundaries still require review for **A11, A13, A18, A27, A29, A32**. Figures/source crops remain available even when a proposal is too narrow or too wide.
- Only **5/32** have all four options correctly associated. The remaining **27** need option work; even the five are not verified for character accuracy, formulas, figures, answers or publication.
- Numeric fragments, erased markers, fractions and circuit/diagram option extents remain failure cases. No new OCR system was introduced; a later targeted recognition study is justified only after reviewing these retained crops.

[Exact remaining cases, coordinates and overlays](../data/benchmarks/1405-phase3b3-20261111/remaining-review.json). The next development priority is marker/payload recovery and formula/diagram option extents, followed by independently reviewed untouched holdout evaluation. The present 32 references must remain labelled development data.

## Tests and preservation

- Final full suite: **163 passed, 0 failed, 0 errors, 3 skipped**, 90.712 seconds. Three PostgreSQL-only checks require `TEST_DATABASE_URL` and were not executed; no PostgreSQL integration pass is claimed. [JUnit](../data/benchmarks/1405-phase3b3-20261111/regression-final.xml).
- Thirteen new tests cover reversed labels, negative math cases, aligned choices, genuine/incorrect continuation, detached formulas, corroborated numeric labels, numeric figure interference, missing slots, multiline math, marker-only payloads, prose extent regression, and rotation-safe source-ink/reference separation. The focused suite has 58 passes.
- Ruff lint and format checks pass. One existing Starlette/AnyIO deprecation warning appears in the full suite; unrelated dependencies were not changed.
- All protected files except the two authorized segmenter modules are unchanged. Original annotation bytes/time, all 1404 records and review history, prior evaluation artifacts, and all 391 original Phase 3A manifest entries match. Source crops and raw OCR were not overwritten.
- All candidate/option source references, crop checksums, dimensions (≤1200px), source bounds, slot inventories, result manifests, and 80 overlay PNGs pass checks. [Detailed verification](../data/benchmarks/1405-phase3b3-20261111/verification.json).

## Reproducible commands

From `D:\Test Engine`, choose fresh output paths; existing outputs are never overwritten. The actual baseline and improved commands/environment/timing are saved in `baseline-command.json` and `release-final-command.json` alongside this campaign.

```powershell
# Improved engine, using existing OCR and original PDF only
.\.venv\Scripts\python.exe -X utf8 -B -m konkur.segmentation `
  --summary data/benchmarks/1405-phase3a-20261110/attempt-02/paddle-300/summary.json `
  --pdf data/raw/1405/exam.pdf --pages 2-26 --expected-numbers 1-115 `
  --output data/benchmarks/1405-phase3b3-NEW

# Frozen pre-change baseline: use a separate process environment
$env:PYTHONPATH = (Resolve-Path data/benchmarks/1405-phase3b3-20261111/baseline-code).Path
.\.venv\Scripts\python.exe -X utf8 -B -m konkur.segmentation `
  --summary data/benchmarks/1405-phase3a-20261110/attempt-02/paddle-300/summary.json `
  --pdf data/raw/1405/exam.pdf --pages 2-26 --expected-numbers 1-115 `
  --output data/benchmarks/1405-phase3b3-baseline-NEW
Remove-Item Env:PYTHONPATH

# Evaluation only: the original IDs are matched spatially
.\benchmarks\ocr_eval\.venv\Scripts\python.exe -X utf8 -B scripts/evaluate_spatial_annotations.py `
  --annotations data/evaluations/1405-annotations-20261111/original-annotations.json `
  --attestation data/evaluations/1405-annotations-20261111/user-attestation.json `
  --baseline data/benchmarks/1405-phase3b3-20261111/baseline/candidates.json `
  --improved data/benchmarks/1405-phase3b3-20261111/release-final/candidates.json `
  --pdf data/raw/1405/exam.pdf `
  --output data/benchmarks/1405-phase3b3-evaluation-NEW
```

Stop point: Phase 3B.3 only. No answer-key extraction, importer/exporter, receiving-platform change, new OCR framework or automatic academic approval was implemented.
