# First real-PDF evaluation: Computer Engineering MSc 1405

Date: 2026-11-05 (Asia/Tehran). Existing Phase 1 pipeline only; no Phase 2 feature implementation.

The 27-page user-supplied booklet was ingested into PostgreSQL successfully, but **all 27 pages require review**. Fourteen pages yield empty text; thirteen yield only an identical distributor footer. No meaningful exam text, mathematical notation, code, diagram labels, or answer-table text was recovered. Page 27 is a visually identified **unverified answer-key candidate**. Operational completion is not successful transcription.

**Decision:** PyMuPDF is sufficient for registration, previews, metadata and provenance; this image-dominated document requires OCR with layout, mixed Persian/English, mathematical, diagram and table handling. No OCR was executed.

- [Detailed report, actual extraction examples, and 27-row page diagnostic table](../data/evaluation/1405-20261105-dd0185cf/evaluation-report.md)
- [Exact executed command and environment](../data/evaluation/1405-20261105-dd0185cf/ingestion-command.ps1.txt)
- [Machine-readable page diagnostics](../data/evaluation/1405-20261105-dd0185cf/page-diagnostics.json)
- [Evaluation summary and preservation checks](../data/evaluation/1405-20261105-dd0185cf/evaluation-summary.json)
- [Pipeline report and per-page evidence directory](../data/evaluation/1405-20261105-dd0185cf/evidence/runs/2bc39850-6560-48df-8212-6041f6e6ef6c/report.json)

SHA-256: `1c3ef609bcf5c6c7b2a4339f78c6f3af9676ab6c8d01f97b649c8941b8511e6c`. Run ID: `2bc39850-6560-48df-8212-6041f6e6ef6c`. Source ID: `a16460f1-68dd-458d-b5d9-aef8bf0879de`.

All 14 pre-existing files and all canonical question/option/asset/answer/review/taxonomy tables were unchanged. The source PDF's bytes and modification time were preserved. The evaluation outputs are separate from demo data. Visual observations were made by the assistant from rendered pages; subject-matter human proofreading and official answer-source verification remain outstanding.
