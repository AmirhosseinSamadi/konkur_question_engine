# Konkur Studio on Windows

Double-click `Launch-Konkur.cmd`. Open <http://127.0.0.1:8877> in Chrome or Edge.
The launcher uses the existing `.venv`. If it is missing, run `uv sync --locked` from the
repository. Leave the launcher window open while working. Ctrl+C stops the local server.

New exams live in `data/konkur-studio`. The dashboard provides read-only snapshots of the
existing 1404 and 1405 workspaces. The original standalone Review Studio commands remain
available for review work that already belongs to those workspaces.

1. Select the exam PDF and enter the field, degree, year and printed booklet type.
   Enter the question page range where available. For a last-page key in the same PDF,
   set the key pages. For a separate key, select its PDF and optionally limit its pages.
2. Select **بارگذاری و شروع پردازش**. Follow the stage and counts on the card. For an
   interrupted or failed job, resolve the displayed cause and select **ادامه**. A vision
   outage also offers **ادامه با پردازش محلی**.
3. Open the workspace. Compare the source image with the statement, numbered options and
   reading context. Save a draft with your reviewer name. Use the high-risk filter to focus
   on missing content and suspicious fields. Ctrl+S saves. Alt+← and Alt+→ navigate.
4. Use the crop tool for the relevant scientific figure. Keep diagrams as images and give
   them Persian alt text where possible. A figure crop creates a stable asset and marker
   that can be moved to the appropriate position in the statement or option. Use the common
   passage editor for detected Reading groups and verify their boundaries before approval.
5. To confirm a key entry, inspect the supplied key PDF and compare the printed number and
   booklet type. Save the question number first. Enter the printed choice or choices, add
   evidence notes, and explicitly confirm the mapping. A blank answer is appropriate only
   for a confirmed deleted or unanswered entry. Unreadable or absent entries stay unresolved.
6. Choose **خروجی پیش‌نویس / بازبینی** and build a Draft ZIP. Review `validation.json` and
   `provenance.json`, including excluded candidates and unresolved warnings. The export
   uses the receiving content contract. Drafts with a null explanation keep draft status.

## Local OCR

Selectable text uses PyMuPDF. Raster or predominantly scanned pages use the existing
isolated Persian PP-OCRv5 worker. The verified Windows setup has its Python executable at
`benchmarks/ocr_eval/environments/paddle/.venv/Scripts/python.exe` and the existing
`PP-OCRv5_mobile_det` and `arabic_PP-OCRv5_mobile_rec` weights under
`benchmarks/ocr_eval/.models/paddlex/official_models`. The setup and pinned OCR environment
are described in [the OCR benchmark setup](../benchmarks/ocr_eval/README.md).
Set `KONKUR_PADDLE_PYTHON` to use another installed equivalent Python environment.

For a repeat of the exact 1405 fixture, the existing OCR can be reused. Use a separate
workspace path for acceptance runs. The source PDF, page geometry, image hashes and
per-page results are verified before reuse.

```powershell
.\Launch-Konkur.cmd --workspace data/konkur-acceptance --ocr-summary data/benchmarks/1405-phase3a-20261110/attempt-02/paddle-300/summary.json
```

Select pages 2–26 for questions and 27 for the embedded key in this fixture. Verify the
printed booklet metadata yourself when preparing an actual submission.

## Optional visual transcription

The application launches in local processing mode. Enable visual transcription for an
individual exam after checking the current model supports images and JSON output in the
[model catalog](https://ai.google.dev/gemini-api/docs/models) and confirming project access
and appropriate billing tier in Google AI Studio. The [pricing table](https://ai.google.dev/gemini-api/docs/pricing)
describes public tiers. Actual quota belongs to the specific project and model.

Configure the environment of the launcher:

| Setting | Meaning |
|---|---|
| `GEMINI_API_KEY` | Secret provided by the operator's environment |
| `KONKUR_VISION_MODEL` | Exact available Gemini model identifier |
| `KONKUR_VISION_IMAGE_JSON_MODEL` | Same exact ID after verifying image and structured JSON support |
| `KONKUR_VISION_TIER` | `confirmed-free` after checking the project and quota |
| `KONKUR_VISION_REQUESTS` | Generation cap per exam and PDF identity, default 4 |
| `KONKUR_VISION_PER_QUESTION` | Cap per question, default 1 and maximum 2 |
| `KONKUR_VISION_EXAM_TOKENS` | Total reserved tokens, default 16000 |
| `KONKUR_VISION_INPUT_TOKENS` | Input cap per request, default 4096 |
| `KONKUR_VISION_OUTPUT_TOKENS` | Output cap per request, default 2048 |

Paid mode additionally requires an operator to choose `paid` and explicitly set
`KONKUR_AUTHORIZE_PAID_VISION=yes`. The browser receives no secret. API calls use the fixed
Google HTTPS host. The provider verifies model metadata and counts tokens before generation.
Metadata and counting calls have separate bounded ledgers. A generation reservation is
persisted before dispatch. Transcriptions are cached by exact input hash, model, prompt
and schema. The accepted provider policy remains explicit on each new job.

Inspect the optional alternate reading in the question editor. Transferring a single
field is an editable draft change. Inference does not choose the right symbol, alter the
existing option order, generate an answer key, or substitute figure descriptions for pixels.
No experimental quality-triggered retry is enabled. API failures pause the job. An explicit
resume respects Retry-After and the existing budget. For an ambiguous interrupted request,
continue with local processing. Preserve source images and previous readings.

## Storage and recovery

One loopback server owns a workspace at a time. Its `jobs.sqlite3` uses a versioned SQLite
schema. Each exam has the existing review database and versioned package directory.
Uploads and source evidence are content-addressed. Page results and stage commits are
validated when resumed. An in-progress cancel keeps completed checkpoints and drafts.
Stopping during import leaves either a committed batch or a resumable job.

For a backup, stop this launcher, wait for it to exit, and copy the entire workspace to a
new location. Keep the launcher path and cache inputs with the backup. Also keep the immutable
handoff if legacy snapshots are needed. To restore to the same original path, first preserve
the current folder as a separate copy. Point at a restored working copy and keep checkpoint
paths valid. Keep both copies until examination, source checksum verification and package
validation succeed. Existing review databases required no migration for this integration.

The tested configuration targets one local operator per workspace. A remote or multi-user
deployment would need access control, transport security and isolation of PDF parsing workers.

## Supervised release workflow

For the original 1405 PDF, select question pages `2-26`, embedded key page `27`, and booklet
type `A` (cover control 135A). The printed-number inventory is bound to the PDF checksum.
Open **بررسی پوشش و شماره‌ها** from the exam card. Progress uses the number of printed
questions. The list can also contain preserved OCR evidence, including merged crops.
The coverage endpoint in that workspace is `api/studio/coverage`.

1. Reconcile the printed number and page against the source. For an intake draft,
   transcribe into the empty statement and add only choices visible on the page. For
   a merged crop, edit the separate intake draft for each printed number. Source crops
   have safety margins and the full page remains available.
2. Compare scientific readings with the printed symbols. Transfer individual fields where
   appropriate, make corrections in the draft, and crop real figures directly from the
   source. A model box is a proposal. A visible disagreement calls for review.
3. In the key panel, choose the page and open its image. Save the literal cell as an
   **unverified observation** if provenance, legibility, or scoring is uncertain. A
   conditional scoring rule stays in the observation. To confirm an ordinary scanned
   cell, check official provenance and the printed mapping, enter its exact value,
   a reviewer name and notes. Explicit withdrawal is a separate choice. A conflicting
   subsequent observation suspends the confirmed answer until reconciliation.
4. Download the Draft ZIP. Check the exclusions, the referenced images and the
   validation report. The final 1405 acceptance package is an isolated QA draft.

The reviewed 1405 inventory accompanies this exact source PDF. A different edition,
including a rescanned copy with a different checksum, requires its own source-marker audit.
Previously opened workspaces retain their original import state. Submitting the same PDF
under the updated processing profile creates a separate job and preserves earlier edits.
Use the existing workspace for any review work already in progress.

To limit optional generation to chosen source crops, repeat the launcher option
`--vision-image-sha256 HASH` for each crop. Obtain the SHA-256 from the coverage report.
The usual Free Tier attestation, explicit vision selection, generation and token budgets
still apply. Earlier successful responses can be reused by exact hash, model and settings.
