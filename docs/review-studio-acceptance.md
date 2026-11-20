# Review Studio acceptance

Date: 2026-11-07, Asia/Tehran. **Decision: PASS for the requested local Review Studio.** This decision covers software behavior, preservation and export compatibility with the supplied validator. It is not content approval or independent authentication of the answer key.

The Studio is running at <http://127.0.0.1:8765>. The actual default workspace contains **115 unreviewed questions, 0 drafts, 0 needs-review and 0 verified**. Automated review decisions and generated test releases exist only in isolated, clearly marked test workspaces.

## Acceptance gates actually verified

| Gate | Status | Evidence |
| --- | --- | --- |
| Local launch | PASS | Live loopback server, `/health` returns OK and 115 questions; actual Q31 preview captured. |
| Browse all 115 | PASS | API count, unique stable identities and browser list; search/status/flag filters, navigation and keyboard shortcuts exercised. |
| Original images | PASS | Chromium decoded all 115 original question PNGs. Side-by-side left image/right editor inspected; source-page passage images retained. |
| Persistence across restarts | PASS | Draft reload, database reopen, and actual server-process restart retain edited content and current review status. |
| Flagged questions identifiable | PASS | 18 flagged questions: Q31, Q79, Q112, and Q11–25. Explicit acknowledgement/notes required for flagged verification; flags remain visible afterward. |
| Reviewed record through existing exporter | PASS | Unchanged handoff `engine.export()` runs with explicit archive selection; approved test overlay applied in an isolated release. Draft edits excluded. |
| Existing validator accepts release | PASS | `engine.validate()` accepts the selected record with copied assets; downloaded ZIP extracted/read and matched the generated ZIP hash. Full release correctly blocked until all 115 are verified. |
| Existing functionality intact | PASS | 37 existing pytest tests pass; 20 Studio tests pass. Existing contracts and root dependency lock remain unchanged. |
| Setup and run instructions | PASS | [Review Studio guide](review-studio.md), CLI `python -m konkur.review`, defaults/overrides, backup and export instructions. |

## Verification counts

- Full pytest: **57 passed, 3 skipped, 0 failed** in 22.22 seconds. The 3 skips are existing PostgreSQL-only tests (`TEST_DATABASE_URL` unset), not hidden passes. One pre-existing Starlette/AnyIO deprecation warning remains.
- New Studio tests: **20 passed**, included in the total above. Coverage includes all records/crops, persistence/status/history, flags, official answers, four-option validation, preserved dependencies, stale/concurrent writes, atomic rollback on audit failure, invalid drafts, active-content rejection, exporter integration, read-only handoff loading and local host/origin safeguards.
- Handoff unittest suite: **11 passed**, run with `python -B` to avoid writing bytecode into the immutable handoff.
- Isolated Chromium browser: **13 checks passed**. Real ZIP download, all 115 image decodes, save/reload, simulated network failure/recovery, stale-tab conflict/manual comparison/rebase, MathJax SVG/inert script preview, history/status changes, filters, keyboard shortcuts, 390px RTL layout and actual server restart were executed. No page JavaScript errors or external page requests occurred.
- A separate delayed-navigation regression also passed: Ctrl+S during loading cannot demote/save the previous question or mix question identities. Input controls are disabled while the requested question loads; saves retain the list scroll position and navigation brings the active row into view.
- Ruff: **PASS**; all 52 Python files formatted. JavaScript syntax checks: **PASS**. Existing generated contracts: **current**. `uv lock --check --offline`: **PASS**, no root dependency/lockfile changes.
- Preservation: all **184 handoff manifest entries unchanged**, no bytecode cache left in the handoff, all **23 protected production source/configuration/migration hashes unchanged** against the existing preservation baseline. Original records/images remain read-only. The Studio opens only its own SQLite database; no production PostgreSQL writes or schema changes occur.

No new PostgreSQL integration claim is made: this change adds an isolated local SQLite review workspace, not a PostgreSQL feature. Full pytest uses the documented default migrated SQLite fixtures; the previously accepted Phase 1 PostgreSQL result is not rerun or relabeled here.

## Evidence

- [Full final pytest XML](../data/review-studio-evidence/20261107/full-pytest-final.xml).
- [Final browser results](../data/review-studio-evidence/20261107/browser-release/browser-results.json), [desktop](../data/review-studio-evidence/20261107/browser-release/desktop.png), [flagged Q31](../data/review-studio-evidence/20261107/browser-release/flagged-q31.png), [mobile](../data/review-studio-evidence/20261107/browser-release/mobile.png).
- [Live user-workspace verification](../data/review-studio-evidence/20261107/live-verification-final.json) and [actual live preview](../data/review-studio-evidence/20261107/live-review-studio-final.png).
- [Delayed-navigation regression](../data/review-studio-evidence/20261107/loading-shortcut/results.json) and [Chrome/IDM download diagnostics](../data/review-studio-evidence/20261107/download-environment.json).
- [Preservation checks and changed-file inventory](../data/review-studio-evidence/20261107/preservation.json).
- [TEST-ONLY downloaded package](../data/review-studio-evidence/20261107/browser-release/TEST-ONLY-reviewed-package.zip). Its review decisions are automated fixtures, not human approval; never deliver this test package as reviewed exam content.

Earlier attempts remain available for diagnosis. The first restricted test run stalled on local socket access and was stopped by identifying only its own test processes; the rerun completed. The first two installed-Chrome browser runs passed eight workflow groups but could not finish direct ZIP downloads. Diagnostics identified a synthetic HTTP 204 response with `Intercepted by the IDM Advanced Integration`; ordinary local HTTP received the complete 32,742,291-byte package with matching checksum. Disabling range advertisement did not solve it and that experimental change was reverted. The final isolated Chromium browser downloaded the complete package successfully. No IDM policies, unrelated browser settings or services were modified. The UI also shows the local saved ZIP path.

During development, normal Python imports/tests generated two bytecode files in the handoff's tools cache. Only those newly generated cache files were removed. The loader now compiles the checksum-verified exporter without writing bytecode, and a regression test confirms that loading changes no handoff file/mtime. Handoff source/data bytes were not edited.

## Files changed

| Files | Purpose |
| --- | --- |
| `src/konkur/review/app.py`, `__main__.py`, `__init__.py` | Separate local FastAPI app, launcher, asset/download routes and loopback/origin safeguards. |
| `src/konkur/review/source.py` | Read-only handoff adapter, checksum guards, flags, source dependencies and additional rendering/release safety. |
| `src/konkur/review/schemas.py`, `store.py` | Exchange/save validation, isolated SQLite drafts, atomic audit history, revision conflicts and existing-pipeline exports. |
| `src/konkur/review/static/index.html`, `studio.css`, `studio.js`, `math-config.js` | Persian RTL browser/editor, preview, recovery/conflict UI, autosave, history, filters, shortcuts, responsive layout and exports. |
| `src/konkur/review/static/vendor/` | Pinned local MathJax component/safe extension, license and checksum manifest. |
| `tests/test_review_studio.py`, `scripts/test_review_browser.py` | API/integrity/export and real-browser regression checks. |
| `docs/review-studio-audit.md`, `review-studio.md`, `review-studio-acceptance.md`, root `README.md` | Audit, setup/workflow/export guidance, evidence and entry point. |
| `data/review-studio-evidence/20261107/` | Logs, screenshots, test results, isolated test workspaces/packages and preservation evidence; outside the immutable handoff. |

No production ingestion module, migration, existing API schema, original handoff script/data or OCR benchmark was replaced.

## Limits and next action

**NOT TESTED:** real human subject-matter approval, independent official-key authentication and the receiving developer's live importer (not present here). Mathematical rendering is not proof of mathematical correctness. Chapters/explanations were not invented. The application is local/single-user, supports one inspected source adapter, and does not implement arbitrary HTML/TeX extensions, image editing or distributed collaboration.

Chrome downloads on this host may be intercepted by IDM; generated packages remain available at the path shown in the Studio. This environmental limitation does not block creating and validating a local release; full browser downloads pass in the isolated browser.

Recommended next step: use the running Studio to review Q31/Q79/Q112 and shared-passage Q11–25 with an actual reviewer, then send a small approved subset to the receiving developer for importer compatibility checking. Do not use automated test approvals as editorial evidence.
