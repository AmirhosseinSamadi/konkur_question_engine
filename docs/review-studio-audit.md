# Review Studio integration audit

Inspected 2026-11-07 before implementation. Scope: local extraction review and exchange delivery only.

## Existing repository

The production service uses FastAPI 0.121.0, Pydantic 2.12.3, SQLAlchemy 2.0.44, PyMuPDF 1.26.6 and Alembic. `konkur.api` exposes health and exam/subject metadata; its PostgreSQL ingestion schema and `question-v1` contract are different from the friend's exchange format. Existing pytest tests cover ingestion, database integrity, CLI, contracts and metadata routes. Ruff and contract regeneration checks are documented in the root README. The isolated 1405 OCR benchmark is unrelated to this 1404 review task.

## Actual handoff

`data/handoff/1404/Konkur1404_Phase1/` contains originals (standalone JSON and COMPLETE ZIP), the standard-library `tools/engine.py` exporter/validator, 11 unittest checks, SHA256SUMS, and a complete `export/` tree. `exchange.all.json` and `exchange.import-ready.json` contain 115 records. Provenance supplies the source section, page, record and crop for each question; all 115 crops and 25 page scans are available. Runtime image paths are `books/1404/...`.

The exporter explicitly selects the COMPLETE archive; the standalone JSON differs in 90 questions and must not be merged silently. It preserves official keys from the included key JSON, which is a supplied artifact rather than independently authenticated official evidence. Q31 retains answer 3 and conflict status. Q79/Q112 have editorial concerns; Q11–25 rely on full-page passage images. All chapters are null; no taxonomy or explanation should be invented.

## Integration decisions and risks

- Reuse FastAPI/Pydantic/SQLAlchemy without adding a frontend build system. Use a separate app and local SQLite review database; never create tables in the ingestion database or change its contracts.
- Load immutable exchange/provenance and source images read-only. Pin handoff checksums to the review database. Stable IDs are `field-level-year-number`.
- Persist drafts separately and append reviewer-attributed history. Optimistic revisions prevent multiple tabs silently overwriting each other. Invalid drafts may be saved, but cannot be approved or released. Browser recovery and visible save/error state protect interrupted edits.
- Review status is distinct from structural validation and supplied key provenance. Known flags remain visible after review and need explicit acknowledgement. Supplied official answers and original conflict status cannot be silently replaced by independent calculations.
- Reuse `engine.export` to create a new baseline package, apply only approved review snapshots, then call `engine.validate` with the explicit selected count. Drafts never appear in releases. Full-set release requires all 115 reviewed; reviewed-subset packages clearly state scope.
- The handoff validator is not an HTML sanitizer. Preview rendering must allow only safe markup and allowlisted local images; release validation adds a safety gate while retaining the existing validator unchanged. Bind to loopback, reject foreign origins/hosts, and require a same-origin request header for mutations.
- All original images/records remain available; editing rich text must not remove required source/passage image references. Math notation stays in MathJax delimiters. Vendor a pinned local renderer for offline use.
- Use a separate port (8765), no Docker changes, OCR, Supabase, student features or educational-platform backend. Preserve handoff bytes and the production source/config files; verify preservation after tests.

Implementation and actual verification evidence will be recorded in `docs/review-studio.md`.
