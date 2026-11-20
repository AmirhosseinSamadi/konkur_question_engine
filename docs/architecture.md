# Architecture

Phase 1 is a synchronous, independently runnable ingestion service. FastAPI exposes metadata; a separate CLI performs document work. Both use the same configuration, schemas, and SQLAlchemy models. There are no frontend, external API, OCR, or cloud dependencies.

```mermaid
flowchart LR
  PDF[Local PDF + explicit source JSON] --> CLI
  CLI --> Registry[Checksum source registry]
  Registry --> DB[(PostgreSQL)]
  CLI --> Inspector[PyMuPDF page inspector]
  Inspector --> Raw[Raw text + blocks + images + diagnostics]
  Raw --> DB
  Inspector --> Files[Snapshots + PNG previews + page JSON + reports]
  DB --> API[FastAPI metadata routes]
  Editorial[Future human editorial workflow] -.-> Canonical[Canonical questions and approval evidence]
  Raw -. evidence .-> Editorial
```

## Boundaries

`core` handles environment settings. `db` contains persistence mappings and session construction. `schemas` defines strict external contracts with snake_case names. `registry` handles source identity; `ingestion.pdf` handles page inspection without database access. `ingestion.service` orchestrates checkpoints and reports; `storage` performs atomic file replacement. The API reads only exams/subjects and their booklet/topic metadata. The CLI accepts a PDF and an explicit metadata file.

The initial migration is frozen DDL, independent of later model changes. API startup never creates or changes tables. Production uses PostgreSQL; SQLite exists to support fast, offline behavioral tests. Database-dependent tests can run unchanged against isolated PostgreSQL schemas.

## Evidence and canonical content

Source documents retain original supplied metadata, checksum, byte size, original filename, acquisition time, local evidence path, and PDF metadata. Runs retain their submitted metadata, extractor versions, settings, timestamps, and failures. A run owns immutable page results with native-order text blocks and image occurrences. The database retains raw text even if a preview or JSON artifact fails.

NUL-containing evidence is an explicit exception to the database projection: the original page artifact retains those values unchanged, while the database omits the affected fields and stores a failure diagnostic. Other pages continue. Report checkpoint writes are best effort and cannot roll back page database data; report errors remain attached to the original run and returned CLI report.

Canonical questions, options, assets, answer keys, and review records are separate tables. Ingestion never inserts into them. A page's `successful` state means only that configured inspection stages completed without a review heuristic or error. It is not a content approval or accuracy measurement. Every report explicitly says `publication_status: unreviewed`.

## Transactions and failures

A run is committed before file access. Registration is constrained by a globally unique SHA-256; exam and booklet identities are separately constrained. Each page starts as `pending`, then receives its completed extraction state in a page transaction. Previously committed pages survive later failures. Extraction stages catch and identify errors individually so a failed text operation can retain geometry/images/preview.

Run/page JSON files use temporary files and atomic replacement on the same filesystem. The run report is checkpointed before page persistence, providing filesystem evidence if the database fails. These are not distributed transactions: a crash can leave a running run, pending page, or a file ahead of its database row. Explicit retry creates a new run; it does not overwrite old evidence. A hard process kill or filesystem failure cannot guarantee a final journal write. If both database and storage are unavailable, the CLI emits the rejection/error JSON to stdout and exits nonzero.

The source registry uses uniqueness constraints and savepoints for ordinary concurrent registration races. Inspection itself is single-process, sequential page order. There is no queue, multi-host lock, automatic resume, or scheduling service. Operators should serialize retries for one document. PyMuPDF work should run in separate processes if parallelism is added later.

## Extension points

- An OCR/vision adapter can consume stored page snapshots/previews and create a separate extraction run with its own versioned evidence.
- A segmentation editor can reference raw page IDs and unrotated bounding boxes while creating draft canonical questions.
- A controlled taxonomy import can populate subjects/topics without automatic classification.
- A review service can validate four options, subject/topic coherence, assets, and provenance in one transaction, then record the reviewer decision.
- Official answer ingestion can retain a separate answer-key source and verified references; matching is not implemented.
- Storage operations can be replaced with an object-storage adapter while preserving checksums and references.

The current API has no write endpoints, authentication, question publication, or asset serving. Keep the development API local. Any later public question endpoint must select only approved, fully validated canonical records and use the v1 serialization validators.
