# Phase 2B audit and integration decisions

Audited 2026-11-08 before implementation. Authoritative input: `docs/CONTENT_STANDARD.md`, §1, including D-12. The supplied standard is not edited.

## Existing implementation and incompatibilities

The FastAPI/Pydantic/SQLAlchemy application separates the local SQLite Review Studio from production PostgreSQL ingestion. Existing review snapshots/history use the previous exchange record (scalar/null answers, optional code/context, `books/1404/...` images embedded as HTML). The immutable 1404 handoff includes a standard-library archive exporter/validator and 115 complete candidate records. It remains source evidence and a legacy reproduction path; its frozen validator cannot certify the latest contract.

The latest standard adds booklet type, nullable course, array answers (including empty arrays), shared passage/lang and authored. Images become relative PNG/WebP assets with indexed placeholders and width <=1200. D-12 permits null explanation for import as draft and rejects empty explanation; review approval is not publication. Source key artifact and COMPLETE metadata both identify booklet 335C; its type is C. Course/chapter stay null until explicitly assigned, because no authoritative course mapping/catalog was supplied.

Passage boundaries come from the COMPLETE archive, not guessed question ranges: cloze 8–10, reading groups 11–15, 16–20 and 21–25. Only cloze has source text. Reading groups retain original page images; any new transcription remains a separately attributed, unverified draft until an actual reviewer decides otherwise.

## Implementation boundary

- Preserve original records/assets, existing review history, production API/schema and legacy reproduction. Add a contract adapter/validator/package endpoint, with the current Studio exporting the latest contract by default. Legacy `/exports` remains available for old callers/tests and is clearly labelled; it does not claim current-standard compliance.
- Add local workspace tables for content assets, metadata and canonical shared passages with revisions/audit events. Do not rewrite old review snapshots. Content edits invalidate effective review approval until explicitly reviewed again; they never publish anything.
- Crop only allowlisted immutable source PNGs with deterministic PyMuPDF operations. Store new immutable PNGs and pixel/source/hash provenance under the review workspace, <=1200px wide. The statement uses indexed placeholders; assets remain independently stored and audited. Persian alt text is workspace/package provenance: the supplied contract's image array supports paths, not alt objects.
- Keep canonical shared text once per group; project precisely identical strings into every member during export. Retain paragraph breaks/emphasis/underlines/blanks without creating an OCR pipeline. No automatic transcription verification.
- Apply the receiving HTML/SVG allowlist and conservative safe attributes. No style, script, external references, executable handlers or SVG foreign content. Math remains text with original delimiters; SVG is restricted to svg/rect/line/text.
- An import-valid record with null explanation is eligible for a draft package; no question JSON gets an invented publication-status field. A separate machine-readable report records draft requirements and unresolved content warnings.

## Authored scope clarification

The user explicitly limited Phase 2B to historical questions (`authored:false`) with existing IDs. A proposed creator/system-assigned immutable `authored_id` such as `auth-dsa-0001` is **pending receiving-developer approval**. No automatic authored IDs, authored editor or extension to the official contract is implemented.

Actual implementation, tests and limitations will be documented in `docs/phase2b-content-assets.md`.
