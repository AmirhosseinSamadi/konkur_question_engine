# Phase 2D: visual content completion and quality audit

Executed 2026-11-08, Asia/Tehran. **Software/draft-package checks PASS. A complete reviewed release is BLOCKED by Q28.** New content is unverified draft material, not independently approved educational content.

## Result and preserved work

All **115** historical questions were audited against their source pages/question images, with original-PDF cross-checks and enlarged crops for ambiguous notation. The source is `C:\Users\p Lenovo\Downloads\Q335C.pdf`, booklet **335C**, 28 PDF pages; questions occupy printed/PDF pages 2-26. Original PDF SHA-256: `77571882b3b42565f82e7bc67fefd3ee42b6dacb39a0a8ed77b95ccb823d9e06`.

The audit is an assistant's source-comparison and component-coverage assessment. It is not independent transcription approval, a solved-answer audit, or proof that every academic statement is correct. All 25 relevant PDF pages were rendered read-only for evidence. The immutable handoff and its original question/page PNGs remain unchanged.

| Current assessment | Questions | Meaning |
| --- | ---: | --- |
| `content-complete` | 69 | Known required components are present, with no outstanding coverage finding under the current review context; academic accuracy is not certified |
| `human-review-required` | 45 | Required components are present, but a transcription, crop, notation, or existing source issue needs review |
| `content-incomplete` | 1 | Q28 retains a confirmed source-equation discrepancy in an existing approved record |

The workspace contained **six approved records** at the start of this task, including Q28 and Q69. These were discovered from the actual database, not assumed from the previous delivery. All six records, approval states, reviewer edits and audit history were preserved exactly. No new approval was made.

**25 new draft review snapshots** were added, with **20 new source-pixel PNGs** and **9 HTML tables**. The new package contains **21 content images**, including the existing Q69 tree. Maximum image width is 950px, below the 1200px contract limit. No full-question/page reference crops were promoted to content images. Table cells and formulas remain text/MathJax rather than table/formula screenshots.

## Figures, tables and literal content

| Source content | Treatment |
| --- | --- |
| Q43 | Exact directed-graph crop; missing-edge wording restored from source in a draft |
| Q51 | Original input waveform plus four separate plotted answer choices, attached to the correct statement/option fields |
| Q69 | Existing tree PNG, placement, text, approval and history preserved byte-for-byte |
| Q73 | Exact map/region image, retaining hatching and labels |
| Q74 | Separate weighted-tree crop and HTML heuristic-value table |
| Q77, Q80, Q81, Q82 | Original circuit crops, including Q80's actual multiplexer circuit and all connections/labels |
| Q85 | Arithmetic-unit circuit plus four HTML option tables, preserving all row values |
| Q87, Q91, Q92 | Original architecture/circuit figures |
| Q93 | Circuit and waveform as separate assets; circuit taken from full page 22 because the old question crop cuts off the lower A label |
| Q94, Q95 | Original transistor circuits |
| Q33, Q34, Q78, Q113 | HTML tables, preserving source cell values and physical left-to-right column order |
| Q40, Q84, Q89, Q109 | Existing fenced code moved unchanged into the literal `code` field; no figure invented |
| Q88 | Missing printed reference trace entered as literal LTR code; source-order ambiguity explicitly flagged |
| Q112 | Functional dependencies remain aligned MathJax; no content image required |

There are nine tables: Q33, Q34, Q74, Q78, four Q85 options, and Q113. Q78's grouped headings are flattened into explicit next-state/output labels for each x value because the receiving contract does not allow merged-cell attributes. Row/column order and every value are retained. Runtime table rendering isolates table columns LTR and Persian cell prose RTL; narrow screens scroll within the table rather than split Persian words or overflow the page. Exported HTML contains only permitted tags, without presentation attributes.

Two confirmed discrepancies were corrected only in new unapproved drafts:

- **Q38, page 9:** the printed rejection condition is `X < 0.3`; the stored non-strict comparison was restored to the source form.
- **Q43, page 10:** the printed missing-edge parenthesis says the relation does **not** hold; the broken stored wording was restored without changing the options or official answer.

**Q28, page 7:** the first equation contains `y^3 sin z`; the approved stored record has `y^2 sin z`. Its proposed source correction is recorded in the audit, but the approved record was not changed. The Studio shows a separate content-incomplete warning and links to the full source page. An existing approval cannot bypass the new reviewed-package completeness gate.

Initial low-resolution suspicions concerning Q35, Q49, Q56 and Q75 were ruled out by enlarged PDF checks. Those records remain unchanged. In particular, Q56's coefficient is 2, Q35's printed prior is 0.1%, Q49's final operator is union, and Q75's final Z domain is {1,2}. The enlarged evidence is retained; no speculative correction was saved.

## Validator and Studio behavior

The receiving [CONTENT_STANDARD.md](CONTENT_STANDARD.md) was not modified. All 115 stable IDs and `authored:false` values remain unchanged. Content completeness is additive validation/report metadata, not an unapproved field added to imported question objects.

- Existing `valid` remains the structural import result; `structurally_valid` explicitly names the same result.
- `content_completeness` and `content_summary` distinguish coverage-complete, incomplete, and human-review-required questions.
- Requirements come from a full source audit, not old figure flags alone. For example, Q84/Q109 are code/schema content; Q78/Q113 are tables.
- Required figures must have the expected source-traced bytes and placeholders in the correct statement or option field. A random image, or a waveform attached to the wrong option, does not satisfy coverage.
- Known table cell/order signatures are checked separately from structurally valid HTML. Malformed, orphan, nested, ragged, empty or unclosed tables fail structural validation.
- PNG/WebP existence/bytes, image dimensions, paths, placeholders, MathJax delimiters, official answer/booklet preservation and source provenance remain checked.
- Draft packages allow incomplete questions only with explicit per-question warnings. Reviewed packages reject incomplete content even when a legacy approval exists. `complete` mode still requires all effective approvals.
- The Studio shows a completeness status for every question and provides content-status, visual/circuit, table, formula and code/sequence filters. Review/publication statuses remain separate.
- The Phase 1 exporter and production ingestion/API/database interfaces were not modified. No OCR system, runtime dependency, Docker change or receiving-platform change was introduced.

## Dataset, package and machine-readable reports

The live review workspace remains `data/review-studio/1404/`. Its existing passage drafts and content metadata are intact. New assets are content-addressed under `content-images/1404/`; raw datasets are not rewritten.

New Draft ZIP:

`data/review-studio/1404/packages/content-20261108T163120Z-da95a32ef2e1.zip`

SHA-256: `f6fa41f7d471bcc64efbfeccd491d0822e3f83b173614cdc5bf9574814e06fe7`.

The package has 115 structurally valid records, 21 content images, source/asset/table provenance, original review histories, checksums and a frozen `visual-audit.json`. All 115 explanations remain null and imports remain **draft** under D-12. No explanations or answers were fabricated. Import `questions.json` OR its compatibility alias, never both.

Machine-readable deliverables:

- [All 115 questions, findings, severity, fixes, source references and current assessments](../data/phase2d-evidence/20261108/visual-audit.json)
- [46 remaining human-review tasks, including Q28](../data/phase2d-evidence/20261108/human-review-tasks.json)
- [Preservation and package-integrity evidence](../data/phase2d-evidence/20261108/preservation.json)
- Reproducible source requirements/edits: `src/konkur/review/data/1404-visual-audit.json`
- Read-only live report: <http://127.0.0.1:8765/api/studio/content-audit>

Each source-derived asset records original path, original SHA-256, exact pixel rectangle, resulting SHA-256 and dimensions. Table cell signatures and proposed source corrections are in the audit. A source comparison by this assistant never becomes independent approval.

## Verification and preservation

| Gate | Actual result |
| --- | --- |
| Complete pytest suite | **105 passed, 3 skipped**, zero failures/errors; `pytest-acceptance.xml` |
| New visual/quality regressions | Included in the full suite: source coverage, crop placement/dimensions, table cells, idempotence, preserved prior approval, draft warnings, reviewed-release guard, HTML structure and ZIP checksums |
| All 115 actual previews, 14 representative mobile views and filters | **132 checks passed**, no page errors or content mutation requests; `browser-acceptance/browser-results.json` |
| Existing content/crop/shared-passage browser suite | **11 passed**; `content-regression/browser-results.json` |
| Existing RTL/math/diagram/sanitization browser suite | **27 passed**; `render-regression/browser-results.json` |
| Existing Studio recovery/save/restart/export browser suite | **13 passed**; `studio-regression/browser-results.json` |
| Frozen original exporter tests | **11 passed**, zero errors; `legacy-tests.txt` |
| Ruff and JavaScript syntax | **PASS**; `checks.json` |
| Actual source/workspace preservation | **PASS**; 188 immutable file hashes, six existing approved records, eleven existing review events, ten prior content states and eleven prior content events unchanged |
| Official answers and package integrity | **PASS**, all 115 official values/booklet identities retained; all ZIP checksums verified |
| PostgreSQL-only tests | **NOT TESTED**, three skipped; no new PostgreSQL integration result claimed |
| Independent approval of new content | **NOT PERFORMED**; drafts deliberately remain unapproved |

All evidence is under `data/phase2d-evidence/20261108/`. `before-workspace.sqlite3` is an independent pre-change backup. Original source images/PDF, authoritative standard, Q69 asset, old packages, canonical passages and prior review records are preserved. Repeating the completion operation creates no new drafts or asset events for already-applied additions. Q28 is explicitly skipped as a protected prior approval.

The first full visual-browser run passed all previews/mobile cases but hit a filter-test timing race; the test now waits for the actual filtered result. Final browser runs passed. Earlier evidence is retained. The full Python run reports one existing Starlette/AnyIO deprecation warning.

## Screenshots

| Fixture | Before | After desktop | After mobile |
| --- | --- | --- | --- |
| Q80 circuit | [Before](../data/phase2d-evidence/20261108/q80-before-preview.png) | [Desktop](../data/phase2d-evidence/20261108/browser-acceptance/q80-desktop-preview.png) | [Mobile](../data/phase2d-evidence/20261108/browser-acceptance/q80-mobile-preview.png) |
| Q33 HTML table | [Before](../data/phase2d-evidence/20261108/q33-before-preview.png) | [Desktop](../data/phase2d-evidence/20261108/browser-acceptance/q33-desktop-preview.png) | [Mobile](../data/phase2d-evidence/20261108/browser-acceptance/q33-mobile-preview.png) |
| Q69 existing tree | Preserved | [Desktop](../data/phase2d-evidence/20261108/browser-acceptance/q69-desktop-preview.png) | [Mobile](../data/phase2d-evidence/20261108/browser-acceptance/q69-mobile-preview.png) |
| Q85 circuit/option tables | Source retained | [Desktop](../data/phase2d-evidence/20261108/browser-acceptance/q85-desktop-preview.png) | [Mobile](../data/phase2d-evidence/20261108/browser-acceptance/q85-mobile-preview.png) |
| Q93 complete circuit/waveform | Source retained | [Desktop](../data/phase2d-evidence/20261108/browser-acceptance/q93-desktop-preview.png) | [Mobile](../data/phase2d-evidence/20261108/browser-acceptance/q93-mobile-preview.png) |

Additional screenshots cover Q28/Q38 math, Q43/Q51 diagrams, Q74/Q78/Q113 tables and Q88/Q109 literal content at desktop/mobile widths. Visual comparisons were inspected for the source crops and representative final screens; screenshots do not confer academic approval.

## Remaining review work

1. **Q28, page 7:** explicitly compare and correct the approved equation's exponent in a new reviewer revision. Official answer stays unchanged. This is the current content-incomplete/reviewed-release blocker.
2. Independently compare the 20 new figure crops and nine HTML tables with their exact source references, especially Q51 option order, Q74 heuristic values, Q85 option rows, and Q93's recovered lower A label.
3. **Q88, page 21:** confirm physical left-to-right trace order and the printed `08` token; archive annotations reverse the sequence. No cache hit-count inference was used.
4. **Q95, page 23:** check tuple direction/order in the retained original options. The options were not changed.
5. Independently approve the Q38/Q43 source corrections, existing unverified Cloze/Reading drafts, and outstanding source/key/option flags such as Q31/Q112. Existing approvals/flags, including Q79, were preserved.

The 46-task JSON lists exact question IDs and printed pages. Even after known coverage issues are resolved, publication remains blocked by D-12 until explanations and the receiving platform's publication requirements are satisfied.

## Launch and reproduce

The tested Studio is running at <http://127.0.0.1:8765>. From `D:\Test Engine`:

```powershell
.\.venv\Scripts\python.exe -m konkur.review
```

The completion tool defaults to a read-only assessment. `--apply` adds only source-audited drafts, preserves approved records, and rejects conflicting manual field edits:

```powershell
.\.venv\Scripts\python.exe -m konkur.review.visual_completion --workspace data/review-studio/1404 --reviewer "Reviewer name"
.\.venv\Scripts\python.exe -m konkur.review.visual_completion --workspace data/review-studio/1404 --reviewer "Reviewer name" --apply
.\.venv\Scripts\python.exe -m konkur.review.content_cli export --mode draft
.\.venv\Scripts\python.exe -m pytest -q --basetemp .cache/phase2d-fresh-tests
.\.venv\Scripts\ruff.exe check .
.\.venv\Scripts\ruff.exe format --check .
```

Browser tools use the existing isolated Playwright environment. No browser/OCR dependency was added to production. Standalone CLI validation has no reviewer-approval context and conservatively reports additional human-review warnings; structural import validity and Q28's incomplete status are unchanged.

## Changed files

- New `src/konkur/review/quality.py`: source-aware component assessment and table structure/signatures.
- New `src/konkur/review/data/1404-visual-audit.json`: all 115 source audits, crop recipes, tables and proposed edits.
- New `src/konkur/review/visual_completion.py`: guarded, idempotent draft completion using existing crop/review APIs.
- `src/konkur/review/contract.py`, `content.py`, `app.py`: additive quality reporting, reviewed-export/approval guards, frozen package audit and filters.
- `src/konkur/review/static/index.html`, `studio.js`, `preview.js`, `studio.css`: completeness indicator/filtering, source-page links and safe responsive table rendering.
- New `tests/test_visual_quality.py` and `scripts/test_visual_browser.py`.
- This report and README follow-up link, new dataset drafts/assets/package and separate evidence directory.

The following appendix is generated from the frozen source audit and current saved package. Classification describes the source need found by the audit; status describes the saved result. A `Needs figure` classification with `human-review-required` status means the figure was added but awaits review.

## Full 115-question audit index

| Question ID | Page | Source classification | Initial severity | Current status | Source figures / tables |
| --- | ---: | --- | --- | --- | --- |
| ce-msc-1404-1 | 2 | Complete text/math | info | content-complete | 0 / 0 |
| ce-msc-1404-2 | 2 | Complete text/math | info | content-complete | 0 / 0 |
| ce-msc-1404-3 | 2 | Complete text/math | info | content-complete | 0 / 0 |
| ce-msc-1404-4 | 2 | Complete text/math | info | content-complete | 0 / 0 |
| ce-msc-1404-5 | 2 | Complete text/math | info | content-complete | 0 / 0 |
| ce-msc-1404-6 | 2 | Complete text/math | info | content-complete | 0 / 0 |
| ce-msc-1404-7 | 2 | Complete text/math | info | content-complete | 0 / 0 |
| ce-msc-1404-8 | 3 | Uncertain, requiring human review | medium | human-review-required | 0 / 0 |
| ce-msc-1404-9 | 3 | Uncertain, requiring human review | medium | human-review-required | 0 / 0 |
| ce-msc-1404-10 | 3 | Uncertain, requiring human review | medium | human-review-required | 0 / 0 |
| ce-msc-1404-11 | 3 | Uncertain, requiring human review | medium | human-review-required | 0 / 0 |
| ce-msc-1404-12 | 3 | Uncertain, requiring human review | medium | human-review-required | 0 / 0 |
| ce-msc-1404-13 | 4 | Uncertain, requiring human review | medium | human-review-required | 0 / 0 |
| ce-msc-1404-14 | 4 | Uncertain, requiring human review | medium | human-review-required | 0 / 0 |
| ce-msc-1404-15 | 4 | Uncertain, requiring human review | medium | human-review-required | 0 / 0 |
| ce-msc-1404-16 | 4 | Uncertain, requiring human review | medium | human-review-required | 0 / 0 |
| ce-msc-1404-17 | 4 | Uncertain, requiring human review | medium | human-review-required | 0 / 0 |
| ce-msc-1404-18 | 5 | Uncertain, requiring human review | medium | human-review-required | 0 / 0 |
| ce-msc-1404-19 | 5 | Uncertain, requiring human review | medium | human-review-required | 0 / 0 |
| ce-msc-1404-20 | 5 | Uncertain, requiring human review | medium | human-review-required | 0 / 0 |
| ce-msc-1404-21 | 6 | Uncertain, requiring human review | medium | human-review-required | 0 / 0 |
| ce-msc-1404-22 | 6 | Uncertain, requiring human review | medium | human-review-required | 0 / 0 |
| ce-msc-1404-23 | 6 | Uncertain, requiring human review | medium | human-review-required | 0 / 0 |
| ce-msc-1404-24 | 6 | Uncertain, requiring human review | medium | human-review-required | 0 / 0 |
| ce-msc-1404-25 | 6 | Uncertain, requiring human review | medium | human-review-required | 0 / 0 |
| ce-msc-1404-26 | 6 | Complete text/math | info | content-complete | 0 / 0 |
| ce-msc-1404-27 | 6 | Complete text/math | info | content-complete | 0 / 0 |
| ce-msc-1404-28 | 7 | Needs formula correction | high | content-incomplete | 0 / 0 |
| ce-msc-1404-29 | 7 | Complete text/math | info | content-complete | 0 / 0 |
| ce-msc-1404-30 | 7 | Complete text/math | info | content-complete | 0 / 0 |
| ce-msc-1404-31 | 7 | Uncertain, requiring human review | medium | human-review-required | 0 / 0 |
| ce-msc-1404-32 | 8 | Complete text/math | info | content-complete | 0 / 0 |
| ce-msc-1404-33 | 8 | Needs HTML table | high | human-review-required | 0 / 1 |
| ce-msc-1404-34 | 8 | Needs HTML table | high | human-review-required | 0 / 1 |
| ce-msc-1404-35 | 8 | Complete text/math | info | content-complete | 0 / 0 |
| ce-msc-1404-36 | 8 | Complete text/math | info | content-complete | 0 / 0 |
| ce-msc-1404-37 | 9 | Complete text/math | info | content-complete | 0 / 0 |
| ce-msc-1404-38 | 9 | Needs formula correction | high | human-review-required | 0 / 0 |
| ce-msc-1404-39 | 9 | Complete text/math | info | content-complete | 0 / 0 |
| ce-msc-1404-40 | 9 | Complete text/math | info | human-review-required | 0 / 0 |
| ce-msc-1404-41 | 10 | Complete text/math | info | content-complete | 0 / 0 |
| ce-msc-1404-42 | 10 | Complete text/math | info | content-complete | 0 / 0 |
| ce-msc-1404-43 | 10 | Needs figure | high | human-review-required | 1 / 0 |
| ce-msc-1404-44 | 10 | Complete text/math | info | content-complete | 0 / 0 |
| ce-msc-1404-45 | 10 | Complete text/math | info | content-complete | 0 / 0 |
| ce-msc-1404-46 | 11 | Complete text/math | info | content-complete | 0 / 0 |
| ce-msc-1404-47 | 11 | Complete text/math | info | content-complete | 0 / 0 |
| ce-msc-1404-48 | 11 | Complete text/math | info | content-complete | 0 / 0 |
| ce-msc-1404-49 | 11 | Complete text/math | info | content-complete | 0 / 0 |
| ce-msc-1404-50 | 11 | Complete text/math | info | content-complete | 0 / 0 |
| ce-msc-1404-51 | 12 | Needs figure | high | human-review-required | 5 / 0 |
| ce-msc-1404-52 | 12 | Complete text/math | info | content-complete | 0 / 0 |
| ce-msc-1404-53 | 12 | Complete text/math | info | content-complete | 0 / 0 |
| ce-msc-1404-54 | 12 | Complete text/math | info | content-complete | 0 / 0 |
| ce-msc-1404-55 | 13 | Complete text/math | info | content-complete | 0 / 0 |
| ce-msc-1404-56 | 13 | Complete text/math | info | content-complete | 0 / 0 |
| ce-msc-1404-57 | 13 | Complete text/math | info | content-complete | 0 / 0 |
| ce-msc-1404-58 | 13 | Complete text/math | info | content-complete | 0 / 0 |
| ce-msc-1404-59 | 13 | Complete text/math | info | content-complete | 0 / 0 |
| ce-msc-1404-60 | 14 | Complete text/math | info | content-complete | 0 / 0 |
| ce-msc-1404-61 | 14 | Complete text/math | info | content-complete | 0 / 0 |
| ce-msc-1404-62 | 14 | Complete text/math | info | content-complete | 0 / 0 |
| ce-msc-1404-63 | 14 | Complete text/math | info | content-complete | 0 / 0 |
| ce-msc-1404-64 | 14 | Complete text/math | info | content-complete | 0 / 0 |
| ce-msc-1404-65 | 15 | Complete text/math | info | content-complete | 0 / 0 |
| ce-msc-1404-66 | 15 | Complete text/math | info | content-complete | 0 / 0 |
| ce-msc-1404-67 | 15 | Complete text/math | info | content-complete | 0 / 0 |
| ce-msc-1404-68 | 16 | Complete text/math | info | content-complete | 0 / 0 |
| ce-msc-1404-69 | 16 | Complete text/math | medium | content-complete | 1 / 0 |
| ce-msc-1404-70 | 16 | Complete text/math | info | content-complete | 0 / 0 |
| ce-msc-1404-71 | 16 | Complete text/math | info | content-complete | 0 / 0 |
| ce-msc-1404-72 | 17 | Complete text/math | info | content-complete | 0 / 0 |
| ce-msc-1404-73 | 17 | Needs figure | high | human-review-required | 1 / 0 |
| ce-msc-1404-74 | 17 | Needs figure | high | human-review-required | 1 / 1 |
| ce-msc-1404-75 | 18 | Complete text/math | info | content-complete | 0 / 0 |
| ce-msc-1404-76 | 18 | Complete text/math | info | content-complete | 0 / 0 |
| ce-msc-1404-77 | 18 | Needs figure | high | human-review-required | 1 / 0 |
| ce-msc-1404-78 | 18 | Needs HTML table | high | human-review-required | 0 / 1 |
| ce-msc-1404-79 | 19 | Uncertain, requiring human review | medium | content-complete | 0 / 0 |
| ce-msc-1404-80 | 19 | Needs figure | high | human-review-required | 1 / 0 |
| ce-msc-1404-81 | 19 | Needs figure | high | human-review-required | 1 / 0 |
| ce-msc-1404-82 | 19 | Needs figure | high | human-review-required | 1 / 0 |
| ce-msc-1404-83 | 19 | Complete text/math | info | content-complete | 0 / 0 |
| ce-msc-1404-84 | 20 | Complete text/math | info | human-review-required | 0 / 0 |
| ce-msc-1404-85 | 20 | Needs figure | high | human-review-required | 1 / 4 |
| ce-msc-1404-86 | 20 | Complete text/math | info | content-complete | 0 / 0 |
| ce-msc-1404-87 | 21 | Needs figure | high | human-review-required | 1 / 0 |
| ce-msc-1404-88 | 21 | Uncertain, requiring human review | medium | human-review-required | 0 / 0 |
| ce-msc-1404-89 | 21 | Complete text/math | info | human-review-required | 0 / 0 |
| ce-msc-1404-90 | 21 | Complete text/math | info | content-complete | 0 / 0 |
| ce-msc-1404-91 | 22 | Needs figure | high | human-review-required | 1 / 0 |
| ce-msc-1404-92 | 22 | Needs figure | high | human-review-required | 1 / 0 |
| ce-msc-1404-93 | 22 | Needs figure | high | human-review-required | 2 / 0 |
| ce-msc-1404-94 | 22 | Needs figure | high | human-review-required | 1 / 0 |
| ce-msc-1404-95 | 23 | Needs figure | high | human-review-required | 1 / 0 |
| ce-msc-1404-96 | 23 | Complete text/math | info | content-complete | 0 / 0 |
| ce-msc-1404-97 | 23 | Complete text/math | info | content-complete | 0 / 0 |
| ce-msc-1404-98 | 23 | Complete text/math | info | content-complete | 0 / 0 |
| ce-msc-1404-99 | 23 | Complete text/math | info | content-complete | 0 / 0 |
| ce-msc-1404-100 | 23 | Complete text/math | info | content-complete | 0 / 0 |
| ce-msc-1404-101 | 24 | Complete text/math | info | content-complete | 0 / 0 |
| ce-msc-1404-102 | 24 | Complete text/math | info | content-complete | 0 / 0 |
| ce-msc-1404-103 | 24 | Complete text/math | info | content-complete | 0 / 0 |
| ce-msc-1404-104 | 24 | Complete text/math | info | content-complete | 0 / 0 |
| ce-msc-1404-105 | 24 | Complete text/math | info | content-complete | 0 / 0 |
| ce-msc-1404-106 | 24 | Complete text/math | info | content-complete | 0 / 0 |
| ce-msc-1404-107 | 24 | Complete text/math | info | content-complete | 0 / 0 |
| ce-msc-1404-108 | 25 | Complete text/math | info | content-complete | 0 / 0 |
| ce-msc-1404-109 | 25 | Complete text/math | info | human-review-required | 0 / 0 |
| ce-msc-1404-110 | 25 | Complete text/math | info | content-complete | 0 / 0 |
| ce-msc-1404-111 | 25 | Complete text/math | info | content-complete | 0 / 0 |
| ce-msc-1404-112 | 25 | Uncertain, requiring human review | medium | human-review-required | 0 / 0 |
| ce-msc-1404-113 | 26 | Needs HTML table | high | human-review-required | 0 / 1 |
| ce-msc-1404-114 | 26 | Complete text/math | info | content-complete | 0 / 0 |
| ce-msc-1404-115 | 26 | Complete text/math | info | content-complete | 0 / 0 |
