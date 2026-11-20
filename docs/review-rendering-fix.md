# Preview rendering audit and fix

Date: 2026-11-08, Asia/Tehran. Audit recorded before implementation.

## Root cause

Both presentation information in the stored exchange and the renderer contribute, without evidence that the dependency expressions themselves were corrupted. Live Q112 is revision 0/unreviewed and matches the immutable exchange. Its text has ordinary single-backslash MathJax delimiters and four separate newline-delimited inline expressions: `A\to BCD`, `BC\to DE`, `B\to D`, `D\to A`. The full source crop is also embedded in `text` and `images` because the handoff exporter retained whole-question images for structured figures. The record carries no distinction between a reference crop and an isolated content figure.

The current preview collapses newlines and lets adjacent inline expressions participate in one RTL paragraph. This reverses the visual order of the dependency lines and mixes punctuation/Latin terms with Persian prose. It then displays the whole reference crop again next to the original source panel. The captured [before preview](../data/review-render-evidence/20261108/before/q112-preview.png) demonstrates both defects.

## Small generalizable change

- Keep the exchange record, official answer/options, saved reviews and history untouched. Rendering transformations are ephemeral and never written back or exported.
- Give detail responses derived image roles using the handoff asset manifest/provenance. Full question/page references are distinct from content images; shared-passage pages remain content context. A graph available only in the full source crop stays visible in the source panel with a preview reference link; no inferred graph crop/edges are created.
- Separate sanitized text, math and code rendering. Isolate LTR math/Latin spans inside RTL Persian prose; English prose stays LTR. Preserve mathematical tokens and their original order. Consecutive complete one-per-line dependency expressions are displayed as aligned MathJax rows without changing either side of an arrow.
- Preserve real content images and passage pages, deduplicate repeated references inside the preview, and keep the original image manifest intact for export.
- Continue the safe HTML allowlist and local image allowlist. Do not allow executable HTML/TeX, event attributes or external images. Code is literal LTR text, never MathJax/HTML input.

## Verification plan

Capture before/after desktop and 390px mobile screenshots for Q112, plus formula Q31/Q79, diagram Q43, reading Q11 and English Q2. The actual handoff contains no nonempty `code` fields; use a labelled synthetic code fixture and never claim it was extracted from an exam question. Add regression checks for mixed-direction text, aligned dependency tokens, images/roles, HTML safety and export compatibility. Compare the entire review database logical snapshot and all 184 handoff checksums before/after. Tests use separate workspaces; production review decisions are not changed.

Actual results and changed files will be appended after verification.

## Implemented behavior

The fix lives in a shared pure preview renderer, not in Q112's record or a question-number branch. It tokenizes complete MathJax expressions before parsing HTML in an inert template. Safe DOM nodes are then recreated from the allowlist. Persian prose has RTL base direction; English prose and Latin runs, math wrappers and literal code have isolated LTR direction. Original newlines remain visible. Code is excluded from both HTML execution and MathJax processing.

Consecutive standalone simple dependency expressions use an AMS `aligned` display. Only alignment markers and a display wrapper are added in memory: source expressions, left/right attribute order, arrow command and row order remain available in DOM provenance attributes. Complex/ambiguous expressions are left as their original math instead of being interpreted. The existing local MathJax configuration/packages are unchanged. The official [MathJax v3 typesetting guidance](https://docs.mathjax.org/en/v3.2/advanced/typeset.html) informs the existing serialized typesetting queue.

Derived `presentation.images` metadata is added outside the exchange record in detail responses. Roles come from the existing asset manifest's source mapping: whole-question crops are references; page scans in shared context remain passages; other/unclassified assets default to content. No filename/alt-text heuristic hides a genuine figure. Reference crops become links to the original asset in the preview, while the image/source panel remains unchanged. This preserves the essential Q43 graph without displaying its entire question twice. Existing content images/shared pages are deduplicated only within one preview, across its text/context/options/explanation sections. The original `text`, `ctx`, `images` and exported asset manifest are never rewritten.

## Actual results

**PASS.** The running Studio was refreshed at <http://127.0.0.1:8765> and serves the new presentation metadata. The before/after database logical snapshots match exactly, including workspace identity, current reviews and audit history. Q112's text, four options, official answer 2, key status, review status, revision and notes are unchanged. All 184 immutable handoff file hashes match. No review decision or answer key was automatically verified.

- Full pytest: **63 passed, 3 skipped, 0 failed** (24.71 s). The skips are existing PostgreSQL-only tests; no PostgreSQL pass is claimed. One existing Starlette/AnyIO deprecation warning remains.
- **6 new backend/integration tests** are included above: provenance-driven roles, shared passages, unclassified genuine assets, immutable records/history, API metadata isolation and real Q112 export through the unchanged Phase 1 exporter/validator. Exported Q112 text/options/answer/image references match the original record exactly, including its source image reference.
- Real Chromium 141 browser: **25 checks passed** at **1600×1050** and **390×844**. Q112, Q31, Q79, Q43, Q11 and Q2 were checked. Q112 has four aligned arrow x-coordinates (within 2 pixels), strictly increasing row y-coordinates, exact source-order dependency strings and zero duplicate preview crop images. Formula math has no MathJax error nodes; the original graph remains visible and the shared reading pages still render.
- Synthetic fixtures separately test general dependency recognition, Latin isolation, multiline TeX, literal code/whitespace, genuine/unclassified images, cross-section deduplication and unsafe HTML removal. The handoff has **no populated code fields**; these fixtures are not claimed as real exam code. No JavaScript errors, mutation requests or external requests occurred in the rendering run.
- Ruff and formatting: **PASS** (54 Python files). Both renderer and Studio JavaScript syntax checks: **PASS**. Existing contract generation check: **current**. Root dependency lock check: **PASS**, unchanged.

The first browser attempt captured corrected Q112 but its test navigation changed only the URL fragment, which does not reload this app. It was recorded as a failed test setup and retained under `after-01`; forcing a full navigation corrected the harness. The final `after-02` run passed all 25 checks. No academic content was altered to make a test pass.

## Before/after screenshots

| View | Before | After |
| --- | --- | --- |
| Q112 desktop preview | [Before](../data/review-render-evidence/20261108/before/q112-preview.png) | [After](../data/review-render-evidence/20261108/after-02/q112-desktop-preview.png) |
| Q112 full desktop | [Before](../data/review-render-evidence/20261108/before/q112-desktop.png) | [After](../data/review-render-evidence/20261108/after-02/q112-desktop.png) |
| Q112 full mobile | [Before](../data/review-render-evidence/20261108/before/q112-mobile.png) | [After](../data/review-render-evidence/20261108/after-02/q112-mobile.png) |

Representative after screenshots: [Q31 formula](../data/review-render-evidence/20261108/after-02/q31-desktop-preview.png), [Q79 formula](../data/review-render-evidence/20261108/after-02/q79-mobile-preview.png), [Q43 graph/source panel](../data/review-render-evidence/20261108/after-02/q43-desktop.png), [Q11 reading pages](../data/review-render-evidence/20261108/after-02/q11-mobile-preview.png), [Q2 English](../data/review-render-evidence/20261108/after-02/q2-desktop-preview.png), [labelled synthetic fixtures](../data/review-render-evidence/20261108/after-02/synthetic-code-and-safety-fixtures.png).

Machine-readable evidence: [verification/preservation](../data/review-render-evidence/20261108/verification.json), [pytest XML](../data/review-render-evidence/20261108/pytest.xml), [browser results](../data/review-render-evidence/20261108/after-02/browser-results.json), [per-page metrics](../data/review-render-evidence/20261108/after-02/page-metrics.json). The before database backup/logical snapshot are retained separately in the evidence directory; they were not restored over the user database.

## Changed files

- `src/konkur/review/static/preview.js`: shared safe text/math/code/image renderer (new).
- `src/konkur/review/static/studio.js`: preview integration only; save/review/history logic unchanged.
- `src/konkur/review/static/studio.css`: LTR isolation, aligned dependencies, safe overflow, code whitespace and option layout.
- `src/konkur/review/static/index.html`: load the shared local renderer.
- `src/konkur/review/source.py`: derived provenance-based presentation roles.
- `src/konkur/review/store.py`: expose presentation metadata in detail responses, outside persisted records.
- `tests/test_review_presentation.py`: six preservation/metadata/export tests (new).
- `tests/browser/preview-fixtures.js`: reusable browser rendering/safety fixtures (new).
- `scripts/test_review_preview.py`: read-only desktop/mobile screenshots and browser assertions (new).
- `docs/review-rendering-fix.md`: audit, architecture, results and screenshots (this report).

Reproduce with the existing separate browser environment:

```powershell
.\.venv\Scripts\python.exe -m pytest tests/test_review_presentation.py -q
.\.cache\review-browser-env\Scripts\python.exe scripts/test_review_preview.py `
  --output data/review-render-evidence/new-run
```

Use a new output directory. The browser script creates only its own test workspace/server and blocks all review mutations. Reload any already-open Studio tab to receive the new local scripts and metadata. This verifies presentation and structural compatibility, not the independent academic correctness of Q112's disputed options.
