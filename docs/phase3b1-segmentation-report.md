# Phase 3B.1: source-traced question and option segmentation

Implemented the reusable `konkur.segmentation` module and ran it against the unchanged Phase 3A OCR outputs for exam 1405. **Implementation and regression checks PASS; real-exam acceptance is BLOCKED.** The user confirmed no independently verified 1405 references exist. Coverage is incomplete, and observed number labels can be wrong. No claim of pipeline readiness, precision, recall or independent boundary acceptance is made.

## Actual run

Date: 2026-11-10 (Asia/Tehran). Source PDF SHA-256: `1c3ef609bcf5c6c7b2a4339f78c6f3af9676ab6c8d01f97b649c8941b8511e6c`.
The only segmentation inputs were the Phase 3A OCR summary/page result/sample files and the original PDF. No manually extracted question, supplied 1404 record, answer-key table, or evaluation reference was used to generate candidates. No OCR was rerun or model changed.

```powershell
.\.venv\Scripts\python.exe -X utf8 -B -m konkur.segmentation `
  --summary data/benchmarks/1405-phase3a-20261110/attempt-02/paddle-300/summary.json `
  --pdf data/raw/1405/exam.pdf --pages 2-26 --expected-numbers 1-115 `
  --output data/benchmarks/1405-phase3b1-20261110/release
```

Use a fresh output directory to reproduce; existing outputs are refused. Pages 2–26 are an explicit operator-selected question scope, excluding the known cover and appended key. This is run configuration, not a hardcoded rule in the engine. `--expected-numbers 1-115` affects diagnostics only; it cannot fill missing numbers/options or determine segmentation boundaries.

All 1,745 regions from 27 pages were normalized. Scope contains 1,451 regions on 25 pages; 294 cover/key regions remain retained outside the segmentation scope. Actual execution time: 4.25 seconds, including source verification and PNG evidence. Stage times are recorded in [run.json](../data/benchmarks/1405-phase3b1-20261110/release/run.json).

| Result | Observed count | Meaning |
|---|---:|---|
| Machine candidates |82| Candidate proposals, not 82 certified distinct questions |
| Candidates with an OCR-observed number |60| Includes truncated and duplicate labels |
| Distinct observed numbers |35| Not number-detection recall |
| Number-unreadable proposals |22| `number:null`; not inferred from neighbors |
| Punctuated starts |27| Syntax evidence only; OCR can still misread the number |
| Unpunctuated outer-prose starts |33| Weaker boundary evidence |
| Geometry-only starts |22| Explicitly uncertain boundary proposals |
| Four distinct nonempty observed options |14| 17.07% candidate coverage, not option correctness |
| Content-incomplete candidates |68| Missing/duplicate options or statement |
| Other candidates requiring human review |14| Source and academic accuracy remain unresolved |
| Source-region traceability |82/82| IDs, page numbers, bboxes and original checksum chain present |
| Reference PNG crops |93| Width at most 1200; separate from content images |
| Cross-page candidate proposals |9| Can be genuine continuation or merged questions |
| Native-order changes |32| Algorithmic reordering count, not measured reading-order errors |
| Auto-approved candidates |0| All records remain unreviewed |

Observed duplicate labels: `{'1': 3, '2': 4, '3': 10, '6': 3, '8': 5, '9': 5, '19': 2}`. The missing expected-number inventory has 80 entries; it is in [diagnostics.json](../data/benchmarks/1405-phase3b1-20261110/release/diagnostics.json). These are absent observed labels, not proof that the corresponding source text is wholly absent from retained candidates/pages. All recognized options are retained without filling a missing position. Reference crops can include multiple questions and never become content-image placeholders.

## Implementation and files

- `src/konkur/segmentation/regions.py`: checksum-checked, document-scoped region IR; raw text/native order preserved; nullable OCR confidence; unrotated PDF coordinates, pixel polygons, direction/type hypotheses and uncertainty.
- `engine.py`: repeated-margin retention, line grouping, prose-gutter column detection, RTL/LTR geometry order, numbered/unnumbered boundary proposals, multiline option association, shared source context, duplicate/missing diagnostics and independent confidence signals.
- `evidence.py`: page/band source trace and padded reference crops, including pixel areas with no OCR text; rotated-page coordinate handling.
- `evaluation.py`: coverage and separate scoped reference evaluation. Known synthetic reference tests exercise missing/duplicate numbers, union IoU, extra-page penalties and missing-option denominators.
- `__main__.py`, `__init__.py`: CLI and reusable entry points; exclusive output creation, stage times, input/output checksums and unverified annotation template.
- `tests/test_segmentation.py`: 21 tests covering RTL/LTR, digit families/bidi controls, horizontal/two-column layouts, multiline/multipage options, source preservation, missing labels, shared context, rotation, input tampering and scoring gates.
- [Usage and intermediate/reference format](question-segmentation.md).

`candidates.json` provides statement, observed option records, page/region/source spans, completeness status, warnings and segmentation evidence. OCR mean/minimum confidence is separate from segmentation evidence; neither is a correctness probability. No calibrated segmentation probability is invented.

`contract_fragment` uses existing field names but is **not an import package**. Missing options are null there; raw options remain available in the candidate list. Statement/options are HTML-escaped, answers remain empty and unresolved, explanation null, review status unreviewed. Shared context is draft text with source references. No canonical ID, official answer, verified passage, formula correction, educational content-image asset or publication is generated. The established contract, Review Studio and receiving platform remain unchanged.

## Evaluation and acceptance

| Required measure | Status |
|---|---|
| Machine candidate/option coverage |MEASURED, as above |
| Traceability and input preservation |PASS |
| Known synthetic RTL/LTR/multiline/column behavior |PASS |
| Real question-number precision / recall |NOT SCORED; null |
| Real boundary / option-boundary accuracy |NOT SCORED; null |
| Real reading-order error count |NOT SCORED; null |
| Independently verified 1405 matches |NOT EVALUATED; empty match list is not zero accuracy |
| Independent question-boundary/option acceptance |BLOCKED by unavailable independent annotations |

[evaluation.json](../data/benchmarks/1405-phase3b1-20261110/release/evaluation.json) preserves null metrics. [reference.template.json](../data/benchmarks/1405-phase3b1-20261110/release/reference.template.json) is empty and unverified; it does not copy machine candidates into ground truth. A reviewer must independently annotate original pages, including all question/option boundaries in the declared scope. `--reference` is read only after segmentation and never passed into the segmentation function. A number match alone cannot pass boundary accuracy.

## Actual unresolved cases

The following are assistant diagnostic spot observations, **not independently approved references or accuracy scores**:

1. Page 6 `candidate-p0006-r0004` takes the OCR's literal prefix `۶-` as observed number 6. The source image visibly has an additional leading digit that OCR omitted. It is not repaired from the expected sequence. Its reference crop includes more than one question because later boundaries are unreadable; duplicate options and boundary warnings preserve that uncertainty.
2. The page 20 circuit candidate `candidate-p0020-r0003` retains circuit boxes, arrows and formula labels in source pixels. OCR diagram labels interleave with option text; source trace does not establish a faithful structured circuit or valid formulas.
3. Multiple English options lost a label entirely, such as the fourth choice in the page 3 Q12 area. The engine keeps that recognized text as unresolved content instead of assigning a fabricated position. Underlines and some punctuation are absent from OCR.
4. The numbered page 23 proposal with observed 103 spans pages 23–25: it can include missed later question boundaries. It is explicitly flagged and is not accepted as a correct multipage question.
5. There are 24 scoped unassigned regions, plus separately retained margin/heading/context regions. Every region has an assignment role, and immutable full-page references remain available. Geometry-only starts can mistake a section/title for a question; unpunctuated number prefixes can be truncated labels.
6. Dense mathematical options, nested enumerated assertions, shared context transitions, true gutter layouts with spanning content, and diagrams with few/no OCR labels remain difficult. The engine retains evidence and warns, but cannot reliably repair missing OCR structure.

[Machine-readable remaining cases and unassigned regions](../data/benchmarks/1405-phase3b1-20261110/remaining-failure-cases.json). Each candidate has its exact warning list and source coordinates; no manual academic corrections were saved. Diagnostic crops reviewed: English first question, page 6 damaged-number/math area, and page 20 circuit. Original page images remain the authority for further review.

## Regression, determinism and preservation

- Final existing plus new suite: **126 passed, 3 skipped, 0 failed, 0 errors**. Includes all 21 new segmentation tests. PostgreSQL-only tests skipped; no fresh PostgreSQL integration claim.
- Ruff check and format: PASS (72 Python files formatted). Existing Starlette/AnyIO deprecation warning remains.
- Deterministic in-memory replay reproduced candidate IDs, observed numbers, statement strings and options from normalized OCR only.
- All 1,745 input regions are accounted for; all 93 evidence PNG hashes/dimensions checked.
- 331 protected files unchanged by SHA/mtime; all 391 frozen Phase 3A files unchanged, including native OCR/sample artifacts. 1404 review records, flags, official answers, shared passages and audit history logically unchanged. No production DB connection or service modification.
- Initial development attempts and a failed empty-page unit test are retained separately. Empty/failed-page handling was corrected; the final suite passes. The crop margin was adjusted after visual inspection, and affected/full tests rerun. No exam-content rule was introduced to increase the candidate count.

[Preservation evidence](../data/benchmarks/1405-phase3b1-20261110/preservation.json), [verification](../data/benchmarks/1405-phase3b1-20261110/verification.json), [final pytest XML](../data/benchmarks/1405-phase3b1-20261110/final-regression.xml).

## Deliverables and next action

- [Structured candidates and per-question traces](../data/benchmarks/1405-phase3b1-20261110/release/candidates.json).
- [All normalized OCR regions](../data/benchmarks/1405-phase3b1-20261110/release/regions.json).
- [Diagnostic report](../data/benchmarks/1405-phase3b1-20261110/release/report.md), [review queue](../data/benchmarks/1405-phase3b1-20261110/release/review-queue.json), [checksums](../data/benchmarks/1405-phase3b1-20261110/release/SHA256SUMS.json).
- [Exact executed command](../data/benchmarks/1405-phase3b1-20261110/executed-command.ps1.txt).

**Phase 3B.1 acceptance: BLOCKED.** The zero-candidate gap is closed by reusable code producing real OCR-derived candidates. Reliable complete extraction and independent boundary/option acceptance are not established: only 14 candidates have four observed options and independently verified references are unavailable. The next action is independent source annotation of representative English, Persian math, circuit and multipage cases, followed by scoped evaluation and targeted segmentation refinement. No answer-key extraction, generic Review Studio importer or generic export implementation was added.
