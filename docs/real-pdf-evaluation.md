# Real-PDF evaluation workflow (Phase 1 only)

Status: **prepared; not executed**. No real exam PDF or human ground truth was supplied for this audit. The bundled sample and existing `data` runs are synthetic and must not enter real-PDF results.

## 1. Assemble a small, explicit corpus

Manually select Persian Computer Engineering MSc exam booklets from several years and booklet variants. Aim to cover text-layer, scan-only, mixed text/image, multicolumn RTL, diagrams, mathematical notation, rotated pages, and cropped pages. Record any missing coverage; do not assume every booklet has every feature. No scraping or downloads are implemented by this workflow.

Use documents supplied by the owner or obtained manually from a verified source. Retain the original files unchanged. For each booklet, prepare a separate `SourceMetadata` JSON using `examples/source-metadata.json` as the shape, replacing all synthetic values with verified metadata. Verify the exam calendar/year, organizer, booklet code, document type, publisher, acquisition time, and source URL against the document. Do not infer unreadable labels. Hold uncertain metadata for human clarification before registration.

Store inputs and annotations under an ignored evaluation directory, for example:

```text
data/evaluation/<campaign_id>/
  originals/<document_label>.pdf
  metadata/<document_label>.json
  corpus.json
  annotations/<document_label>/page-0001.json
  results/<document_label>-first.json
  results/<document_label>-duplicate.json
  summary.md
```

Copy `examples/evaluation-corpus.template.json` into `corpus.json`. Add a document entry only when its original and metadata files exist. Each entry should contain `document_label`, `pdf_path`, `metadata_path`, `verified_source_url`, `sha256`, `source_document_id`, `run_id`, `report_path`, and `coverage_tags`. Copy checksum and UUID values from actual reports after ingestion, never from the synthetic question example. Record any registration or validation failure in `summary.md`, with the failed run/rejection journal path.

## 2. Establish the database baseline

Use a dedicated development PostgreSQL database, or the project's Compose database. Do not run setup/migrations against an unrelated service. Complete this gate first:

```powershell
docker compose up -d db
uv run --locked alembic upgrade head
uv run --locked alembic check
$env:TEST_DATABASE_URL='postgresql+psycopg://konkur:konkur_local@localhost:5432/konkur'
uv run --locked pytest -q
Remove-Item Env:TEST_DATABASE_URL
```

If PostgreSQL is unavailable, mark database integration **BLOCKED**. SQLite may support exploratory page inspection but is not evidence of PostgreSQL acceptance. Record exact commands, versions, commit identifier (if one exists), settings, database backend, and exit codes for each campaign. Keep the existing code/lockfile unchanged during a measurement run.

## 3. Inspect each booklet and test repeatability

Set `STORAGE_DIR` to the campaign's evidence directory and `DATABASE_URL` to the intended development database. Then capture both reports and exit codes:

```powershell
$env:PYTHONUTF8='1'
$env:STORAGE_DIR='./data/evaluation/<campaign_id>/evidence'
uv run --locked konkur ingest '<original.pdf>' --metadata '<source.json>' > '<first-report.json>'
$firstExit = $LASTEXITCODE
uv run --locked konkur ingest '<original.pdf>' --metadata '<source.json>' > '<duplicate-report.json>'
$duplicateExit = $LASTEXITCODE
```

For a completed first run, verify one source row for its SHA-256, one page row per original PDF page, original one-based page order, and matching IDs/checksum in every artifact. The second import must reuse that source, add no extraction pages, and link the previous extraction. A failed/incomplete prior extraction must not produce a successful duplicate exit code. Save database count evidence before and after; do not equate an exit code of zero with transcription accuracy.

Run `--retry` only when evaluating a documented operational correction or changed extractor configuration. Record the reason, new run ID, and original run ID. Retain every attempt and its source snapshot. Never overwrite the original extraction or manually edit its database rows to improve results.

## 4. Review evidence visually

A Persian-reading reviewer should open the source PDF, page PNG, and page JSON side by side. Use `examples/evaluation-page.template.json` for every reviewed page; null values mean unassessed, not a passing result.

Check every page for presence/order, preview completeness/orientation, and obvious text loss. Review all flagged/failed pages plus a preselected sample of otherwise successful pages. Record the sampling rule before inspecting results. Deep-review pages containing two-column Persian text, formulas, tables, diagrams, and nonzero crop boxes. Record reviewer identity, time, printed page label, exact page/run/source references, and expected versus observed review reasons.

Check native text order, Persian/Arabic character variants and digits, replacement/NUL characters, missing glyphs, option labels, mathematical symbols, and diagram text. Raw text must stay unchanged. If a human can read a region that the extractor cannot, record a clearly labeled human observation/transcription separately; do not put it into the extraction artifact or claim the engine extracted it. Mark unreadable regions explicitly without inventing formulas or words.

For a few visible text/image regions, compare unrotated point bboxes against the rotated preview using the stored rotation matrix and DPI / 72. For image-only/sparse pages, review `ocr_candidate`/other diagnostics; a heuristic mismatch is an observed issue, not permission to invoke OCR in Phase 1. Confirm image xref/digest/bbox metadata and vector-content warnings where relevant.

NUL-containing extracted fields are omitted from their database projection and the page is failed; the original remains in its artifact with `database_omitted_fields`. A report-write failure may leave a stale/missing `report.json`; the CLI output and original database run retain the error and page data. These are explicit failure outcomes to review, never transcription successes.

## 5. Record results and acceptance gates

Summarize documents/pages attempted, each operational page/run state, pages actually reviewed, coverage gaps, issue counts by type, reviewer disagreements, and exact evidence paths. Report usable/partial/unreadable judgments only for the reviewed sample. Do not extrapolate to all historical exams or state an accuracy percentage without a declared ground truth and scoring protocol. Text/formula accuracy thresholds require agreement before a scored campaign; this workflow sets none retroactively.

Phase 1 evaluation gates:

- Every original page is accounted for, including unattempted/pending pages after failure; no unexplained omissions or page reordering.
- All persisted page evidence resolves to the correct checksum/document/run/page; duplicates preserve row counts and provenance.
- Every failed operation is discoverable in diagnostics or the available failure journal; successful stages remain available when another stage fails.
- Stored snapshots and native extraction remain unchanged; no guessed text, formulas, classification, or answers appear.
- No canonical question/option/official-answer publication is produced by ingestion.
- Human findings and coverage gaps are explicit, with unresolved defects triaged before Phase 2 decisions.

Use **PASS**, **FAIL**, **BLOCKED**, or **NOT TESTED** for each gate. Keep operational inspection success separate from textual fidelity. Deliver `corpus.json`, annotations, summary, reports, relevant database count evidence, and the exact runtime configuration. Corpus evaluation does not implement question segmentation, OCR, classification, answer matching, or publication.
