# First real-document evaluation: Computer Engineering MSc 1405

Evaluation date: 2026-11-05 (Asia/Tehran). Scope: the user-supplied PDF, the unchanged Phase 1 ingestion CLI, PostgreSQL persistence, diagnostic inspection, and visual comparison. No OCR, automatic classification, full question segmentation, answer-key matching, or canonical question/answer updates were implemented.

## Decision

**The current pipeline is sufficient for document registration, page rendering, evidence capture, and review triage. It is not sufficient to recover the exam content from this PDF. OCR is required; layout awareness alone cannot recover text that exists only in page images.**

The run operationally completed with **27 review-required pages, 0 successful pages, 0 failed pages, and 0 pending pages**. Those statuses describe diagnostic processing, not transcription fidelity. Fourteen pages have empty extracted text; the other thirteen return only the same distributor footer. No meaningful question, Persian passage, English exam passage, mathematical expression, code, or answer-table text was recovered by the existing extractor. The original PDF and all pre-existing data files were preserved.

## Document identity and provenance

| Item | Observed value |
| --- | --- |
| Original | `D:\Test Engine\data\raw\1405\exam.pdf` |
| Bytes | 27,543,523 (27.54 MB / 26.27 MiB) |
| SHA-256 | `1c3ef609bcf5c6c7b2a4339f78c6f3af9676ab6c8d01f97b649c8941b8511e6c` |
| Readability | PyMuPDF opened PDF 1.6; no password required; no repair reported |
| Pages | **27**, in original one-based order |
| Cover identity | Visually identifies the 1405 MSc Computer Engineering exam, exam-field code 1277, control/booklet code **135A** |
| Cover declarations | 115 questions and 250 minutes; these are visual observations, not extracted text |
| Layout | Pages 1-26 approximately 595 x 850 points; page 25 is 595 x 850 exactly; page 27 is approximately 577.92 x 593.04 points; rotation metadata 0 throughout |
| Origin | User-provided local copy. No source URL, distributor identity, or official answer-key provenance independently verified |
| PDF metadata | Creator `Adobe Acrobat 11.0`; producer `PDF Annotator 10.0.0.1011 [A-PDF Watermark 4.7.6 ]`; title/author blank |

PDF creation/modification metadata are retained in [preflight.json](preflight.json) and the run report, but are not proof of official provenance. The cover credits سازمان سنجش آموزش کشور; the distributed copy also bears `konkurcomputer.ir` branding. The registration uses `document_type=question_booklet` for the combined document and separately records page 27 as an **unverified** answer-key candidate. It does not register a second competing document for the same checksum. `acquired_at` means the first evaluation observation of this supplied copy, not a claimed download/publication time. See [source metadata](source-metadata.json) and [provenance notes](provenance-notes.json).

## Actual ingestion

Executed from `D:\Test Engine` using the existing CLI:

```powershell
$env:PYTHONUTF8='1'
$env:DATABASE_URL='postgresql+psycopg://konkur:konkur_local@127.0.0.1:5432/konkur'
$env:STORAGE_DIR='D:\Test Engine\data\evaluation\1405-20261105-dd0185cf\evidence'
$env:PREVIEW_DPI='100'
$env:MIN_TEXT_CHARACTERS='20'
$env:MAX_PAGES='2000'
.\.venv\Scripts\konkur.exe ingest 'D:\Test Engine\data\raw\1405\exam.pdf' --metadata 'D:\Test Engine\data\evaluation\1405-20261105-dd0185cf\source-metadata.json' > 'D:\Test Engine\data\evaluation\1405-20261105-dd0185cf\ingestion-cli.stdout.json' 2> 'D:\Test Engine\data\evaluation\1405-20261105-dd0185cf\ingestion-cli.stderr.txt'
```

- Exit code: **0**; CLI stderr: empty. No `--retry` was used.
- PostgreSQL: **17.6**, UTF8, database `konkur`, existing migrated project database. Docker Desktop was initially stopped; it was started and only the existing project `db` service was brought up. No volume reset or unrelated container command was issued.
- Engine: `konkur/0.1.0;pymupdf/1.26.6`; preview DPI 100, minimum text characters 20, maximum pages 2000.
- Run: `2bc39850-6560-48df-8212-6041f6e6ef6c`.
- Source document: `a16460f1-68dd-458d-b5d9-aef8bf0879de`.
- Extraction time: `2026-11-05T05:40:01.608941+00:00` to `2026-11-05T05:40:09.901747+00:00` (UTC).
- Campaign output: `D:\Test Engine\data\evaluation\1405-20261105-dd0185cf`.
- Pipeline output: `D:\Test Engine\data\evaluation\1405-20261105-dd0185cf\evidence\runs\2bc39850-6560-48df-8212-6041f6e6ef6c`.
- [CLI report](ingestion-cli.stdout.json), [pipeline run report](evidence/runs/2bc39850-6560-48df-8212-6041f6e6ef6c/report.json), [machine-readable summary](evaluation-summary.json), [page diagnostics](page-diagnostics.json).

The run folder contains the byte-identical source snapshot, **27 page JSON artifacts**, and **27 PNG previews**. All database page IDs, page numbers, run/source references, and checksums were checked. The database contains exactly 27 pages in order for this run and one registered document for this checksum. This first real-document run was not reimported merely to generate a duplicate audit record; idempotency was already accepted separately in Phase 1.

## Text and image characteristics

| Measurement | Actual result |
| --- | --- |
| Total pipeline raw-text characters | **975**, including spaces and newlines |
| Total non-whitespace characters | **702**, entirely repeated ASCII distributor/footer content |
| Persian/Arabic characters in extracted content | **0** |
| Empty-text pages | **14**: 1, 3, 5, 7, 9, 11, 13, 15, 17, 19, 21, 23, 25, 27 |
| Footer-only pages | **13**: 2, 4, 6, 8, 10, 12, 14, 16, 18, 20, 22, 24, 26 |
| Text blocks | Empty pages: 0. Even pages: 6, of which only one has non-whitespace text |
| Image occurrences | **40** total: one on each empty page, two on each footer-only page |
| Main-page raster coverage | Largest image covers approximately **97-100%** of every page's area; tiny >100% rounding is coordinate precision |
| Vector drawing counts | 5 on odd pages 1-25; 6 on even pages 2-26; 0 on page 27 |
| Pipeline flags | `embedded_images`: 27 pages; `vector_content`: 26; `ocr_candidate`: 14 |
| Replacement/NUL characters | None observed in extracted text; that does not establish usable text |

The first-page main image is **4961 x 7017** pixels; the final-page image is **2408 x 2471** pixels. Image metadata are retained, including bbox/transform/xref and `digest_md5` (not the document SHA-256). These pixels preserve much more visual detail than a 100-DPI preview. Image xres/yres fields report 96 in the observed records; do not equate those tags with the useful pixel resolution or the page placement. Do not use downsampled review previews as the only possible OCR input.

The presence of seven native fonts on even pages is also misleading: native text consists of whitespace spans plus the footer, despite dense visible question content. Full-page raster diagrams are not individual semantic diagram objects. A vector-content warning does not mean the main automata/circuit content was recovered as vectors or structured text.

### Actual extraction examples

These examples are taken from the actual pipeline artifacts. Visual observations below are labeled separately and are not represented as engine transcription.

**Page 1, cover: no extractable text** ([artifact](evidence/runs/2bc39850-6560-48df-8212-6041f6e6ef6c/page-0001.json), [preview](evidence/runs/2bc39850-6560-48df-8212-6041f6e6ef6c/page-0001.png)):

```json
{
  "page_number": 1,
  "raw_text": "",
  "text_blocks": [],
  "status": "review_required"
}
```

**Page 6, mathematics: exactly this raw text, including whitespace** ([artifact](evidence/runs/2bc39850-6560-48df-8212-6041f6e6ef6c/page-0006.json)):

```json
{
  "page_number": 6,
  "raw_text": " \n\n \n \n\n  \n\n \n\n \n\nTelegram Channel: @konkurcomputer\n[www.konkurcomputer.ir]"
}
```

The only nonblank text block on page 6 is:

```json
{
  "block_number": 5,
  "bbox": [
    42.0,
    828.1599731445312,
    429.9079895019531,
    844.6840209960938
  ],
  "text": "Telegram Channel: @konkurcomputer\n[www.konkurcomputer.ir]"
}
```

**Page 23, visible code and scheduling diagram:** the artifact contains `"raw_text": ""` and `"text_blocks": []`. The visible code is not being transcribed here or passed off as extracted output. [Artifact](evidence/runs/2bc39850-6560-48df-8212-6041f6e6ef6c/page-0023.json), [preview](evidence/runs/2bc39850-6560-48df-8212-6041f6e6ef6c/page-0023.png).

**Page 27, answer-key candidate:**

```json
{
  "page_number": 27,
  "raw_text": "",
  "text_blocks": [],
  "image_width": 2408,
  "image_height": 2471,
  "status": "review_required"
}
```


## Page-by-page diagnostics

Every row has pipeline state **review_required** and contains page-image evidence. `OCR` means the pipeline emitted `ocr_candidate`; `footer gap` means visual review still requires OCR but the footer passed the simple minimum-character threshold. `V` means `vector_content`; `I` means `embedded_images`. Manual descriptions are diagnostic observations, not automatic subject/topic assignments or canonical question segmentation. Detailed IDs, bboxes, image metadata and raw text are in the linked artifacts.

| PDF page | Raw chars / blocks | Images / vectors | Native-text diagnosis and flags | Visual review notes | Evidence |
| --- | --- | --- | --- | --- | --- |
| 1 | 0 / 0 | 1 / 5 | empty; I, V, OCR | Cover: 1405, Computer Engineering 1277, control 135A; subject/range table and instructions visible; no native text. | [PNG](evidence/runs/2bc39850-6560-48df-8212-6041f6e6ef6c/page-0001.png), [JSON](evidence/runs/2bc39850-6560-48df-8212-6041f6e6ef6c/page-0001.json) |
| 2 | 75 / 6 | 2 / 6 | distributor_footer_only; I, V; footer gap | English vocabulary and cloze test plus Persian instructions; only distributor footer extracted. | [PNG](evidence/runs/2bc39850-6560-48df-8212-6041f6e6ef6c/page-0002.png), [JSON](evidence/runs/2bc39850-6560-48df-8212-6041f6e6ef6c/page-0002.json) |
| 3 | 0 / 0 | 1 / 5 | empty; I, V, OCR | English reading-comprehension passages and questions; passage continuation crosses page boundary; native text empty. | [PNG](evidence/runs/2bc39850-6560-48df-8212-6041f6e6ef6c/page-0003.png), [JSON](evidence/runs/2bc39850-6560-48df-8212-6041f6e6ef6c/page-0003.json) |
| 4 | 75 / 6 | 2 / 6 | distributor_footer_only; I, V; footer gap | English passage continuation, questions, next passage; only footer extracted, not English exam prose. | [PNG](evidence/runs/2bc39850-6560-48df-8212-6041f6e6ef6c/page-0004.png), [JSON](evidence/runs/2bc39850-6560-48df-8212-6041f6e6ef6c/page-0004.json) |
| 5 | 0 / 0 | 1 / 5 | empty; I, V, OCR | English passage continuation and questions; all passage/question/option text is raster-only in extraction. | [PNG](evidence/runs/2bc39850-6560-48df-8212-6041f6e6ef6c/page-0005.png), [JSON](evidence/runs/2bc39850-6560-48df-8212-6041f6e6ef6c/page-0005.json) |
| 6 | 75 / 6 | 2 / 6 | distributor_footer_only; I, V; footer gap | Persian mathematics: complex notation, radicals, fractions, integrals and superscripts; none extracted; detailed preview inspected. | [PNG](evidence/runs/2bc39850-6560-48df-8212-6041f6e6ef6c/page-0006.png), [JSON](evidence/runs/2bc39850-6560-48df-8212-6041f6e6ef6c/page-0006.json) |
| 7 | 0 / 0 | 1 / 5 | empty; I, V, OCR | Multivariable/integral expressions and combinatorics; fractions and limits need spatial math recognition. | [PNG](evidence/runs/2bc39850-6560-48df-8212-6041f6e6ef6c/page-0007.png), [JSON](evidence/runs/2bc39850-6560-48df-8212-6041f6e6ef6c/page-0007.json) |
| 8 | 75 / 6 | 2 / 6 | distributor_footer_only; I, V; footer gap | Probability/statistics: piecewise density and statistical expressions; mixed RTL/LTR structure; only footer extracted. | [PNG](evidence/runs/2bc39850-6560-48df-8212-6041f6e6ef6c/page-0008.png), [JSON](evidence/runs/2bc39850-6560-48df-8212-6041f6e6ef6c/page-0008.json) |
| 9 | 0 / 0 | 1 / 5 | empty; I, V, OCR | Statistics, matrix notation, generating functions and logic; summation/parenthesis structure is image content. | [PNG](evidence/runs/2bc39850-6560-48df-8212-6041f6e6ef6c/page-0009.png), [JSON](evidence/runs/2bc39850-6560-48df-8212-6041f6e6ef6c/page-0009.json) |
| 10 | 75 / 6 | 2 / 6 | distributor_footer_only; I, V; footer gap | Logic/counting and PDA state-transition diagram with labels; language superscripts; only footer extracted; detailed preview inspected. | [PNG](evidence/runs/2bc39850-6560-48df-8212-6041f6e6ef6c/page-0010.png), [JSON](evidence/runs/2bc39850-6560-48df-8212-6041f6e6ef6c/page-0010.json) |
| 11 | 0 / 0 | 1 / 5 | empty; I, V, OCR | Automata/decidability and signal/sequence formulas; bold Latin abbreviations inside Persian prose; native text empty. | [PNG](evidence/runs/2bc39850-6560-48df-8212-6041f6e6ef6c/page-0011.png), [JSON](evidence/runs/2bc39850-6560-48df-8212-6041f6e6ef6c/page-0011.json) |
| 12 | 75 / 6 | 2 / 6 | distributor_footer_only; I, V; footer gap | Signals, transfer-function/fraction expressions, plotted waveform, then algorithms; only footer extracted. | [PNG](evidence/runs/2bc39850-6560-48df-8212-6041f6e6ef6c/page-0012.png), [JSON](evidence/runs/2bc39850-6560-48df-8212-6041f6e6ef6c/page-0012.json) |
| 13 | 0 / 0 | 1 / 5 | empty; I, V, OCR | Algorithms: recurrence relations, asymptotic notation, AVL/graph discussion; native text empty. | [PNG](evidence/runs/2bc39850-6560-48df-8212-6041f6e6ef6c/page-0013.png), [JSON](evidence/runs/2bc39850-6560-48df-8212-6041f6e6ef6c/page-0013.json) |
| 14 | 75 / 6 | 2 / 6 | distributor_footer_only; I, V; footer gap | Algorithms/probability expressions and SVM item; binomial/superscript layout; only footer extracted. | [PNG](evidence/runs/2bc39850-6560-48df-8212-6041f6e6ef6c/page-0014.png), [JSON](evidence/runs/2bc39850-6560-48df-8212-6041f6e6ef6c/page-0014.json) |
| 15 | 0 / 0 | 1 / 5 | empty; I, V, OCR | AI/search/learning material with Latin terms and complexity notation; native text empty. | [PNG](evidence/runs/2bc39850-6560-48df-8212-6041f6e6ef6c/page-0015.png), [JSON](evidence/runs/2bc39850-6560-48df-8212-6041f6e6ef6c/page-0015.json) |
| 16 | 75 / 6 | 2 / 6 | distributor_footer_only; I, V; footer gap | State table and four state-diagram options, Boolean/NOR expressions; diagram labels remain in raster; only footer extracted. | [PNG](evidence/runs/2bc39850-6560-48df-8212-6041f6e6ef6c/page-0016.png), [JSON](evidence/runs/2bc39850-6560-48df-8212-6041f6e6ef6c/page-0016.json) |
| 17 | 0 / 0 | 1 / 5 | empty; I, V, OCR | Carry-lookahead logic circuit and reset/state diagram; arrows, gate shapes and subscripts; native text empty. | [PNG](evidence/runs/2bc39850-6560-48df-8212-6041f6e6ef6c/page-0017.png), [JSON](evidence/runs/2bc39850-6560-48df-8212-6041f6e6ef6c/page-0017.json) |
| 18 | 75 / 6 | 2 / 6 | distributor_footer_only; I, V; footer gap | LUT wiring, Mealy state diagram, layered architecture options; table/diagram relationships absent from extracted text. | [PNG](evidence/runs/2bc39850-6560-48df-8212-6041f6e6ef6c/page-0018.png), [JSON](evidence/runs/2bc39850-6560-48df-8212-6041f6e6ef6c/page-0018.json) |
| 19 | 0 / 0 | 1 / 5 | empty; I, V, OCR | I/O, pipeline hazards, assembly-style instruction box, memory/cache expressions; native text empty. | [PNG](evidence/runs/2bc39850-6560-48df-8212-6041f6e6ef6c/page-0019.png), [JSON](evidence/runs/2bc39850-6560-48df-8212-6041f6e6ef6c/page-0019.json) |
| 20 | 75 / 6 | 2 / 6 | distributor_footer_only; I, V; footer gap | Large adder/block diagram, Boolean equations, CMOS transistor/capacitor figure; only footer extracted; detailed preview inspected. | [PNG](evidence/runs/2bc39850-6560-48df-8212-6041f6e6ef6c/page-0020.png), [JSON](evidence/runs/2bc39850-6560-48df-8212-6041f6e6ef6c/page-0020.json) |
| 21 | 0 / 0 | 1 / 5 | empty; I, V, OCR | Several transistor/logic schematics with labels and Boolean options; native text empty. | [PNG](evidence/runs/2bc39850-6560-48df-8212-6041f6e6ef6c/page-0021.png), [JSON](evidence/runs/2bc39850-6560-48df-8212-6041f6e6ef6c/page-0021.json) |
| 22 | 75 / 6 | 2 / 6 | distributor_footer_only; I, V; footer gap | Latch/transistor schematic followed by operating-system questions; only footer extracted. | [PNG](evidence/runs/2bc39850-6560-48df-8212-6041f6e6ef6c/page-0022.png), [JSON](evidence/runs/2bc39850-6560-48df-8212-6041f6e6ef6c/page-0022.json) |
| 23 | 0 / 0 | 1 / 5 | empty; I, V, OCR | Code block, scheduling/queue diagram, memory and TCP question; neither code nor Persian text extracted; detailed preview inspected. | [PNG](evidence/runs/2bc39850-6560-48df-8212-6041f6e6ef6c/page-0023.png), [JSON](evidence/runs/2bc39850-6560-48df-8212-6041f6e6ef6c/page-0023.json) |
| 24 | 75 / 6 | 2 / 6 | distributor_footer_only; I, V; footer gap | DNS records, routing/prefix table and IP-address options; spatial table reading needed; only footer extracted. | [PNG](evidence/runs/2bc39850-6560-48df-8212-6041f6e6ef6c/page-0024.png), [JSON](evidence/runs/2bc39850-6560-48df-8212-6041f6e6ef6c/page-0024.json) |
| 25 | 0 / 0 | 1 / 5 | empty; I, V, OCR | TCP sequence information, ER/SQL/relational-algebra content; page dimensions differ slightly; native text empty. | [PNG](evidence/runs/2bc39850-6560-48df-8212-6041f6e6ef6c/page-0025.png), [JSON](evidence/runs/2bc39850-6560-48df-8212-6041f6e6ef6c/page-0025.json) |
| 26 | 75 / 6 | 2 / 6 | distributor_footer_only; I, V; footer gap | Database dependencies, keys/indexes and small relation tables; final question numbered 115 visible; only footer extracted. | [PNG](evidence/runs/2bc39850-6560-48df-8212-6041f6e6ef6c/page-0026.png), [JSON](evidence/runs/2bc39850-6560-48df-8212-6041f6e6ef6c/page-0026.json) |
| 27 | 0 / 0 | 1 / 0 | empty; I, OCR | Strong answer-key candidate: four numbered key-table groups covering 1-115; deletion/multi-option/special remarks; large watermark; no native text. Unverified. | [PNG](evidence/runs/2bc39850-6560-48df-8212-6041f6e6ef6c/page-0027.png), [JSON](evidence/runs/2bc39850-6560-48df-8212-6041f6e6ef6c/page-0027.json) |


## Answer-key candidates and mixed document roles

**Page 27 is the only answer-key candidate identified during visual screening of all 27 pages.** Its repeated headers visibly read `شماره سوال` / `کلید`, with four side-by-side numbered groups covering 1-115. It contains deletion markers (`حذف`), a special positive-impact remark, and at least one multi-option entry. These are manual visual observations, not parsed answer records. No question-to-answer mapping, exhaustive transcription, authenticity check, or official verification was performed.

The final page differs from the booklet pages in aspect ratio and bears a large diagonal distributor watermark. The table is readable in the full-page rendering, but small cells and watermark overlap require human checking. It must not be processed as ordinary question prose, and a future answer workflow must not assume every row is a single option from 1-4. Current `answer_keys` records were not created or modified; no key was marked official or verified.

Pages 1-26 are cover/question material in visual screening, not additional answer tables. Page 1's subject/range table, page 16's state table, pages 24/26's technical tables, and option diagrams are not answer-key tables merely because they contain numbers or grids.

## Persian, reading order, mathematics and diagrams

- **Persian:** legible Persian is visible throughout technical pages, yet no Persian exam text was extracted. This is lack of semantic recovery, not a demonstrated high/low character-error score. No reference transcription or CER/WER benchmark was produced.
- **Reading order:** question bodies mostly flow vertically, with RTL prose mixed with LTR English/formulas/code, horizontal option groups, and several tables/diagrams. English reading passages cross pages 3-5. Native block order contains no exam prose here, so it cannot establish correct question/option/paragraph order. Sorting the six footer/blank blocks will not fix this document.
- **Mathematics:** page 6 visibly includes radicals, fractions, exponents and integrals; page 7 has stacked integral/limit structure; pages 10-14 contain formal languages, sums, signal expressions and recurrence/complexity notation. None of those structures appear in native extraction. Formula reconstruction was not attempted.
- **Diagrams:** state machines/PDA (10, 16-18), a plotted signal (12), logic/CMOS circuits (17, 20-22), and scheduling queues (23) remain raster content. The inspector records page image metadata but neither separate diagram crops nor relationships between labels and shapes.
- **Tables and code:** state/transition tables (16), DNS/prefix tables (24), database relation tables (26), code (23), and the key table (27) require region-aware treatment. A flat OCR string alone may lose row/column association, indentation, arrows, and option grouping.

## Failures, suspicious pages and review queue

1. **Operational failures: none.** All requested pages rendered and produced database/page artifacts; no ingestion exception or page-stage failure was recorded. `completed` and exit code 0 must not be interpreted as exam text successfully recovered.
2. **Content recovery limitation: all 27 pages.** Fourteen have no native text and thirteen contain only branding. All pages need visual review/OCR if searchable content is required.
3. **OCR triage false negatives: even pages 2-26.** The footer contributes 54 non-whitespace characters per page, exceeding the configured threshold of 20. Those pages receive image/vector warnings but no `ocr_candidate`, despite absent exam text. This is a confirmed heuristic limitation; the Phase 1 extractor was not modified to hide it. `rtl_reading_order` is also absent because the rasterized Persian supplies no Persian characters to that heuristic.
4. **High-priority reviewed exemplars:** 1 (identity/table), 3 (English body without native text), 6 (math), 10 (automaton/formal notation), 20 (circuit with equations), 23 (code/queue), 26 (relation tables), and 27 (unverified key). Additional per-page notes are in the table and [visual review log](visual-review-notes.json).
5. **Provenance and watermark:** user-supplied bundled key and distributor branding are not sufficient evidence of official answer provenance. Metadata timestamps and header text alone do not verify authenticity.

Visual method: all 27 pipeline previews were screened in seven labeled contact sheets. Pages **1, 6, 10, 20, 23 and 27** received full-page visual inspection; pages 1 and 27 were additionally rendered independently with Poppler at 140/160 DPI. This is a diagnostic review, not a full character-by-character or per-answer human proofreading pass. No source page was blank in visual screening, even where extracted text is empty. The 100-DPI previews are generally readable for triage; dense math/table cells need higher-resolution source regions for exact review.

An optional independent `pdftotext` comparison was attempted, but the executable is not installed in the bundled Poppler subset (only `pdfinfo`/`pdftoppm` are available). **No independent text-comparison result is claimed.** Its availability note is stored separately; it is not a pipeline extraction failure. No package installation or external API was used for text recognition.

## Preservation and database effects

- Original and stored run snapshot SHA-256 both equal `1c3ef609bcf5c6c7b2a4339f78c6f3af9676ab6c8d01f97b649c8941b8511e6c`; original mtime is unchanged.
- All **14 pre-existing files** outside this campaign, including demo evidence/database and the original PDF, retain identical byte size and SHA-256.
- Before/after fingerprints show `questions`, `question_options`, `question_assets`, `answer_keys`, `review_records`, `question_topics`, `subjects`, and `topics` unchanged. Therefore no approved questions or verified keys were modified.
- New database writes are limited to registry/extraction context for this input: one exam, one booklet, one source, one extraction run, and 27 page records. No canonical content was inserted.
- The source snapshot, previews and raw artifacts remain unchanged after extraction. Evaluation JSON/Markdown and contact sheets are separate review artifacts. No original file, demo directory, existing row, volume, or database was deleted/reset.
- [Before fingerprints](baseline.json), [after verification](evaluation-summary.json), [native preflight](preflight.json), [Poppler PDF info](pdfinfo.txt).

## Recommended next development step (not implemented)

Run a **small, separately versioned layout-aware OCR evaluation**, using the preserved high-resolution source imagery and manually reviewed ground truth before designing full question segmentation. A useful pilot set is pages 1, 3, 6, 10, 20, 23 and 27, covering identity/table, English prose, Persian mathematics, state diagrams, circuits, code and answer grids.

The pilot should distinguish page body, header/footer branding, question/option regions, formulas, diagrams, and table cells; handle mixed RTL/LTR order; preserve uncertain text and source-region references; retain diagrams/formulas as evidence where recognition is unreliable; and measure actual output against reviewed samples. It should test the footer-only false negative explicitly instead of treating any 20+ native characters as useful body text. A layout-only change to native extraction is insufficient here because the exam content is rasterized.

Keep OCR output in new evidence runs with engine/settings provenance; do not overwrite the native run, auto-publish questions, reconstruct unreadable mathematics, or verify/match answers. Resolve official answer-source provenance separately before any future answer-key matching. No OCR engine selection, OCR execution, full segmentation, or matching was performed in this evaluation.

## Review artifacts

Contact sheets: [1-4](contact-01-04.png), [5-8](contact-05-08.png), [9-12](contact-09-12.png), [13-16](contact-13-16.png), [17-20](contact-17-20.png), [21-24](contact-21-24.png), [25-27](contact-25-27.png).

Selected evidence: [math page 6](evidence/runs/2bc39850-6560-48df-8212-6041f6e6ef6c/page-0006.png), [PDA page 10](evidence/runs/2bc39850-6560-48df-8212-6041f6e6ef6c/page-0010.png), [circuit page 20](evidence/runs/2bc39850-6560-48df-8212-6041f6e6ef6c/page-0020.png), [code/queue page 23](evidence/runs/2bc39850-6560-48df-8212-6041f6e6ef6c/page-0023.png), [unverified final-page key](preflight-final.png).

Reviewer disclosure: visual observations were made by the assistant from rendered pages. No subject-matter human reviewer has signed off on transcription or answers. Human proofreading and official-source verification remain outstanding.
