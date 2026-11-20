# Phase 1 acceptance audit

Date: 2026-11-04 (Asia/Tehran). Scope: existing Phase 1 code, delivery report, tests, contracts, runtime discovery, and confirmed defect fixes. **No Phase 2 implementation.**

**Verdict: Phase 1 is not yet accepted as ready for Phase 2. Live PostgreSQL migration/integration verification remains BLOCKED.** No unresolved defect reproduced by this audit remains; PostgreSQL/Compose execution and real-document fidelity cannot be inferred from the passing offline tests.

| Area | Status | Evidence / remaining action |
| --- | --- | --- |
| Repository and delivery-report inspection | PASS | Modular implementation and 13 tables present; original report correctly disclosed its SQLite-only integration results. Workspace still has no Git metadata. |
| Models versus frozen Alembic migration | PASS | Migrated SQLite schema comparison includes types and server defaults; upgrade/downgrade/upgrade passes. Offline comparison of all 13 tables covers PostgreSQL-compiled column types, nullability, defaults, PK/unique/check/FK constraints, names, referential actions, and indexes. Head remains `0001`. |
| PostgreSQL SQL compilation | PASS | `alembic upgrade head --sql` emitted a transaction with 13 application tables plus `alembic_version`. This is **not** database execution. |
| Docker / Compose startup and build | BLOCKED | No Docker command, matching installation/service/process was discovered. No service was installed, started, stopped, or modified. |
| Existing local PostgreSQL discovery | BLOCKED | No PostgreSQL tools, matching installation/service/process, or standard-port listener was discovered. Bounded probes to IPv4 ports 5432–5434 and IPv6 port 5432 found no reachable endpoint. No test/database URL or `.env` was available. No arbitrary local service was changed. |
| Live PostgreSQL migration and full integration suite | BLOCKED | **Never executed.** PostgreSQL-specific test skipped because `TEST_DATABASE_URL` was absent. Requires an explicitly identified development instance or Compose. |
| Metadata API versus committed frontend contracts | PASS | Executed health/exams/subjects responses validate against Pydantic and checked-in JSON Schemas. Returned OpenAPI equals the committed document; pagination/422, health/503, and absence of a question-publication route are tested. |
| Question v1 contract and example | PASS | Generated schema consistency, structural rejection cases, four-option ordering, approval/official-answer evidence, source ordering, and bbox validators tested. No actual question endpoint is claimed. |
| Independent consuming frontend / developer sign-off | NOT TESTED | No separate frontend code or additional frontend-owned contract was supplied. PASS above applies to the repository's agreed handoff artifacts only. |
| Sequential idempotency, provenance, checkpoints, retry | PASS | Duplicate source/page counts, conflict rejection, exam/booklet uniqueness, cross-source page rejection, native page order, checksum/artifact references, pending interruption state, and explicit retry tested. Concurrent multi-process operation remains outside the documented supported workflow. |
| Three reproduced failure-path defects before correction | FAIL (resolved) | Report-write rollback/identity loss; PostgreSQL NUL text rejection aborting remaining pages; PostgreSQL test schema cleanup skipped on migration setup failure. See corrections below. |
| Confirmed defect regressions after correction | PASS | Both early and final report-write failures, real psycopg text adaptation offline, and simulated fixture setup failure now pass. |
| Final tests / lint / formatting / generated artifacts / lock | PASS | **37 passed, 1 skipped**, 11.75 seconds; Ruff lint passes, 32 files formatted, contracts current, lock check resolves 40 packages. One unsuppressed third-party Starlette/AnyIO deprecation warning. |
| Real Persian booklet fidelity / human evaluation | NOT TESTED | Only synthetic PDFs were available. No Persian transcription, reading-order, formula, or historical-exam accuracy claim is supported. |
| Real-PDF evaluation workflow | PASS | [Procedure](real-pdf-evaluation.md) and corpus/page-review templates prepared; no OCR, segmentation, classification, or answer matching added. |

## Confirmed corrections

1. **Report checkpoint failures could discard database page results and escape with a new CLI rejection identity.** Fault injection reproduced an exception after page extraction, rolling the page update back and aborting later pages. Checkpoint writes now record `report_write_failed` without rolling page evidence back. The original run, database diagnostics, and returned report survive; otherwise-complete extraction becomes `completed_with_errors`, with a nonzero CLI exit. A disk report can remain stale/missing and is explicitly documented. Regressions cover persistent failure after the first page and failure at finalization.
2. **SQLite hid PostgreSQL's NUL text restriction.** The installed psycopg adapter actually raised `DataError: PostgreSQL text fields cannot contain NUL (0x00) bytes` without contacting a server. Injecting such an extractor result reproduced whole-run abortion before subsequent pages. The original artifact now retains the exact value; `database_omitted_fields` identifies the null/empty database projection, `database_unsupported_text` marks the page failed, and later pages continue. No replacement transcription is generated. Escaped NUL can be retained in PostgreSQL `json` input but can fail JSON-to-text operations, so affected nested evidence is also omitted from the database projection. See the primary [PostgreSQL character-type rules](https://www.postgresql.org/docs/17/datatype-character.html) and [JSON Unicode restrictions](https://www.postgresql.org/docs/17/datatype-json.html). The regression executes the real adapter offline and **does not count as PostgreSQL integration**.
3. **PostgreSQL test setup leaked its own schema when migration failed.** An offline fixture regression reproduced the missing cleanup. Setup is now inside `try/finally`; only a successfully created `test_<uuid>` schema is dropped, and engines are disposed even after migration failure. The regression uses fake connection objects and **does not contact PostgreSQL**.

No database model, migration, dependency, public API, or question schema changed. SQLite does not enforce PostgreSQL VARCHAR limits, 32-bit INTEGER bounds, timezone behavior, JSON semantics, or real concurrent transaction behavior; offline DDL checks cannot cover those. Source string-length validators cover normal registry inputs, but very large files/integer boundary inputs and server-specific behavior remain unexecuted limits. Cross-entity canonical approval rules already documented for the future write service were not implemented during this audit.

## Executed verification

Read-only discovery used command lookup, Windows service/process enumeration, standard installation paths and uninstall registry entries, TCP listener inventory, and bounded loopback probes. Discovery and API tests required sandbox escalation for OS service access/local sockets. No unrelated services or databases were modified.

```powershell
# Baseline: 32 passed, 1 skipped; Ruff/contracts/lock also passed
.\.venv\Scripts\python.exe -m pytest -q --basetemp .cache/pytest-audit-baseline-01 --tb=short -o faulthandler_timeout=20

# Before fixes: two ingestion regressions failed; fixture cleanup regression failed
.\.venv\Scripts\python.exe -m pytest tests/test_ingestion.py::test_report_write_failure_preserves_page_data_and_original_run tests/test_ingestion.py::test_nul_text_keeps_raw_artifact_and_does_not_abort_remaining_pages -q --basetemp .cache/pytest-audit-reproduce-01 --tb=short
.\.venv\Scripts\python.exe -m pytest tests/test_postgres_fixture.py -q --basetemp .cache/pytest-audit-cleanup-before-01 --tb=short

# Affected suites rerun during corrections; final complete suite:
.\.venv\Scripts\python.exe -m pytest -q --basetemp .cache/pytest-audit-final-01 --tb=short -o faulthandler_timeout=20
.\.venv\Scripts\ruff.exe check .
.\.venv\Scripts\ruff.exe format --check .
.\.venv\Scripts\python.exe scripts/export_contracts.py --check
.\.tools\bin\uv.exe lock --check --offline --cache-dir .cache/uv

# PostgreSQL OFFLINE compilation only (no connection):
$env:DATABASE_URL='postgresql+psycopg://konkur:konkur_local@localhost:5432/konkur'
.\.venv\Scripts\python.exe -m alembic upgrade head --sql
```

Offline SQL is retained locally in `.cache/acceptance-postgresql.sql`. Tests used isolated temporary databases/evidence directories; existing demo evidence was not altered. The original delivery report is preserved as the historical record.

Changed code/tests: `src/konkur/ingestion/service.py`, `src/konkur/cli.py`, `tests/conftest.py`, `tests/test_ingestion.py`, `tests/test_api.py`, `tests/test_database.py`; new `tests/test_migration_contract.py` and `tests/test_postgres_fixture.py`. Updated README, architecture, and ingestion documentation. Added this report, `docs/real-pdf-evaluation.md`, and `examples/evaluation-{corpus,page}.template.json`.

## Remaining acceptance gate

Provide Docker/Compose or an explicitly authorized development PostgreSQL URL. Start only the project database, apply `alembic upgrade head`, run `alembic check`, execute the entire suite with `TEST_DATABASE_URL`, and ingest the sample twice while checking source/page row counts. Test fixtures isolate their own schemas, but do not point the application migration command at an unrelated database. Record actual server/version/results and verify the Compose image/build when Docker is available. **Until that succeeds, PostgreSQL integration remains BLOCKED and Phase 1 is not ready for an unconditional Phase 2 handoff.**

Execute the prepared real-PDF workflow separately before choosing Phase 2 OCR/segmentation behavior or making extraction-quality claims. Independent frontend sign-off and representative real-PDF review remain untested evidence gaps; they are not represented as completed acceptance checks.
