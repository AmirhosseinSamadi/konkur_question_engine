# Konkur Question Engine

**A structured ingestion and review infrastructure for Persian Computer Engineering MSc entrance-exam questions.**

Konkur Question Engine is a Python-based platform designed to establish a reliable foundation for collecting, inspecting, organizing, and eventually publishing Persian postgraduate entrance-exam questions.

The project focuses on the engineering foundations of an exam question bank: document registration, PDF inspection, source evidence preservation, metadata management, database integrity, and versioned data contracts.

Rather than automatically treating extracted content as verified questions, the system maintains a strict separation between document ingestion and human review.

Its architecture also includes a separate local review application, enabling reviewers to inspect original source material, manage question drafts, preserve review history, and validate structured exports.

**Core principle: Successful document ingestion does not imply approved question content.**

## Key Features

- **Document registration:** Register local PDF documents with checksum-based identity and metadata conflict detection.
- **PDF inspection:** Inspect individual pages and identify text-based and image-based content.
- **Source evidence preservation:** Retain original document references and page-level evidence for subsequent review.
- **Exam metadata:** Expose structured exam and subject metadata through a versioned REST API.
- **Database integrity:** Use SQLAlchemy, PostgreSQL, SQLite-based testing, UUID entities, and explicit Alembic migrations.
- **Human-in-the-loop review:** Maintain a separate review environment for question drafts, source images, and review history.
- **Versioned content contracts:** Define structured question formats and validate exchange exports against JSON Schema.
- **Visual auditing:** Support dedicated figures, HTML tables, and visual completeness checks.
- **Reproducible development:** Lock dependencies with uv and verify behavior across database backends.
- **Containerized deployment:** Run the API and PostgreSQL database locally using Docker Compose.

## Architecture Overview

The system is divided into independent components with clearly defined responsibilities.

| Component | Responsibility |
|---|---|
| Core configuration | Environment settings and application configuration |
| Database layer | SQLAlchemy models, sessions, and integrity constraints |
| Registry | Document identity, checksums, and metadata conflict detection |
| Ingestion pipeline | PDF inspection, diagnostics, evidence storage, and orchestration |
| API | Health checks and exam/subject metadata endpoints |
| CLI | Local document ingestion |
| Review Studio | Human review, drafts, source inspection, and validated exports |
| Contracts | Versioned question and metadata schemas |
| Migrations | Explicit database schema evolution |

The ingestion service and Review Studio are deliberately separated.

The Phase 1 ingestion API does not segment or publish questions. The Review Studio operates on its own local review database and does not modify the ingestion API or its PostgreSQL schema.

## Ingestion Pipeline

The initial phase establishes the document ingestion foundation.

The pipeline supports:

1. Registering a local source document.
2. Calculating and validating document identity.
3. Detecting conflicting metadata.
4. Inspecting PDF pages.
5. Retaining source evidence and inspection results.
6. Recording ingestion runs and their outcomes.
7. Exposing relevant metadata through the API.

Repeated ingestion of an unchanged document is handled without duplicating source or page records.

The ingestion workflow distinguishes successful processing from content approval. Every ingestion result remains unreviewed, even when document extraction completes successfully.

**Question segmentation, automatic question publication, and final content approval are outside the Phase 1 ingestion service.**

## Persian Review Studio

The project includes a separate local application for reviewing the historical 1404 exam handoff.

The Studio provides:

- Inspection of original source-page images.
- Immutable source-image preservation.
- Question drafts and revision history.
- Structured review workflows.
- Validated question exchange exports.
- Source-linked content review.
- Visual and table-specific review filters.

Launch the application on Windows:

```powershell
.\.venv\Scripts\python.exe -m konkur.review
```

Open:

`http://127.0.0.1:8765`

The Review Studio maintains its own local database. It does not alter the Phase 1 ingestion API or PostgreSQL schema.

### Content Review and Quality Control

The subsequent review phases extend the original handoff workflow.

**Phase 2B — Content Assets**

- Source-image crops.
- Canonical shared Reading passages.
- Structured exports aligned with the content standard.
- Explicit handling of D-12 drafts.
- Preservation of original source data and historical review snapshots.

**Phase 2D — Visual Audit**

- Auditing all 115 source questions.
- Dedicated figure and HTML table review.
- Separation of structural validity from content completeness.
- Visual and table-specific review filters.
- Explicit handling of known content discrepancies.

New content remains in draft status until appropriately reviewed.

The existing approved Q28 equation discrepancy is preserved and explicitly blocks a reviewed release. This prevents a structurally valid export from being mistaken for a content-verified release.

## Technology Stack

| Area | Technologies |
|---|---|
| Language | Python 3.12 |
| Package management | uv |
| Backend | FastAPI |
| Database | PostgreSQL, SQLite |
| ORM | SQLAlchemy |
| Migrations | Alembic |
| PDF processing | Python PDF inspection pipeline |
| Data contracts | Pydantic, JSON Schema |
| Review application | Local Python review service |
| Infrastructure | Docker, Docker Compose |
| Testing | pytest |
| Code quality | Ruff |

Exact dependency versions and package hashes are maintained in `uv.lock`.

## Requirements

- Python 3.12–3.13
- uv 0.9.7
- Docker with Docker Compose
- Windows, Linux, or macOS

The checked-in `.python-version` selects Python 3.12.12. uv can install the configured interpreter automatically when necessary.

## Installation and Setup

### 1. Install Dependencies

Clone the repository:

```powershell
git clone <REPOSITORY_URL>
cd <REPOSITORY_DIRECTORY>
```

Install the locked dependencies:

```powershell
uv sync --locked
```

Create the local environment file:

```powershell
Copy-Item .env.example .env
```

On Linux or macOS, use:

```bash
cp .env.example .env
```

### 2. Start PostgreSQL

```powershell
docker compose up -d db
```

### 3. Apply Database Migrations

```powershell
uv run --locked alembic upgrade head
```

Migrations are explicit and are never automatically executed during API startup.

### 4. Generate a Synthetic Sample PDF

```powershell
uv run --locked python scripts/generate_sample_pdf.py
```

The generated sample contains:

- Two text-based pages.
- One synthetic image-only page.

The image-only page is intended to demonstrate an OCR-review candidate. The sample contains no historical exam questions.

### 5. Run Ingestion

```powershell
uv run --locked konkur ingest examples/sample.pdf --metadata examples/source-metadata.json
```

Run the same command again to verify duplicate handling:

```powershell
uv run --locked konkur ingest examples/sample.pdf --metadata examples/source-metadata.json
```

The second ingestion records a skipped audit run without duplicating source or page records.

### 6. Start the API

```powershell
uv run --locked uvicorn konkur.api:app --reload
```

## API Endpoints

The Phase 1 API exposes health and metadata endpoints.

| Endpoint | Description |
|---|---|
| `/health` | Application health check |
| `/api/v1/exams` | Exam metadata |
| `/api/v1/subjects` | Subject metadata |
| `/docs` | Interactive Swagger API documentation |
| `/openapi.json` | OpenAPI specification |

Local endpoints:

- [API Documentation](http://localhost:8000/docs)
- [OpenAPI Specification](http://localhost:8000/openapi.json)
- [Health Check](http://localhost:8000/health)
- [Exams](http://localhost:8000/api/v1/exams)
- [Subjects](http://localhost:8000/api/v1/subjects)

Metadata endpoints support pagination through:

- `limit`: 1–100, default 50.
- `offset`: default 0.

The initial subject endpoint returns an empty list. Phase 1 deliberately does not invent an exam-subject taxonomy.

## Docker Deployment

The API can also run inside Docker.

Build the API image:

```powershell
docker compose build api
```

Apply migrations:

```powershell
docker compose run --rm api alembic upgrade head
```

Start the API:

```powershell
docker compose up -d api
```

The API container mounts the local `data` directory at `/app/data`.

For container-based ingestion, place input files and metadata under `data/incoming` and use their corresponding `/app/data/incoming/...` paths.

Docker Compose binds services to localhost and uses development credentials. These settings are intended for local development, not production deployment.

To stop services:

```powershell
docker compose down
```

The database volume is preserved.

**Backup note:** Back up the PostgreSQL database and the `data` directory together because database records contain references to stored evidence files.

## Frontend Integration

The project defines versioned contracts for future question-management functionality.

Important integration resources:

| Resource | Description |
|---|---|
| `docs/question-contract-v1.md` | Question data contract |
| `docs/contracts/question-v1.schema.json` | Generated question JSON Schema |
| `examples/question-v1.json` | Synthetic question example |
| `examples/source-metadata.json` | Source metadata example |
| `docs/contracts/source-metadata.schema.json` | Source metadata schema |
| `docs/openapi.json` | Committed OpenAPI specification |

Regenerate exported contracts:

```powershell
uv run --locked python scripts/export_contracts.py
```

Verify that generated contracts match committed files:

```powershell
uv run --locked python scripts/export_contracts.py --check
```

The question contract is a future-facing integration interface. Phase 1 does not expose a `/api/v1/questions` endpoint.

Every ingestion result remains unreviewed, regardless of extraction success.

## Database and Data Integrity

The application uses SQLAlchemy models and explicit Alembic migrations.

The database layer is responsible for:

- Stable UUID-based entities.
- Document identity and checksum tracking.
- Referential integrity.
- Metadata consistency.
- Persistent ingestion records.
- Source and page relationships.

SQLite is used for the default automated test environment, while PostgreSQL provides the primary development and integration database.

The test suite exercises both backends without running PostgreSQL-specific fixtures against the default public schema.

Database schema changes are managed through explicit migrations rather than implicit startup modifications.

## Testing and Quality Assurance

Run the complete test suite:

```powershell
uv run --locked pytest -q
```

Run Ruff:

```powershell
uv run --locked ruff check .
uv run --locked ruff format --check .
```

Validate generated contracts:

```powershell
uv run --locked python scripts/export_contracts.py --check
```

### PostgreSQL Test Execution

The default tests use migrated SQLite databases with foreign keys enabled.

To execute the same suite against PostgreSQL, configure a development database:

```powershell
$env:TEST_DATABASE_URL='postgresql+psycopg://konkur:konkur_local@localhost:5432/konkur'

uv run --locked pytest -q

Remove-Item Env:TEST_DATABASE_URL
```

Each database fixture creates and drops an isolated `test_<uuid>` schema. It does not operate in the `public` schema.

PostgreSQL-specific checks are explicitly skipped when the test database variable is absent.

## Project Structure

```text
konkur/
├── src/
│   └── konkur/
│       ├── core/
│       │   └── config.py
│       ├── db/
│       │   ├── models.py
│       │   └── session.py
│       ├── schemas/
│       ├── ingestion/
│       ├── registry.py
│       ├── api.py
│       └── cli.py
├── migrations/
├── tests/
├── scripts/
├── examples/
├── docs/
├── data/
├── docker-compose.yml
├── pyproject.toml
├── uv.lock
├── .python-version
└── README.md
```

The main source modules are organized around distinct responsibilities:

- `core/`: Application configuration.
- `db/`: Database models and session management.
- `schemas/`: Versioned source, metadata, and question contracts.
- `ingestion/`: PDF inspection, diagnostics, evidence storage, and orchestration.
- `registry.py`: Document registration and metadata conflict detection.
- `api.py`: FastAPI endpoints.
- `cli.py`: Command-line ingestion interface.

The separate review application and its documentation are maintained independently of the Phase 1 ingestion service.

## Documentation

The repository includes detailed technical documentation:

| Document | Description |
|---|---|
| `docs/architecture.md` | System architecture |
| `docs/database-schema.md` | Database structure and relationships |
| `docs/ingestion-workflow.md` | Document ingestion workflow |
| `docs/review-studio.md` | Local review application |
| `docs/CONTENT_STANDARD.md` | Content authoring and exchange standards |
| `docs/phase2b-content-assets.md` | Content assets and canonical passages |
| `docs/phase2d-visual-audit.md` | Visual and table auditing |
| `docs/phase1-report.md` | Phase 1 implementation and verification |
| `docs/phase1-acceptance-audit.md` | Phase 1 acceptance and confirmed fixes |
| `docs/real-pdf-evaluation.md` | Real-PDF evaluation and annotation workflow |

## Current Scope and Limitations

The current implementation establishes the ingestion and review foundations, but several capabilities remain outside the implemented scope:

- Automatic question segmentation and publication are not part of Phase 1.
- OCR is not an automatic content-approval mechanism.
- The initial subject taxonomy is intentionally empty.
- Real-booklet evaluation has not yet been executed through the documented evaluation workflow.
- Content correctness requires human review.
- A structurally valid export does not necessarily mean that all content is complete or correct.
- The local Review Studio is separate from the ingestion API and does not constitute a production multi-user review service.

These boundaries are intentional. Preserving source evidence, review history, and explicit approval states is more important than prematurely automating uncertain content extraction.

## Academic Context

Konkur Question Engine was developed as an independent engineering project focused on building a reliable foundation for a Persian Computer Engineering postgraduate entrance-exam question bank.

The project explores document ingestion, structured data management, evidence preservation, versioned contracts, and human-centered content validation.

Its design prioritizes data integrity, traceability, reproducibility, and a clear separation between automated processing and human-approved educational content.

---

**Konkur Question Engine**  
*Building a reliable foundation for structured Persian exam content.*
