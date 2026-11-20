# Phase 1 final acceptance audit

Date: 2026-11-04 (Asia/Tehran). Scope: final verification of the existing Phase 1 implementation against the running project Compose stack. No Phase 2 features were implemented.

**Final decision: PASS. Every required Phase 1 acceptance gate was executed and verified.** Live PostgreSQL verification closes the previous blocker. The earlier offline audit is preserved in [phase1-acceptance-audit-pre-postgresql.md](phase1-acceptance-audit-pre-postgresql.md).

## Acceptance results

| Gate | Status | Actual evidence |
| --- | --- | --- |
| Project Compose stack and connectivity | PASS | Compose project `testengine`, working directory `D:\Test Engine`: `testengine-db-1` healthy, PostgreSQL **17.6** / UTF8 on localhost:5432; `testengine-api-1` running on localhost:8000. Host psycopg/SQLAlchemy connection and in-container psql both succeeded. |
| Alembic migration | PASS | Database `konkur` initially had no application tables or revision. Executed `docker compose exec -T api alembic upgrade head`; current revision is **0001 (head)**. Repeated `alembic check` reports **No new upgrade operations detected.** |
| PostgreSQL schema integrity | PASS | Verified all **13 application tables**, **13 primary keys**, **20 foreign keys**, **13 unique constraints**, **19 check constraints**, and **13 explicit indexes**. Additional PostgreSQL constraint-backed indexes are represented by their PK/unique constraints. Catalog details and check definitions are recorded. Column/nullability, key targets/order, constraint names, indexes, types, and server defaults were checked through catalog inspection, live model comparison, and frozen-migration tests. |
| Full PostgreSQL suite | PASS | **40 passed, 0 failed, 0 skipped**, 9.45 seconds, against PostgreSQL 17.6. Tests used isolated `test_<uuid>` schemas in the development database. |
| PDF ingestion and duplicate import | PASS | Real PostgreSQL execution of synthetic-PDF metadata/text/bbox/image/preview/page-order/provenance checks. Duplicate ingestion kept one source and three pages; explicit retry retained one source and added a separate run/three pages. CLI, conflict rejection, failure diagnostics, and recovery cases passed. |
| Transaction rollback | PASS | A new PostgreSQL regression registered source/exam/booklet inside a savepoint, then forced an FK error in the outer transaction. Rollback removed all three new records, left no orphans, and the session remained usable. Constraint rejection, partial page failures, interruption, and storage-error regressions also passed. |
| Running FastAPI endpoints | PASS | Actual HTTP requests to port 8000: `/health`, `/api/v1/exams`, `/api/v1/subjects`, `/openapi.json`, `/docs` returned **200**. Health returned `status=ok`, `database=ok`. Metadata responses validated against Pydantic and committed JSON Schemas. Live OpenAPI exactly matched the committed artifact. |
| API validation and publication boundary | PASS | Live invalid pagination returned **422**; `/api/v1/questions` returned **404**. Populated metadata and simulated unavailable-database/503 contracts passed in-process against the tested application. |
| Deployed code identity | PASS | SHA-256 comparison confirmed all **19 application Python files** in the running API container match the workspace. No application rebuild/restart was needed. |
| Complete default regression suite | PASS | **37 passed, 3 skipped, 0 failed**, 11.71 seconds. The three skips are PostgreSQL-only checks; all three executed successfully in the PostgreSQL run. |
| Ruff, generated artifacts, lock | PASS | `ruff check .` passed; `ruff format --check .` reports **33 files already formatted**; contract/OpenAPI artifacts are current; offline lock validation resolved **40 packages**. |
| Development-data preservation | PASS | Read-only before/after snapshots and row/file hashes recorded. Initial development PostgreSQL database had no user tables; only the initial migration was added to `public`. After testing all **13 application tables remain empty**, with one Alembic revision row. All **13 existing files under data/** have identical size/SHA-256. No temporary test-schema tables remain. |

**Remaining required Phase 1 blockers: none.**

## Confirmed PostgreSQL-specific test correction

The first full PostgreSQL run produced **37 passed, 1 failed**. The failure was in the test harness: Alembic's generic server-default comparator tried `SELECT '[]'::json = '[]'`, but PostgreSQL `json` has no equality operator. This was not a failed application migration or a schema difference.

The schema test now compares JSON defaults as `jsonb`, while retaining ordinary comparison for other types. A separate live PostgreSQL regression deliberately changed a JSON default in its disposable test schema and confirmed the comparator detects the drift. The final full PostgreSQL suite then passed. The original failing JUnit output is retained as evidence; the final output is stored separately.

No database models, frozen migration, application behavior, dependencies, or frontend contracts changed during this final verification. Changed files: `tests/test_database.py` (comparator and PostgreSQL regressions), new `scripts/verify_phase1_runtime.py` (read-only evidence collection), this report, its historical archive, and evidence artifacts. Earlier Phase 1 failure-path fixes are documented in the historical audit and were rerun successfully on PostgreSQL.

## Executed commands

Commands ran from `D:\Test Engine`. Docker and local socket access required sandbox escalation; no approval rejection occurred.

```powershell
# Inspect only this project's existing services and database identity/schema state
docker compose ps --format json
docker compose version
docker compose config --services
docker compose exec -T db psql -U konkur -d konkur -Atc "SELECT current_database(), current_user, current_setting('server_version'), current_setting('server_encoding'); SELECT schemaname, tablename FROM pg_tables WHERE schemaname NOT IN ('pg_catalog','information_schema') ORDER BY 1,2;"
docker compose exec -T api alembic current

# Read-only fingerprints before migration
$env:DATABASE_URL='postgresql+psycopg://konkur:konkur_local@127.0.0.1:5432/konkur'
.\.venv\Scripts\python.exe scripts/verify_phase1_runtime.py --output docs/evidence/phase1-final-before.json

# Add initial schema to the verified empty project development database
docker compose exec -T api alembic upgrade head
docker compose exec -T api alembic current
docker compose exec -T api alembic check

# Final complete PostgreSQL suite (after correcting the test comparator)
$env:TEST_DATABASE_URL='postgresql+psycopg://konkur:konkur_local@127.0.0.1:5432/konkur'
.\.venv\Scripts\python.exe -m pytest -q --basetemp .cache/pytest-final-postgresql-02 --tb=short -o faulthandler_timeout=30 --junitxml=docs/evidence/phase1-postgresql-pytest-final.xml

# Complete default SQLite regression suite, in a separate process
Remove-Item Env:TEST_DATABASE_URL -ErrorAction SilentlyContinue
.\.venv\Scripts\python.exe -m pytest -q --basetemp .cache/pytest-final-sqlite-01 --tb=short -o faulthandler_timeout=30 --junitxml=docs/evidence/phase1-sqlite-pytest-final.xml

# Live catalog/API checks and before/after preservation comparisons
.\.venv\Scripts\python.exe scripts/verify_phase1_runtime.py --output docs/evidence/phase1-final-runtime.json --baseline docs/evidence/phase1-final-before.json --verify-catalog --api-base-url http://127.0.0.1:8000
.\.venv\Scripts\python.exe scripts/verify_phase1_runtime.py --output docs/evidence/phase1-final-after.json --baseline docs/evidence/phase1-final-runtime.json --verify-catalog --api-base-url http://127.0.0.1:8000

.\.venv\Scripts\ruff.exe check .
.\.venv\Scripts\ruff.exe format --check .
.\.venv\Scripts\python.exe scripts/export_contracts.py --check
.\.tools\bin\uv.exe lock --check --offline --cache-dir .cache/uv
```

The source-hash comparison also read the API container's installed `konkur` files with `docker compose exec -T api python -c ...`. Final Compose state and migration status were rechecked after both suites. No volumes were deleted, databases reset, unrelated services changed, or existing evidence files overwritten. Migration downgrade and schema cleanup inside tests affected only newly created disposable test schemas, never `public` or another service/database.

## Evidence

- [Before migration: database and existing-file fingerprints](evidence/phase1-final-before.json)
- [Live PostgreSQL catalog and HTTP response verification](evidence/phase1-final-runtime.json)
- [Final preservation/catalog/API verification](evidence/phase1-final-after.json)
- [Final PostgreSQL JUnit: 40 passed](evidence/phase1-postgresql-pytest-final.xml)
- [Final default JUnit: 37 passed, 3 PostgreSQL-only skips](evidence/phase1-sqlite-pytest-final.xml)
- [Initial PostgreSQL run showing the comparator failure](evidence/phase1-postgresql-pytest.xml)
- [Running container application hashes](evidence/phase1-container-source.json)
- [Initial Compose service state](evidence/phase1-compose-services.ndjson), [final state](evidence/phase1-compose-services-final.ndjson)

Each suite emitted one unsuppressed third-party Starlette/AnyIO `BlockingPortal` deprecation warning. No test errors or failures remain in either final suite.

## Boundaries of this acceptance

This PASS covers Phase 1's synthetic-fixture ingestion, PostgreSQL persistence, API contracts, diagnostics, traceability, and development setup. **Real Persian booklet transcription/formula accuracy and independent consuming-frontend sign-off remain NOT TESTED**, and are not represented as Phase 1 implementation acceptance results. The [real-PDF evaluation workflow](real-pdf-evaluation.md) remains ready for execution before selecting Phase 2 OCR/segmentation behavior or making accuracy claims. There is still no OCR, question segmentation, automatic classification, official-answer matching, or question publication.
