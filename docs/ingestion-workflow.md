# Ingestion workflow

1. Prepare a local PDF and explicit [source metadata](../examples/source-metadata.json). Required fields include exam year/calendar/field/level/organizer/title, booklet code/title, document type, source title, publisher, and timezone-aware acquisition date. The source URL is optional and is never fetched.
2. Apply migrations, then run `uv run --locked konkur ingest path/to/file.pdf --metadata path/to/source.json`.
3. The CLI validates metadata; rejected requests receive a filesystem rejection journal. A valid request receives a committed extraction-run audit row before file access.
4. The service copies the input into the run directory while hashing exactly those bytes with SHA-256. It registers source metadata before PDF parsing, so corrupt/unreadable documents with readable bytes remain traceable. Missing files leave an audit run without a source row.
5. The registry checks the checksum. A new checksum registers the exam/booklet and source in a transaction. An existing checksum reuses the source; metadata with a different exam identity, booklet code, or document type is rejected and audited. Later delivery URLs/acquisition dates may differ; the original source metadata stays unchanged while every run retains its submitted metadata.
6. Normal duplicate imports record a `skipped` run and link the previous non-skipped run/report. They do not add pages or overwrite source metadata. `--retry` explicitly creates a fresh extraction run with fresh page IDs. A duplicate of a failed, partially failed, or still-running extraction exits nonzero so skipped registration is not mistaken for extraction success.
7. PyMuPDF validates PDF type, password requirements, and page count (default maximum 2,000). PDF metadata and page count are saved. Repaired documents are marked for review. Encrypted files are recorded as failed; no decryption or password guessing occurs.
8. Pages are processed in original document order. A pending page checkpoint precedes inspection. The inspector retains geometry, raw text, blocks/lines/spans with bounding boxes/font metadata, image occurrence metadata, vector drawing count, and a PNG preview. Stages record independent errors and preserve partial outputs.
9. Structured page JSON, page data in the database, and the run report are persisted. The CLI prints the report JSON. Keep these files as evidence; no canonical question or official answer is created.

## Evidence directory

```text
data/
  runs/<run_uuid>/
    input.pdf                 Byte-for-byte snapshot from this attempt
    page-0001.png              Rotated page preview at configured DPI
    page-0001.json             Traceable extraction payload
    ...
    report.json               Checkpointed run outcome and page summary
  rejected/<request_uuid>.json Metadata/configuration/request rejection journal
```

Each attempt retains its own snapshot, including duplicates. The source points to the first registered snapshot. Storage deduplication and retention/garbage collection are future operational work; do not remove run directories while their files remain referenced. Persisted paths are absolute for the active installation. Moving storage requires an explicit database path migration.

Each page JSON includes `schema_version`, source-document ID, run ID, extraction-page ID, SHA-256, page number, geometry, text blocks, images, preview path, diagnostics, and status. Raw text is never reconstructed from a guess. Image metadata includes original xref (zero can mean inline/unresolved), width/height, bounding box/transform, and `digest_md5` from PyMuPDF; this digest is distinct from document/media SHA-256. Phase 1 inventories images but does not crop/export question assets.

If extracted text or a nested evidence field contains NUL characters, `database_unsupported_text` marks the page failed. The page artifact retains the original field unchanged, and `database_omitted_fields` lists fields omitted from the database projection (null/empty). This prevents PostgreSQL text-adaptation failures from aborting later pages. No replacement text is fabricated.

## Quality states

| Page state | Meaning |
| --- | --- |
| `successful` | Configured operations completed with no review heuristic; content remains unverified. |
| `review_required` | Operations completed but images, vector drawings, sparse text, repaired PDF, unmapped glyphs, or Persian/Arabic reading order need visual inspection. |
| `failed` | At least one page stage failed; any available text/geometry/preview is retained. |
| `pending` | Inspection did not finish, e.g. interruption or persistence failure; never count as successful. |

Sparse or absent text plus images yields `ocr_candidate`. Blank/vector-only pages are distinguished by `sparse_or_blank_text` and any vector diagnostics. These are heuristics, not a reliable scanner detector. There is no OCR, formula reconstruction, question segmentation, answer matching, or accuracy score.

Run `completed` permits review-required pages. Mixed page failures yield `completed_with_errors`; all-page failure or document/run-level failure yields `failed`. Run reports count each page state separately and include `expected_page_count`, so unattempted pages can be detected after a run failure. A skipped run has no pages of its own and links prior evidence.

A report-write error also yields `completed_with_errors` for an otherwise completed extraction. Its page-failure count can be zero; the run-level storage diagnostic explains the nonzero exit code. Errors on skipped attempts likewise produce a nonzero exit code.

Exit code 0 means inspection completed (possibly requiring review) or a duplicate references a completed extraction. Exit code 1 means a failed/partially failed run, rejected request, or duplicate whose previous extraction is incomplete/failed. Argument syntax errors use argparse's exit code 2.

## Recovery and limits

Inspect failed run diagnostics, the page JSON, and the source snapshot. Correct operational issues and rerun with `--retry`; retain previous runs for comparison. A hard crash can leave `running`/`pending` records, and the service does not guess whether another process is still active. Operators must resolve that condition and serialize retries. Database rollback cannot erase already committed pages. A database outage leaves a filesystem emergency report when storage is available. Filesystem failures are reported in database diagnostics where possible, or stdout if neither persistence layer works.

A `report_write_failed` diagnostic means `report.json` may be stale or absent. Report checkpoint writes are independent of page database commits, so the original run and extracted database page data survive this error. The returned CLI report and database run record the failure; the command exits nonzero. Reconcile files against the original run before retrying.

Preview rendering refuses pages exceeding 20 million pixels at the configured DPI. Set `PREVIEW_DPI` lower for large pages; image inspection and vector enumeration still need memory proportional to document complexity. Treat local PDFs as untrusted input and run the CLI in an appropriately resource-limited process for unattended workloads. There is no public upload endpoint or hosted service in Phase 1.
