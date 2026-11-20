# Question contract v1

The authoritative Pydantic contract is `src/konkur/schemas/question.py:QuestionV1`. Its exported [JSON Schema](contracts/question-v1.schema.json) is for frontend type generation and structural validation. The [example](../examples/question-v1.json) is **synthetic**: UUIDs and the all-zero checksum are placeholders, the answer is unmatched, and content is pending review. It is not extraction evidence.

All external names use snake_case. `schema_version` is the literal string `1.0`; API paths remain `/api/v1`. Unknown object fields are rejected. UUIDs serialize as strings. Timezone-aware timestamps use ISO 8601; source page numbers are one-based. Breaking changes require a new contract/API version; regenerate and review committed schema/OpenAPI diffs with the frontend developer.

| Field | Meaning |
| --- | --- |
| `exam` | ID, explicit year/calendar, field, level, organizer, and title. |
| `booklet` | ID, stable code, display title. |
| `question_number` | Positive integer within booklet. |
| `original_number` | Exact printed display number/label, e.g. `۱`. |
| `subject`, `topics` | Explicit editorial taxonomy references; no automatic classification. |
| `content_markdown` | Canonical Markdown, with LaTeX preserved as text. |
| `options` | Exactly four options, ordered by positions `1, 2, 3, 4`; original labels preserved. |
| `media_assets` | IDs, media kind/type, URI, SHA-256, optional alt text/option position, source page and bbox. |
| `official_answer` | Status, optional option position, answer source references, actor and verification timestamp. |
| `source_reference` | Document ID/checksum, extraction run ID, ordered page IDs/numbers/bboxes and coordinate convention. |
| `review` | Pending/approved/rejected status, reviewer, reviewed time, optional notes. |
| `created_at` | Timezone-aware creation timestamp. |

Markdown/LaTeX content is opaque text to the backend. The frontend should render `$...$`/`$$...$$` using its chosen math renderer, use Persian/RTL presentation, and sanitize rendered Markdown. The extractor does not infer LaTeX, repair formulas, normalize Persian characters, or reorder RTL text.

`official_answer.status = official` requires a selected option, source reference, verifier, and verification time. `unmatched` cannot assert an option. Question approval requires reviewer and time. These semantic conditions, unique ordered options, ordered unique source pages, and bbox ordering are enforced by Pydantic validators. Generated JSON Schema captures types, lengths, ranges, and required fields but does not encode every cross-field validator. Consumers must not treat JSON Schema structural validation as editorial approval.

Bounding boxes use `{x0, y0, x1, y1}` in unrotated PyMuPDF page points (72 per inch), top-left origin, x increasing right and y increasing down. Page artifacts retain rotation matrices and crop/media boxes. Convert to the rotated preview with that matrix, then multiply by preview DPI / 72. Do not apply raw PDF bottom-left coordinates directly. Native text-block order is preserved separately from any future reading-order interpretation.

Phase 1 exposes only `GET /health`, `GET /api/v1/exams`, and `GET /api/v1/subjects`. Health checks database connectivity and returns 503 when unavailable; it is not a migration-readiness probe. Metadata responses use `schema_version`, `items`, `limit`, and `offset`. Exams contain booklets; subjects contain topics. Ordering is deterministic (exam year descending then UUID; subjects by code; children by code).

There is no question API endpoint yet. The contract can describe a complete pending editorial question, but incomplete database drafts cannot serialize through it. A future public endpoint must select only approved records and validate the full aggregate. Raw extracted pages must never be returned under an approved-question response contract.
