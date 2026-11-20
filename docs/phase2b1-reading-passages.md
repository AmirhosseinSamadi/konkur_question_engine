# Phase 2B.1: Reading passages 2 and 3

Completed 2026-11-08, Asia/Tehran. **Implementation and diagnostic verification: PASS. Content status: unverified draft; independent reviewer approval is pending.** No questions or answer keys were approved.

## Source and transcription

Original booklet: `C:\Users\p Lenovo\Downloads\Q335C.pdf`, 28 physical pages, booklet 335C. Its SHA-256 is `77571882b3b42565f82e7bc67fefd3ee42b6dacb39a0a8ed77b95ccb823d9e06`. It was opened read-only. The relevant pages are image scans with no native extracted text. The existing immutable handoff images remain the Studio references.

| Canonical group | Questions | Complete passage location | Associated question/reference pages | Paragraphs | Status |
| --- | --- | --- | --- | --- | --- |
| `1404-reading-passage-2` | 16-20 | PDF/printed page 4, `page_04.png` | 4-5 | 2 | Draft, revision 1 |
| `1404-reading-passage-3` | 21-25 | PDF/printed page 5, `page_05.png` | 5-6 | 3 | Draft, revision 1 |

Both passages were manually transcribed from the handoff scans, then visually compared against enlarged 240-DPI detail renders from the original PDF. The transcriber and visual checker were the same assistant: this is **not independent verification or ground truth**. Source-page renders/details and before/after evidence are in `data/phase2b1-evidence/20261108/`.

Saved transcription fixtures and provenance:

- `examples/review/1404-reading-2.draft.html` and `1404-reading-2.provenance.json`
- `examples/review/1404-reading-3.draft.html` and `1404-reading-3.provenance.json`

Headings retain bold/italic/underline markup; paragraphs use `<br><br>`. Printed line wrapping and justification spaces are normalized, without paraphrasing. Curly quotation marks and apostrophes, punctuation, capitalization, compound hyphens, and the underlined **required** are retained. Passage 3 retains insertion markers **[1], [2], [3], [4]** exactly in order. Its printed line-ending `error-` followed by `correction` becomes `error-correction`, preserving the hyphen. The periods inside the quotes in “coherence time.” and “fidelity.” remain inside. Adjacent question statements are excluded.

**Uncertain/unreadable text identified: none.** Printed historical assertions, grammar, and the phrase “path to the planet Mars” were retained without correction. An independent reviewer must still compare the entire Passage 2 on PDF/printed page **4** and Passage 3 on page **5**. Pages **5** and **6** additionally establish group boundaries and the question interpreting [1]-[4]. These exact pages remain the manual-review scope; no correctness score or approval is claimed.

## Persistence, preview and export

The existing shared-passage API saved one canonical record per group with `status: draft` and an explicit non-approval reviewer attribution. Each group has exactly one new audit event. The existing question-specific records were not saved or modified.

All five exported strings within each group are byte-for-byte identical UTF-8, including markup and file newlines:

| Group | UTF-8 passage SHA-256 | Language |
| --- | --- | --- |
| Passage 2 | `c7e4f5b71e9bf8632a0fd25440d1644009e931d19887ef97e9aa0477c63b12be` | `english` |
| Passage 3 | `29fc67ab2c6536397a22206abfd261c0e995df4be180fd13af99ac247785ef76` | `english` |

A small general preview correction retains an expandable full-page fallback while canonical text is **unverified**. Explicit passage verification hides those preview pages; the reference panel remains unchanged. Genuine context figures remain visible in both states. Extracting context figures uses the existing safe renderer, excluding math/code literals and blocked HTML containers. No new UI system or ingestion pipeline was introduced.

**The two real passages were never set to verified.** Approved-state rendering was tested only in a clearly labeled disposable test workspace.

New validated package (older packages retained):

`data/review-studio/1404/packages/content-20261108T141010Z-044774979c68.zip`

SHA-256: `bc16d579ecbc8b8690b042b83c39ed52b7a8a0f3cd490d8424d3ad89c35c158e`.

All **115** records pass the current exporter/validator. All 115 remain draft imports under D-12 (`explanation: null`). Known source-content warnings remain; structural validity is not academic approval. Comparing with the preceding package shows that only `passage` differs for Q16-25. Every other field, stable identity, official answer, option, genuine image and prior passage value is unchanged. All ten target questions already had `lang: english`; this was preserved and asserted.

## Preservation evidence

`before-workspace.sqlite3` is an independent SQLite backup made before saving. `before-state.json`, `after-state.json`, `live-passage-saves.json`, and `live-final.json` record the comparison.

- **187 immutable file hashes unchanged**, including the original handoff, original PDF, and authoritative import standard.
- Legacy `reviews`, `history`, and workspace tables exactly unchanged.
- Existing Phase 2B states and audit events exactly unchanged, including Passage 1 and the Q69 tree asset.
- Exactly two new passage states and two draft passage audit events.
- Cloze grouping/text and Passage 1 text/status preserved; no answer-key, review-flag, or publication changes.
- No original images overwritten, volumes reset, unrelated services changed, or receiving-platform files modified.

## Executed verification

| Check | Actual result | Evidence |
| --- | --- | --- |
| Full pytest suite, including three new focused tests | **93 passed, 3 skipped**, zero failures | `pytest-full.xml` |
| Focused real-passage persistence/export tests | **3 passed**, included in the 93 above | `pytest-focused-03.xml` |
| Frozen original exporter tests | **11 passed**, zero failures/errors | `legacy-tests.txt` |
| Expanded content-assets browser suite | **11 checks passed**, zero page errors | `browser-final/browser-results.json` |
| Existing rendering browser regressions | **27 checks passed**, zero page errors | `render-regression/browser-results.json` |
| Real-workspace Q16/Q21, desktop 1600px/mobile 390px | **PASS**, read-only checks | `live-browser.json` |
| Ruff lint and formatting | **PASS**, 61 Python files formatted | `checks.json` |
| JavaScript syntax, preview/studio scripts | **PASS** | `checks.json` |
| PostgreSQL-only tests | **NOT TESTED**, three skipped; no PostgreSQL result claimed for this task | `pytest-full.xml` |
| Independent transcription approval | **PENDING**; intentionally unverified | Canonical draft status and provenance |

Commands were run from `D:\Test Engine`:

```powershell
.\.venv\Scripts\python.exe -m pytest -q --basetemp .cache/phase2b1-full-tests --junitxml data/phase2b1-evidence/20261108/pytest-full.xml
.\.cache\review-browser-env\Scripts\python.exe scripts/test_phase2b_browser.py --output data/phase2b1-evidence/20261108/browser-final
.\.cache\review-browser-env\Scripts\python.exe scripts/test_review_preview.py --output data/phase2b1-evidence/20261108/render-regression
.\.venv\Scripts\ruff.exe check .
.\.venv\Scripts\ruff.exe format --check .
node --check src/konkur/review/static/preview.js
node --check src/konkur/review/static/studio.js
```

The original exporter tests ran with `-B` and a task-owned temporary directory to keep the handoff immutable. An initial restricted-environment run stalled and the original tests initially encountered temporary-directory cleanup permissions; successful runs used an accessible local environment/directory. The first expanded browser run exposed a test-variable naming error, corrected before the final successful run. Earlier evidence is retained. No application/content defect was concealed by those reruns. The full pytest run reports one existing Starlette/AnyIO deprecation warning.

## Before/after screenshots

These show the real `data/review-studio/1404` workspace. The after images show the saved draft with its source-fallback disclosure collapsed; browser assertions also expanded it and loaded both original pages. Screenshots do not imply independent content approval.

| Question | Before desktop | After desktop | Before mobile | After mobile |
| --- | --- | --- | --- | --- |
| 16 | [Before](../data/phase2b1-evidence/20261108/q16-before-desktop-preview.png) | [After](../data/phase2b1-evidence/20261108/q16-after-desktop-preview.png) | [Before](../data/phase2b1-evidence/20261108/q16-before-mobile-preview.png) | [After](../data/phase2b1-evidence/20261108/q16-after-mobile-preview.png) |
| 21 | [Before](../data/phase2b1-evidence/20261108/q21-before-desktop-preview.png) | [After](../data/phase2b1-evidence/20261108/q21-after-desktop-preview.png) | [Before](../data/phase2b1-evidence/20261108/q21-before-mobile-preview.png) | [After](../data/phase2b1-evidence/20261108/q21-after-mobile-preview.png) |

Full-window screenshots are retained alongside the preview captures. The enlarged original-source crops are `passage-2-source-detail.png` and `passage-3-source-detail.png`.

## Changed files and next step

- `src/konkur/review/static/preview.js`: safe role-based context-figure selection.
- `src/konkur/review/static/studio.js`: retain page fallback until explicit passage verification; retain genuine figures.
- `scripts/test_phase2b_browser.py`: real draft fixtures, equality, reload/restart, desktop/mobile, safe figure and approved-state regression checks in disposable workspaces.
- `tests/test_reading_passages.py`: canonical persistence, untouched question/review data, all-group export equality and original validator compatibility.
- Four Reading 2/3 HTML/provenance fixture files listed above.
- `docs/phase2b-content-assets.md`: current workflow/status.
- This report, new evidence/backup/export artifacts, and the two canonical draft records/audit events in the local review database.

The existing Studio remains at <http://127.0.0.1:8765>. If stopped, launch with `.\.venv\Scripts\python.exe -m konkur.review` from the repository. Open Q16 or Q21, expand **تصاویر محتوا و متن مشترک**, and compare the canonical text with the retained originals. The next step is **independent reviewer comparison and explicit passage approval**, particularly checking underlining, punctuation and insertion-marker placement. No additional extraction feature is needed for this task.
