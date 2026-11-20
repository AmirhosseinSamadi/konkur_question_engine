# Konkur Review Studio

The current UI uses the [Phase 2B content standard, crop tools and shared-passage editor](phase2b-content-assets.md).
That guide supersedes the legacy export-format discussion below. Historical exports/API callers remain supported;
the original handoff and existing review history are retained. The launch command is unchanged.

Local-first Persian RTL review of the 115-question Computer Engineering MSc 1404 handoff. This is an extraction/review/delivery tool. It does not implement the educational platform, OCR, question segmentation, Supabase integration or student features.

## Launch

From `D:\Test Engine`:

```powershell
.\.venv\Scripts\python.exe -m konkur.review
```

Open <http://127.0.0.1:8765>. Stop the foreground server with Ctrl+C. No Docker, PostgreSQL migration, Node build or extra Python runtime dependencies are required. On a fresh checkout, install the existing locked project dependencies with `uv sync --locked` first, and supply the unchanged handoff directory described below. The pinned MathJax 3.2.2 renderer, safe extension and Apache license are included under `src/konkur/review/static/vendor/`; runtime needs no external network or CDN. Source/version/checksums are recorded in its manifest.

Optional paths and port:

```powershell
.\.venv\Scripts\python.exe -m konkur.review `
  --handoff data/handoff/1404/Konkur1404_Phase1 `
  --workspace data/review-studio/1404 --port 8765
```

The equivalent app factory for development is `uvicorn konkur.review.app:create_app --factory --host 127.0.0.1 --port 8765`. It reads `KONKUR_REVIEW_HANDOFF` and `KONKUR_REVIEW_DIR` when supplied. The module launcher uses its explicit arguments/defaults. Always bind to loopback; this single-user local application has no authentication and is not a network deployment.

## Review workflow

1. Browse all 115 questions, search text/number, or filter by source subject, year, status and known flags. Progress counts only current verified reviews. Next-unreviewed visits the next question whose current state is not verified.
2. Compare the original crop on the left with the structured editor on the right. Open source images separately or zoom them. Questions 11–25 also expose their original shared-passage page images. On narrow screens panels stack without reversing Persian text direction.
3. Enter your reviewer name. Edit the statement, four options, code, explanation, note, chapter or context. Missing chapters/explanations stay empty; the tool infers none. Preview safe markup and MathJax `\(...\)` / `\[...\]` separately. The original exchange/source record remains read-only.
4. Save a draft, mark needs review, or explicitly verify. Drafts may contain incomplete option text, malformed math or unsafe markup for correction; they remain unpublishable. The identity, four-option slot count, supplied official answer, asset list and required image dependencies cannot change.
5. Known flags remain visible even after verification. Q31/Q79/Q112 and passage-dependent Q11–25 require flag acknowledgement and reviewer notes. This records the reviewer's decision; the software does not resolve the content or authenticate the supplied answer key.
6. Verification is a review decision, separate from structural validity. Any later edit/autosave becomes a draft and needs explicit verification again. Q31 always retains supplied official answer 3 and conflict status. For other official keys, disagreement can change status to conflict while preserving the supplied answer; document the independent result in notes/explanation.

Autosave runs after a short pause when a reviewer name is present. The save indicator distinguishes pending changes, successful persistence, invalid saved drafts and errors. A per-question local recovery copy is written before network saves. Reloading with an unsaved local copy requires explicit restore/discard. Failed saves block navigation; closing a dirty tab prompts the browser to warn. Local-storage failure is visibly reported. Browser-private storage is not a backup for the review database.

Concurrent tabs use optimistic revisions. A stale save returns 409 and leaves local input intact. Compare the latest server snapshot, then explicitly apply the local version as a new draft, or discard it and load the server version. Neither path silently wins a conflict. Review history retains every committed snapshot with reviewer, UTC time, revision, decision and notes. Ctrl+S saves a draft; Alt+Left/Right navigates; Alt+N goes to the next not-yet-verified question.

## Storage and preservation

- Immutable input: `data/handoff/1404/Konkur1404_Phase1/`. The loader checks all 184 handoff manifest entries before importing the handoff exporter and verifies source images as served. Export rechecks the handoff. A changed source refuses to load/export rather than silently rebasing edits.
- Reviews: `data/review-studio/1404/reviews.sqlite3`, with separate workspace, current review and append-only history tables. Writes to current state and history commit together or roll back together. The database pins the handoff fingerprint and workspace schema version.
- Releases: `data/review-studio/1404/exports/<UTC-version>-<random-id>/` plus a ZIP beside it. Output names are unique. Failed/incomplete outputs are retained for diagnosis and cannot be downloaded as completed ZIPs.
- Existing production ingestion tables, Alembic migrations, API routes, canonical questions and the 1405 OCR benchmark are untouched. The Studio has no connection to the production PostgreSQL database.

Back up the immutable handoff and review workspace together. Stop the Studio before copying the SQLite database; if copying a running workspace, use a SQLite-consistent backup rather than copying only the main file while WAL writes are active. Browser recovery storage is separate and machine/browser-specific. No review is populated or approved in the default user workspace by automated tests.

## Export

The interface supports two explicit scopes:

- **Reviewed subset:** at least one currently verified record; only current verified snapshots are included. Drafts, needs-review and unreviewed records are excluded, with excluded IDs recorded.
- **Complete:** all 115 must currently be verified. A valid source handoff alone does not satisfy this requirement.

The unchanged handoff `tools/engine.py` first reproduces an archive-selected baseline in a fresh directory. The Studio then applies the selected approved snapshots, uses its existing `mathjax()` conversion for paired dollar delimiters (never code), and calls the existing `validate()` on the release scope and copied assets. An additional safety/provenance gate blocks active HTML/TeX and lost source dependencies. Invalid releases are refused while drafts remain saved.

Import **only `exchange.import-ready.json` and `books/`**. Exchange fields remain `field, level, year, number, chapter, text, code, options, answer, key_status, explanation, note, ctx, images`. Asset paths retain `books/1404/...`. The versioned package includes `validation.json`, checksums, original source provenance, input/asset manifests, approved reviewer snapshots and history. `baseline.*`, quality and original provenance files describe the original full handoff and are evidence, not the reviewed subset. The package README states this scope explicitly.

Structural validation cannot prove transcription, formula correctness, option clarity or answer-key authenticity. Review flags are never automatically resolved by the validator. Original key values are protected even when an independent calculation differs.

The generated ZIP is always saved locally and its path is shown beside the download link. On this host, IDM Advanced Integration intercepted direct Chrome ZIP downloads with a synthetic 204 response. No IDM/browser settings were changed. Use the displayed local ZIP if a download manager intercepts the link; the full download is independently checked in an isolated Chromium browser.

## Tests

```powershell
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\ruff.exe check .
.\.venv\Scripts\ruff.exe format --check .
.\.venv\Scripts\python.exe scripts/export_contracts.py --check
.\.venv\Scripts\python.exe -B -m unittest discover `
  -s data/handoff/1404/Konkur1404_Phase1/tools -p test_engine.py -v
```

The Studio test module requires this local handoff to be present; it intentionally fails if the required dataset is missing. Tests save synthetic reviewer decisions only in temporary workspaces and never represent human content approval. The existing PostgreSQL-only tests still require `TEST_DATABASE_URL`; they skip explicitly in the default SQLite run.

Optional real-browser checks use a separate environment and fresh output directory:

```powershell
uv venv .cache/review-browser-env --python .venv/Scripts/python.exe
uv pip install --python .cache/review-browser-env/Scripts/python.exe playwright==1.56.0
$env:PLAYWRIGHT_BROWSERS_PATH = 'D:\Test Engine\.cache\review-browser-binaries'
.\.cache\review-browser-env\Scripts\python.exe -m playwright install chromium --only-shell
.\.cache\review-browser-env\Scripts\python.exe scripts/test_review_browser.py `
  --browser .cache/review-browser-binaries/chromium_headless_shell-1194/chrome-win/headless_shell.exe `
  --output data/review-studio-evidence/new-browser-run
```

The script launches only its own loopback test server, test workspace and hidden browser. It tests all PNG decodes, editing/autosave/reload, network-failure recovery, revision conflict/rebase, local math and inert script rendering, status transitions/history, reviewed export/download, keyboard navigation, responsive RTL layout and actual server-process restart. It retains screenshots, logs, result JSON and a clearly marked TEST-ONLY package. It never sets review state in the default workspace.

## Actual acceptance evidence

Final counts and launch evidence are recorded after verification in `docs/review-studio-acceptance.md`. The pre-implementation audit is in [review-studio-audit.md](review-studio-audit.md).

## Limits and next step

The current source adapter is deliberately specific to the inspected 1404 handoff and validates its full checksum manifest. This is a single-user, one-workspace local application, without distributed collaboration or schema migration tooling. New datasets need a reviewed source adapter; do not rename a different dataset to bypass source guards. Rich preview supports a small safe HTML subset and restricted MathJax packages, not arbitrary HTML/TeX extensions. Images are retained read-only; image cropping/upload is outside this scope. Keep independent calculations in notes and human-review flagged records before delivery.

Next, perform actual human review of Q31, Q79, Q112 and passage-dependent Q11–25, then export a small reviewed subset for the receiving developer to check against their importer. Their live educational-platform importer is not available in this repository and has not been verified here.
