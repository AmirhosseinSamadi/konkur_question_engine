# Phase 1 delivery report

Date: 2026-11-04 (Asia/Tehran).

The supplied workspace was empty and was not a Git repository. Phase 1 was implemented from scratch. All project files listed below are newly created; no existing application files were modified. No commits, remote publication, or external service writes were performed.

## Implemented architecture

- Python 3.12+ package with separated configuration, database, schemas, source registry, extraction diagnostics/storage, CLI, and API modules.
- Thirteen SQLAlchemy tables with UUID entity keys, foreign keys, composite context/provenance constraints, uniqueness rules, review defaults, and a frozen initial Alembic migration.
- Snapshot-and-hash PDF registration, idempotent duplicate handling, explicit retry runs, PDF type/readability/password checks, metadata, original page ordering, block/line/span geometry, image occurrence inventory, vector diagnostics, and PNG previews.
- Per-page commits and checkpointed filesystem reports; partial failures retain available evidence. Corrupt, missing, non-PDF, encrypted, interrupted, storage-failure, and database-failure cases have explicit diagnostics.
- Canonical questions/options/assets/answer keys/reviews are modeled but never populated or published by ingestion.
- Strict Question v1 schemas and examples, generated JSON Schemas, committed OpenAPI, and health/exam/subject metadata routes.
- Locked dependencies, Docker/Compose development definitions, offline synthetic tests, PostgreSQL test support, and CI definitions.

## Verification actually executed

Environment: Windows PowerShell. The host originally had Python 3.9.12 with no Docker or uv on PATH. uv 0.9.7 was installed under `.tools`, then Python 3.12.12 under `.runtime` and the locked environment under `.venv`. Those local tools/caches are excluded from delivery source. Initial dependency downloads failed through the configured proxy; a direct, isolated PyPI download succeeded. No global Python installation was changed.

| Check | Actual result |
| --- | --- |
| Final pytest run | **32 passed, 1 skipped**, 10.25 seconds. SQLite-backed schema/ingestion integration and in-process FastAPI contracts executed. |
| PostgreSQL-only test | **Skipped**, because `TEST_DATABASE_URL` was absent and no local PostgreSQL/Docker installation was available. |
| Ruff lint | **Passed**, `All checks passed!`. |
| Ruff formatting | **Passed**, 30 Python files already formatted. |
| Generated contract/OpenAPI consistency | **Passed**, `Contracts are current.` |
| uv lockfile consistency | **Passed**, 40 packages resolved from the existing lock/cache. |
| Demo Alembic migration on SQLite | **Applied**, revision `0001 (head)`; `alembic check` reported no new upgrade operations. |
| Migration round trip and model comparison | **Passed on SQLite**, as part of tests. |
| PostgreSQL offline migration SQL | **Generated successfully**, including PostgreSQL UUID/timezone-aware timestamp DDL. This is compilation, not database execution. |
| Sample CLI ingestion | **Completed**, two successful pages, one review-required image-only/OCR-candidate page, no failed/pending pages. |
| Sample duplicate CLI ingestion | **Skipped**, reused the same source ID and linked the completed extraction. |
| Docker build / Compose startup | **Not executed**: Docker is not installed/on PATH in this environment. |
| Live PostgreSQL migrations / PostgreSQL full suite | **Not executed**. CI configuration and local commands are provided; CI was not dispatched from this workspace. |

One third-party deprecation warning was emitted by Starlette's test client about AnyIO's `BlockingPortal` alias. It did not fail any tests and is not suppressed. No extraction-accuracy benchmark was performed. Synthetic fixtures verify behavior and traceability, not historical exam fidelity or Persian/formula transcription accuracy.

The first default-temp pytest attempt ended with sandbox temporary-directory setup errors. Moving test temp files into the workspace resolved those errors. In the restricted socket sandbox, FastAPI's TestClient hung while constructing Python's local socket pair. Those runs were interrupted; the complete suite above ran with local socket access permitted. This did not require an external API or a live HTTP server.

## Commands executed

The commands below summarize substantive commands, including unsuccessful environment discovery. Some checks were repeated during implementation after fixes. Final successful checks are identified in the table above.

```powershell
# Repository and environment inspection
Get-ChildItem -Force
Get-Content -LiteralPath '<user attachment>/Pasted text.txt' -Raw
python --version
py -0p
docker --version
uv --version
git status --short

# Workspace-local tool/environment provisioning (initial proxy attempts failed)
python -m pip install --target .tools uv==0.9.7
$env:NO_PROXY='*'
$env:PIP_CONFIG_FILE='NUL'
python -m pip --isolated install --index-url https://pypi.org/simple --target .tools uv==0.9.7
$env:UV_PYTHON_INSTALL_DIR='D:\Test Engine\.runtime'
$env:UV_CACHE_DIR='D:\Test Engine\.cache\uv'
.\.tools\bin\uv.exe sync --index-url https://pypi.org/simple

# Initial migration generation against an empty SQLite scaffold
$env:DATABASE_URL='sqlite:///./.cache/migration-scaffold.db'
.\.venv\Scripts\python.exe -m alembic revision --autogenerate -m initial_schema --rev-id 0001

# Generated deliverables and quality checks
.\.venv\Scripts\python.exe scripts/export_contracts.py
.\.venv\Scripts\python.exe scripts/generate_sample_pdf.py
.\.venv\Scripts\ruff.exe check . --fix
.\.venv\Scripts\ruff.exe format .
.\.venv\Scripts\ruff.exe check .
.\.venv\Scripts\ruff.exe format --check .
.\.venv\Scripts\python.exe scripts/export_contracts.py --check
.\.tools\bin\uv.exe lock --check --offline --cache-dir .cache/uv
.\.venv\Scripts\python.exe --version

# Final suite (the process had no TEST_DATABASE_URL)
.\.venv\Scripts\python.exe -m pytest -q --basetemp .cache/pytest-final-01 --tb=short -o faulthandler_timeout=20

# Working SQLite demo, separate from test fixtures
$env:DATABASE_URL='sqlite:///./data/demo.db'
$env:STORAGE_DIR='./data/demo'
$env:PYTHONUTF8='1'
.\.venv\Scripts\python.exe -m alembic upgrade head
.\.venv\Scripts\python.exe -m alembic current
.\.venv\Scripts\python.exe -m alembic check
.\.venv\Scripts\python.exe -m konkur.cli ingest examples/sample.pdf --metadata examples/source-metadata.json
.\.venv\Scripts\python.exe -m konkur.cli ingest examples/sample.pdf --metadata examples/source-metadata.json

# Offline PostgreSQL SQL generation only
$env:DATABASE_URL='postgresql+psycopg://konkur:konkur_local@localhost:5432/konkur'
.\.venv\Scripts\python.exe -m alembic upgrade head --sql
```

Tool setup used the permitted direct PyPI route; implementation choices were checked against the primary [uv installation/locking documentation](https://docs.astral.sh/uv/guides/install-python/) and [SQLAlchemy SQLite foreign-key documentation](https://docs.sqlalchemy.org/en/20/dialects/sqlite.html#foreign-key-support).

Local demo evidence is available in `data/demo-first.json`, `data/demo-duplicate.json`, `data/demo.db`, and the `data/demo/runs/` directories. Offline PostgreSQL SQL is in `.cache/postgresql-initial.sql`. These runtime artifacts are ignored by source control; the checked-in sample PDF and generator reproduce the input.

## Created files

```text
.dockerignore
.env.example
.github/workflows/checks.yml
.gitignore
.python-version
Dockerfile
README.md
alembic.ini
compose.yaml
pyproject.toml
uv.lock
src/konkur/__init__.py
src/konkur/api.py
src/konkur/cli.py
src/konkur/registry.py
src/konkur/core/__init__.py
src/konkur/core/config.py
src/konkur/db/__init__.py
src/konkur/db/models.py
src/konkur/db/session.py
src/konkur/ingestion/__init__.py
src/konkur/ingestion/diagnostics.py
src/konkur/ingestion/pdf.py
src/konkur/ingestion/service.py
src/konkur/ingestion/storage.py
src/konkur/schemas/__init__.py
src/konkur/schemas/api.py
src/konkur/schemas/common.py
src/konkur/schemas/question.py
src/konkur/schemas/source.py
migrations/env.py
migrations/script.py.mako
migrations/versions/0001_initial_schema.py
tests/__init__.py
tests/conftest.py
tests/test_api.py
tests/test_cli.py
tests/test_contracts.py
tests/test_database.py
tests/test_ingestion.py
scripts/export_contracts.py
scripts/generate_sample_pdf.py
examples/question-v1.json
examples/source-metadata.json
examples/sample.pdf
docs/architecture.md
docs/database-schema.md
docs/question-contract-v1.md
docs/ingestion-workflow.md
docs/phase1-report.md
docs/openapi.json
docs/contracts/exams-v1.schema.json
docs/contracts/health.schema.json
docs/contracts/question-v1.schema.json
docs/contracts/source-metadata.schema.json
docs/contracts/subjects-v1.schema.json
```

## Limitations and acceptance gap

The Docker/PostgreSQL runtime acceptance criteria remain unverified on this machine. Before using real exam material, run the README's Compose setup, apply the migration to PostgreSQL, execute the full suite with `TEST_DATABASE_URL`, and perform the sample ingestion against PostgreSQL. Do not interpret SQLite success or offline SQL generation as proof of PostgreSQL execution.

There is no OCR, formula repair, question segmentation, automatic classification, official answer matching, scraping, generated solutions, authentication, student UI, analytics, or paid infrastructure. Review heuristics do not establish textual correctness. Native PDF text order can be wrong for Persian, and formulas can be incomplete; raw evidence is retained unchanged.

Phase 1 has no canonical content write/approval service, no question publication endpoint, and no asset HTTP serving. Publication must later validate cross-table completeness and record a review of the content revision. There is no automatic crash recovery, retention policy, distributed lock, task queue, or portable storage relocation. Each import attempt retains a snapshot; disk consumption grows until an explicit retention design is added. PDF inspection is sequential and should be resource-limited for unattended use.

## Exact next steps for Phase 2

1. **Close the PostgreSQL verification gap.** Start `docker compose up -d db`, run `uv run --locked alembic upgrade head`, run the entire suite with `TEST_DATABASE_URL`, ingest the sample twice, and record actual PostgreSQL/Compose results before broader ingestion.
2. **Agree the frontend integration.** Review `QuestionV1`, committed JSON Schema/OpenAPI, one-based numbering, explicit calendar, Markdown/math rendering, bbox transforms, and review/answer states with the frontend developer. Keep future question delivery behind approval.
3. **Establish a real evaluation corpus.** Obtain authorized representative Persian text PDFs, scans, multi-column pages, rotated/cropped pages, diagrams, and formulas. Have reviewers label page-level expected behavior and transcription errors; measure actual performance before selecting OCR/vision or making accuracy claims.
4. **Build the human review and segmentation workflow.** Use stored page IDs/previews/bboxes to mark question regions and manually produce draft questions with four options. Preserve links to every contributing page and extraction run. Do not infer missing content.
5. **Add an OCR/vision adapter only for reviewed candidates.** Version its engine/settings and retain its raw output in new evidence records/runs. Keep native extraction, OCR output, and editor corrections distinguishable; re-run the labeled evaluation corpus.
6. **Implement canonical approval as a transaction.** Validate all four options, subject/topic coherence, asset option/source references, current content revision, and reviewer evidence. Add any required revision/audit migrations. Expose a question API only after approved-aggregate tests exist.
7. **Add official answer verification as separate work.** Register answer-key PDFs as independent source documents, retain answer page/region references, support unmatched/disputed/withdrawn states, and require human verification before asserting an official option.

Steps 4–7 are future scope, not partially implemented features. Historical bulk acquisition, generated solutions, student accounts, exam-taking UI, analytics, and cloud deployment require separate later decisions.
