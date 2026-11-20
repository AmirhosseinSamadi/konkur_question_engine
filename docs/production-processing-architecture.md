# Integrated exam processing

The Windows launcher runs one FastAPI application bound to loopback. It serves the
exam dashboard and the existing Review Studio under scoped exam URLs. Jobs, uploads,
candidate workspaces and versioned Draft ZIPs live in one local directory. The Phase 1
metadata API and earlier standalone benchmark tools keep their entry points.

| Responsibility | Entry point |
|---|---|
| Stream bounded uploads, register jobs, return status | `konkur.processing.app` |
| Validate PDF, identify content, persist job states | `konkur.processing.jobs` |
| Render and normalize page results | `konkur.processing.documents` |
| Segment question and option regions, retain reference crops | Existing `konkur.segmentation` |
| Run staged processing and resume checkpoints | `konkur.processing.pipeline` |
| Vision protocol, supported model lookup, token/request ledgers and cache | `konkur.processing.providers` |
| Secondary readings, safe tables and structured warnings | `konkur.processing.scientific` |
| Extract source key observations | `konkur.processing.keys` |
| Manage key confirmations and canonical Reading passages | `konkur.processing.review` using existing review content state/history |
| Import sparse drafts and export validated ZIPs | Existing `konkur.review` importer, store, renderer, validator and packager |

## Trace and decisions

Upload identity comes from immutable PDF bytes. Job identity adds exam metadata, normalized page
scope, selected key and processing profile. Uploaded files are published by checksum.
SQLite commits queue claims, state transitions and checkpoints. Only one local server owns the
queue. Stage receipts carry checksums. Import publishes a full candidate batch in a transaction.
Repeat imports with identical candidates preserve review revisions. Restart turns abandoned
running jobs into resumable interrupted jobs. The raw immutable source remains available.

Document evidence follows the segmentation schema in PDF points. The local worker prefers the
embedded text layer on text-native pages and uses isolated Persian OCR on scanned pages.
The segmentation engine yields statement/option fragments and shared context. All detected
numbers and geometry remain unverified proposals. Figures are preserved in reference crops
before any association with the question content.

The optional provider accepts a bounded single-question PNG crop and returns typed sparse
content and uncertain region boxes. Model boxes are translated back to the source coordinate
system with PDF rotation. Its primary production entry point is a fixed HTTPS Gemini transport.
The benchmark adapter and its saved responses remain separate and available for diagnostics.
Versioned prompt, exact bytes, model identity and schema determine cache reuse. The provider
protocol permits another implementation with the same typed contract.

Quality warnings include field, severity, rule and source spans. Source images stay separate
from export assets. A reviewer can select an alternate field, crop a real figure, or insert
markup for a complete rectangular model table. Unsafe markup and incomplete boxes remain in
human review. The model's reading cannot become a verified replacement without explicit
review. Current syntax checks are conservative and source quality falls outside schema validation.

Key observation and confirmation are separate state. Text rows with explicit number/value
separators can be read without guessing order. Duplicate, conflicting, mismatched and unreadable
observations are reportable. Confirmations bind printed number, source hash, reviewer, date,
notes and an optimistic revision. Changing the printed number requires new key review.
Confirmed mappings are projected at export and the immutable candidate answer stays intact.

The existing package builder verifies trace and assets, applies `CONTENT_STANDARD.md`,
and records exclusions and draft publication policy. Source flags and review status remain
independent. No receiving platform files are modified. Existing annotated data, approved
records and archives are outside the new workspace.

## Known limits

- Automatic segmentation misses questions and can merge adjacent content, especially after a
  lost question marker. Inspect every page and compare the inventory against the printed booklet.
  Fully missed questions require an additional source-traced intake path before the book can be
  considered complete.
- The text key parser does not read the scanned 1405 answer matrix. Use human mapping for
  supported existing candidates. Scanned tables and figures require visual verification.
- The current review queue uses rule-based evidence, not calibrated scientific confidence.
  A math preview confirms renderer behavior only. A source-linked position can still be wrong.
- The tested profile uses one local worker and per-page OCR process isolation. Reuse checked
  page results to avoid repeated initialization. For large scans the local OCR time dominates.
- The vision workflow and budgets were exercised with injected provider mocks. A live,
  explicitly authorized job is still required to measure project quota, pricing, service
  behavior and extraction quality.
