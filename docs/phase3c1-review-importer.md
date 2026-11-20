# Phase 3C.1 — Generic Review Studio candidate importer

Completed 2026-11-18. Scope: importing source-traced OCR candidates into editable drafts.
No segmentation, answer-key OCR, receiving-platform, or holdout evaluation work was performed.
No holdout annotations were inspected or used.

## Results

| Gate | Result | Evidence |
| --- | --- | --- |
| Generic exam initialization | PASS | Field/level/year/booklet/PDF manifest; synthetic `it/phd/1410/B` tests, optional key reference |
| Real 1405 import | PASS | 106 candidates, all 400 existing option objects, 133 unique immutable image references |
| Source fidelity | PASS | Candidate document copied byte-for-byte; raw candidate payloads, fragment coordinates, warnings, confidence signals and source checksums retained |
| Incomplete drafts | PASS | Nullable numbers and sparse explicit option slots survive save/restart; no generated option or answer values |
| Repeat/conflicting imports | PASS | Repeat: 106 unchanged, 0 committed; changed payload under an existing candidate ID is a conflict, including reviewed records |
| Failure recovery | PASS | Injected copy failure and transaction failure after inserts leave zero partially visible candidates; retry succeeds |
| Draft export compatibility | PASS | 25 structurally eligible rows packaged and validated; 81 incomplete/duplicate-number candidates explicitly excluded and retained |
| Desktop/mobile | PASS | Real browser at 1440×1000 and 390×844; source loaded, no duplicate reference images in preview, three-option draft remains three options after save/reload |
| Regression suite | PASS | 194 passed, 3 skipped; final importer rerun 15 passed after the MathJax escaping correction |
| Ruff | PASS | `ruff check .`: all checks passed |
| Protected data | PASS | 347 existing file hashes checked; all 1404 review tables logically unchanged; no unexpected file changes |
| PostgreSQL tests | NOT TESTED | Three tests skipped because `TEST_DATABASE_URL` was not configured; this importer uses the established local SQLite review store |
| Academic/content accuracy | NOT VERIFIED | Import and structural validation confer no OCR, numbering, option-association, formula, figure or answer correctness |

The final small escaping change was followed by the affected 15-test importer suite; the full
194-test regression run preceded that change. Existing 1405 OCR contains no explicit MathJax
spans, so that correction changes no imported source records.

The real workspace has 105 unreviewed records and one draft saved by the automated browser
save/resume check. Its reviewer notes explicitly identify this as a UI check. Its question
text, option payloads, detected number and answers were not edited. There are **zero approvals**.

## Interface audit and implementation

- Input: `question-candidates/1`, using the existing Phase 3B.4 `release-03/candidates.json`.
  Top-level source PDF SHA-256 must match the initialized exam. Question/page/option boxes
  are checked in PDF points; referenced image checksums and readability are checked before commit.
- Persistence: existing `ReviewStore`, `reviews`, `history`, optimistic revisions and
  `phase2b_state`/`phase2b_history` content tools are reused. Two additive tables,
  `candidate_sources` and `candidate_imports`, retain immutable inputs and import receipts
  in the **new workspace only**. Legacy 1404 storage is not migrated or rewritten.
- Internal draft additions: `candidate_id` and `option_positions`. `number` can be null;
  options are the actual observed entries, including empty/unreadable entries or duplicate
  slots when present. These internal additions never extend the official content contract.
- The original arbitrary candidate ID is immutable. A deterministic SHA-256-derived internal
  workspace ID supports arbitrary labels safely in URLs and paths. Neither identifier is
  inferred from, or substituted for, the printed exam question number. Number corrections
  retain the same draft identity and append review history.
- OCR prose is HTML-escaped and newlines become `<br>` for the established editor. Explicit
  MathJax spans preserve literal comparisons. The exact raw OCR strings and all original
  payload fields remain available in the immutable original/provenance record and archived
  input document. Existing safe preview and contract validation remain in force.
- `source/exam.json` describes metadata and content-addressed immutable PDF/key references.
  `source/files/` holds copied source evidence and exact input JSON. Full-resolution page
  references may exceed 1200px; only explicitly created **content crops** are limited to 1200px.
- Source crops/pages remain reference-panel assets. They are never automatically promoted to
  `images` or `{{img:n}}` content. The existing audited crop tool creates genuine content
  figures, stable relative paths and editable alt provenance after explicit reviewer action.
- Optional `--official-key` archives a reference without applying, authenticating or verifying
  any answers. Imported answers remain `[]`, `key_status: unresolved`. No key OCR or matching
  is implemented.
- The existing CONTENT_STANDARD validator and packager are reused. Imported exams do not
  inherit the unrelated historical 1404 visual audit merely because their number/year match.
  Their source content remains explicitly unverified.

## Safety and recovery

Initialization refuses every existing target directory. A new workspace is staged and then
renamed into place; existing exam workspaces are never reset.

Import validates the complete input before publishing. Identical IDs/payloads are no-ops;
changed existing payloads are conflicts, and block the entire batch. Duplicate detected
numbers are reported as unverified OCR evidence rather than treated as candidate identities.
All candidates with a duplicate current printed number are excluded from normal draft export.

Evidence is prepared as immutable, content-addressed files before one SQLite transaction
publishes the batch and its receipt. An error rolls back all candidate inserts. Failed receipts
and unreferenced files are retained for inspection. `recovery` lists committed/failed batches
and orphaned files; it deletes nothing. Correct the reported cause, repeat dry-run, then retry.
Successful batches are not automatically undone, and reimport never overwrites subsequent edits.
An interrupted initialization can leave an unpublished `.initializing-*` directory; use a new
workspace path rather than overwriting or manually promoting partial state.

Dry-run changes no source, registry, review or history data. SQLite may create transient WAL
locking sidecars while reading an active WAL database; these are not imported records.

## Reproducible commands

From `D:\Test Engine`, the actual initialization/import commands were:

```powershell
.\.venv\Scripts\python.exe -m konkur.review.import_cli init --workspace data/review-studio/1405-candidates-phase3c1 --field ce --level msc --year 1405 --booklet-type A --source-pdf data/raw/1405/exam.pdf
.\.venv\Scripts\python.exe -m konkur.review.import_cli import --workspace data/review-studio/1405-candidates-phase3c1 --candidates data/benchmarks/1405-phase3b4-20261111/release-03/candidates.json --dry-run
.\.venv\Scripts\python.exe -m konkur.review.import_cli import --workspace data/review-studio/1405-candidates-phase3c1 --candidates data/benchmarks/1405-phase3b4-20261111/release-03/candidates.json
.\.venv\Scripts\python.exe -m konkur.review.import_cli recovery --workspace data/review-studio/1405-candidates-phase3c1
```

The source cover page shows control code `135A`; booklet type A was read from that source,
not inferred from annotation IDs. The generic CLI requires explicit metadata for each new exam.
Repeating `init` is intentionally rejected. Repeating the `import` command is safe and was tested.

Launch or resume the imported exam:

```powershell
.\.venv\Scripts\python.exe -m konkur.review --workspace data/review-studio/1405-candidates-phase3c1 --port 8899
```

Open <http://127.0.0.1:8899>. Windows refused binding 8766; 8899 was used successfully.
The default historical launch command remains unchanged. Stop/restart only this new server
when updating its code. No unrelated service was stopped or modified.

For another exam, use a **new** `--workspace`, its explicit metadata and its own source PDF.
Optionally add `--official-key <local-file>` at initialization for an immutable reference only.
Use the same importer with that exam's `question-candidates/1` JSON. Registry refresh on each
request exposes newly committed imports without rebuilding the UI.

Review incomplete records using the content-status filter. Edit the printed number, statement
and observed option rows; add/remove rows only after inspecting the source. Source boxes,
original OCR, warnings and checksums appear in the original record. Saving a draft does not
require four options. Verification and export require distinct, nonempty slots 1–4, valid
metadata/markup/assets and no duplicate printed identity. Explicit reviewer acknowledgement
and notes are required for verification; no approval is automatic.

Draft packaging through the existing Studio export dialog excludes structurally incomplete
records, listing them in package provenance/validation. All packages retain publication status
`draft`; `explanation: null` remains valid under D-12. Source crops are not export content
images. A reviewed/complete package additionally requires current explicit content approvals.

Tests executed:

```powershell
.\.venv\Scripts\python.exe -m pytest -q --basetemp .cache/pytest-phase3c1-final --junitxml data/benchmarks/1405-phase3c1-20261118/pytest-final.xml
.\.venv\Scripts\python.exe -m pytest tests/test_candidate_import.py -q --basetemp .cache/pytest-phase3c1-import-final --junitxml data/benchmarks/1405-phase3c1-20261118/pytest-importer.xml
.\.venv\Scripts\ruff.exe check .
```

FastAPI TestClient required local socket access outside the default restricted execution sandbox.
The suite reports one existing Starlette/AnyIO deprecation warning.

## Evidence and changed files

Evidence directory: `D:\Test Engine\data\benchmarks\1405-phase3c1-20261118`.

- `initialization.json`, `dry-run.json`, `import.json`, `repeat-import.json`, `recovery.json`
- `workspace-diagnostics.json`: every candidate's eligibility errors, source spans/references,
  detected/current numbers, option slots and review status
- `draft-package-evidence.json`: actual 25-row package validation, exclusions, ZIP path/checksum
- `pytest-final.xml`, `pytest-importer.xml`, `ruff.txt`
- `browser-evidence.json`, `live-api-check.json`: observed responsive/save-reload checks,
  unchanged academic fields, and the restarted server's health/metadata/counts
- `preservation-before.json`, `preservation-result.json`: protected file hashes and complete
  logical 1404 review-table comparison
- `desktop-preview.jpg`, `mobile-preview.jpg`: observed viewport screenshots; the desktop
  source/reference panel and content preview are separate

New files:

- `src/konkur/review/candidates.py`
- `src/konkur/review/candidate_schemas.py`
- `src/konkur/review/candidate_content.py`
- `src/konkur/review/import_cli.py`
- `tests/test_candidate_import.py`
- this report

Updated existing files:

- `src/konkur/review/app.py`: generic source selection, metadata/diagnostic API and draft saves
- `src/konkur/review/source.py`, `store.py`: source-adapter provenance lookup
- `src/konkur/review/content.py`: reusable crop prefix and eligibility-aware package selection
- `src/konkur/review/contract.py`: optional source-audit applicability, default legacy behavior retained
- `src/konkur/review/static/index.html`, `studio.js`, `studio.css`: generic metadata, editable
  numbers, sparse option rows, reference panels and export exclusion messages

No dependency changes, production database migration, authored-ID contract extension or
receiving-platform change was introduced.

## Remaining work and limits

The importer is complete for this phase. The 81 excluded candidates still need review of
missing/duplicate numbers, statements, option slots, empty OCR payloads or malformed content.
The 25 structurally eligible drafts also require academic review: structural eligibility is
not source completeness. Mathematical OCR errors, misplaced shared contexts, reading order and
missing genuine figures remain pipeline/reviewer issues and were not silently corrected here.

The importer accepts the existing versioned candidate schema and PNG/WebP reference images;
it does not generate missing source previews. It rejects inputs lacking usable source evidence
with explicit diagnostics. Changed upstream candidate versions belong in a separate workspace
or require deliberate manual reconciliation; importing never replaces a saved record.

Next step: use this workspace to review/correct source-traced drafts and attach genuine figures.
Keep any future extraction-quality or holdout evaluation independent. Answer-key OCR/matching
and unrelated importer/exporter features remain outside this phase.
