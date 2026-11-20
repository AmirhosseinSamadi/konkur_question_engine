# Konkur Question Engine — Phase 1

An independent Python ingestion service for a Persian Computer Engineering MSc entrance-exam bank. It registers local documents, inspects PDF pages, retains evidence, and exposes exam/subject metadata. It does **not** segment or publish questions.

The separate [local Persian Review Studio](docs/review-studio.md) reviews the 115-question
1404 handoff with immutable source images, drafts, review history and validated exchange
exports. Launch it with `.\.venv\Scripts\python.exe -m konkur.review` and open
<http://127.0.0.1:8765>. It uses its own local review database and leaves the Phase 1
ingestion API and PostgreSQL schema unchanged.

[Phase 2B](docs/phase2b-content-assets.md) adds source-image crops, canonical shared Reading
passages and exports aligned with `docs/CONTENT_STANDARD.md`, including D-12 draft handling.
Original source data and historical review snapshots are preserved.

[Phase 2D](docs/phase2d-visual-audit.md) audits all 115 source questions, adds dedicated
figures and HTML tables, and separates structural validity from content completeness.
The Studio includes visual/table review filters. New content remains draft; the existing
approved Q28 equation discrepancy is preserved and explicitly blocks a reviewed release.

## Local setup

Requirements: Python 3.12–3.13, uv 0.9.7, Docker with Compose. The checked-in `.python-version` selects Python 3.12.12. uv can install it automatically. Application and development dependencies, transitive versions, and package hashes are committed in `uv.lock`.

PowerShell, from the repository root:

```powershell
uv sync --locked
Copy-Item .env.example .env
docker compose up -d db
uv run --locked alembic upgrade head
uv run --locked python scripts/generate_sample_pdf.py
uv run --locked konkur ingest examples/sample.pdf --metadata examples/source-metadata.json
uv run --locked konkur ingest examples/sample.pdf --metadata examples/source-metadata.json
uv run --locked uvicorn konkur.api:app --reload
```

On POSIX shells replace `Copy-Item .env.example .env` with `cp .env.example .env`. On legacy Windows terminals set `$env:PYTHONUTF8='1'` when redirecting Persian JSON output.

The sample has two text pages and one synthetic image-only page. The image page should require review as an OCR candidate. It contains no historical exam content. The second ingestion records a skipped audit run and does not duplicate source/page rows.

Browse [API docs](http://localhost:8000/docs), [OpenAPI](http://localhost:8000/openapi.json), [health](http://localhost:8000/health), [exams](http://localhost:8000/api/v1/exams), and [subjects](http://localhost:8000/api/v1/subjects). Subjects initially return an empty list: Phase 1 does not invent a taxonomy. Metadata routes support `limit` (1–100, default 50) and `offset` (default 0).

To run the API in Docker after starting the database:

```powershell
docker compose build api
docker compose run --rm api alembic upgrade head
docker compose up -d api
```

The API container mounts `./data` at `/app/data`. For container CLI ingestion, copy inputs/metadata under `data/incoming` and pass their `/app/data/incoming/...` paths to `docker compose run --rm api konkur ingest ...`. Migrations are explicit and never run automatically at API startup.

Compose binds only to localhost and uses development credentials. `docker compose down` stops services and preserves the database volume. Back up the database and `data` together; the database holds paths to evidence files.

## Verification

```powershell
uv run --locked pytest -q
uv run --locked ruff check .
uv run --locked ruff format --check .
uv run --locked python scripts/export_contracts.py --check
```

Default tests use migrated SQLite databases with foreign keys enabled and synthetic PDFs. They need no external API. To exercise the **same suite on PostgreSQL**, point the test variable at a development database whose role may create schemas:

```powershell
$env:TEST_DATABASE_URL='postgresql+psycopg://konkur:konkur_local@localhost:5432/konkur'
uv run --locked pytest -q
Remove-Item Env:TEST_DATABASE_URL
```

Each database fixture creates and drops its own `test_<uuid>` schema; it does not operate in `public`. CI runs both backends against the Compose-compatible PostgreSQL version. PostgreSQL-specific checks skip explicitly when the variable is absent. In a sandbox that restricts the default temporary directory, add `--basetemp .cache/pytest-local` (pytest owns and clears that directory). FastAPI's test client also needs permission to create a local socket pair.

## Frontend handoff

- [Question v1 contract](docs/question-contract-v1.md) and [generated JSON Schema](docs/contracts/question-v1.schema.json)
- [Synthetic question example](examples/question-v1.json)
- [Source metadata example](examples/source-metadata.json) and [schema](docs/contracts/source-metadata.schema.json)
- [Committed OpenAPI](docs/openapi.json)

Regenerate with `uv run --locked python scripts/export_contracts.py`. Question JSON is a future contract; there is no `/api/v1/questions` route in this phase. Every ingestion result remains unreviewed even when extraction completed successfully.

## Project map

```text
src/konkur/
  core/config.py          Environment configuration
  db/models.py            UUID entities and integrity constraints
  db/session.py           SQLAlchemy engine/session creation
  schemas/                Versioned question, source, and metadata contracts
  registry.py             Checksum registration and metadata conflict detection
  ingestion/              PDF inspection, diagnostics, storage, orchestration
  api.py                  Health and metadata API
  cli.py                  Local ingest command
migrations/               Frozen initial Alembic migration
tests/                    Synthetic PDF, database, contract, CLI, API checks
scripts/                  Sample creation and reproducible contract export
docs/                     Architecture, workflows, handoff, verification report
```

See [architecture](docs/architecture.md), [database schema](docs/database-schema.md), [ingestion workflow](docs/ingestion-workflow.md), and the [Phase 1 delivery report](docs/phase1-report.md) for limitations and actual verification results.

The subsequent [Phase 1 acceptance audit](docs/phase1-acceptance-audit.md) records acceptance statuses and confirmed fixes. The [real-PDF evaluation workflow](docs/real-pdf-evaluation.md) provides a corpus/review procedure and annotation templates; it has not yet been executed on real booklets.
