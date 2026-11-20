# Phase 3A: fresh execution of the 1405 examination benchmark

Assessment date: 2026-11-10T15:10:14.452374+03:30. Final decision: **NOT READY** for reusable new-exam PDF-to-validated-Draft extraction. Registration, rendering and standalone OCR work; question/option segmentation, structured generation, source asset attachment and key matching are absent or manual. No 1405 Draft ZIP was generated. This is an assessment only: no Phase 3B features, model changes, academic transcription, contract changes or 1404 edits.

## Scope and input provenance

- Input: `data/raw/1405/exam.pdf`, 27, 543, 523 bytes, 27 pages, SHA-256 `1c3ef609bcf5c6c7b2a4339f78c6f3af9676ab6c8d01f97b649c8941b8511e6c`.
- `C:/Users/p Lenovo/Downloads/Computer1405.pdf` has the identical checksum. Existing repository input was used directly and preserved.
- Cover observation: year 1405, Computer Engineering 1277, control 135 A, **115 expected questions**. Page 26 visibly ends with Q115. This is assistant-observed inventory metadata, not independently verified text/answer ground truth. The expected ID inventory is separate from extracted records.
- Page 27 contains a distributed answer-key table with watermarks and special cells. A separate authenticated official1405/135A answer-key PDF was **not found in the searched project/Downloads/Desktop/Documents/Codex scopes**. Existing1403/1404 keys were excluded. Official provenance, revision and booklet correspondence remain unverified. No keys were marked official, parsed into answers or approved.
- This is a **fresh rerun**, not a previously unseen PDF: Phase 2A evaluated five pages of this same file. Its fixed profile was reused unchanged. Old OCR JSON and manual question records were not extraction inputs. Previous reports were architecture/configuration evidence only. No accuracy-based model selection or novel-exam generalization is claimed.
- Metadata JSON reuses the prior source-registration description only; it contains no question text, options or answer values.
- Isolated workspace: `data/benchmarks/1405-phase3a-20261110/attempt-02`. New migrated SQLite database, separate ingestion evidence and OCR files. No PostgreSQL/Compose connection or unrelated service modification. PostgreSQL acceptance is not reasserted here.

## Executed baseline and stage results

The existing `konkur ingest` CLI inspected every page. Duplicate ingestion was also executed. The existing isolated OCR `prepare` CLI rendered all 27 pages at 300 DPI; its existing Paddle runner processed every sample on CPU with one thread. No question-detection regex, hand-selected question crops, manual reconstruction, OCR model change or answer interpretation was added.

| Stage | Exit | Wall seconds |
|---|---:|---:|
| 01-migrate | 0 | 1.97 |
| 02-ingest | 0 | 8.91 |
| 03-duplicate-ingest | 0 | 1.08 |
| 04-render-300 | 0 | 15.06 |
| 05-paddle-300 | 0 | 541.33 |
| 06-ocr-report | 0 | 0.35 |
| 07-review-export-gate | 1 | 1.32 |
| 08-page-contract-gate | 1 | 1.24 |

Stages07/08 are **intentional compatibility probes**, not normal extraction commands: the exporter received the actual ingestion folder and failed because it is not a historical handoff (`SHA256SUMS.json` missing). Passing an actual page artifact to the contract validator returned `valid:false`, `Expected JSON array`. These observed rejections demonstrate the absent adapter; the validator is not expected to turn page evidence into questions. No synthetic question array or empty-success package was manufactured.

[Exact argv/environment/times and runnable PowerShell reference](../data/benchmarks/1405-phase3a-20261110/attempt-02/commands.ps1.txt); per-stage `*-execution.json`, stdout/stderr; [database evidence](../data/benchmarks/1405-phase3a-20261110/attempt-02/database-evidence.json). Alembic head `0001` applied only to the new database; foreign-key check found 0 violations. Source rows: 1; page rows: 27; extraction runs: 2; canonical questions/options/assets/answers/reviews: 0/0/0/0/0.

One evidence-preparation attempt failed before the pipeline because a PyMuPDF image digest was bytes. The evidence writer was corrected to serialize it as hex, and a fresh `attempt-02` retained the failed artifacts. Production extraction code was unchanged. The initial sandboxed pytest attempt stalled at the local socket-dependent FastAPI test; only its verified processes were stopped and the suite was rerun with local socket access.

## Configuration and reproducibility

Production Python `3.12.12`, PyMuPDF 1.26.6, SQLAlchemy 2.0.44, Alembic 1.17.1. Full versions: [environment](../data/benchmarks/1405-phase3a-20261110/attempt-02/environment.json) and every OCR `startup.json` / `result.json`.

Unchanged isolated PaddleOCR 3.7.0 / PaddlePaddle 3.3.1; `PP-OCRv5_mobile_det` + `arabic_PP-OCRv5_mobile_rec`; CPU, one thread, MKL-DNN off, detector maximum side 1536, recognition batch 1, confidence threshold 0, no orientation classification/unwarping/line rotation. The 27 input samples at 300 DPI have these actual sizes: 25 at 2481 x 3544 px, 1 at 2480 x 3542 px, 1 at 2408 x 2471 px. Internal resizing reduces the detector's effective working resolution. Paddle warns that `lang=fa` is ignored when explicit model names are supplied; the explicit Arabic-script recognizer is the actual selected model. **8 existing model/config files match Phase 2A hashes**; extra cache metadata/README files are separately recorded, not claimed to be changed weights.

Body page images have approximately 600 x 594 effective source DPI; the appended key has 300 x 300. Full per-page geometry/transforms/checksums are in [render manifest](../data/benchmarks/1405-phase3a-20261110/attempt-02/rendered/manifest.json). Timings include subprocess/model initialization and overlays. Other host activity and regression tests overlapped some OCR jobs; these are diagnostic elapsed times, not controlled throughput or model rankings. Sampled CPU/RSS can miss peaks; GPU samples are shared device observations. Actual execution device is CPU.

MinerU Basic remains an implemented isolated diagnostic API, inspected but **NOT RERUN** in this baseline. Phase 2A reported no explicit Persian selector and no Arabic-script dictionary entries for that installed profile. No MinerU accuracy, throughput or fresh execution success is claimed. No engine/model was changed to improve baseline results.

## Extraction coverage: execution is not accuracy

| Gate | Actual result | Interpretation |
|---|---|---|
| Page registration / previews | 27/27 | PASS for evidence capture only |
| Fresh 300-DPI samples | 27/27 | PASS; original bytes/mtime preserved |
| Page OCR jobs | 27/27 | 1745 raw regions; 36265 text characters, not content-completeness scores |
| Native PDF question text |14 empty, 13 footer-only pages | FAIL for academic extraction |
| Structured question detection |0/115 | Missing segmentation/generation stage; all 1..115 absent as records |
| Four-option records / shared passage groups |0 /0 | BLOCKED; no statement/option/group associations |
| Math expressions / HTML tables / content figures |0 /0 /0 | BLOCKED; page rasters are not dedicated figures |
| Parsed key cells / matched answers |0 /0 | BLOCKED; page 27 raw text is not verified answers |
| Boundaries / RTL order / formulas / crop accuracy |Not scored | No independently verified boundaries/transcriptions; no content crops |
| Contract-compliant question array |Not generated | BLOCKED; page evidence rejected, not silently converted |
| Draft ZIP / package image integrity |Not generated / NOT TESTED | No manual reconstruction allowed |

Detected duplicate structured numbers: none **because zero records exist**; this does not validate duplicate detection. Missing structured numbers:1-115. Raw OCR may contain recognizable question numbers; no implemented stage associates them with questions. Image count zero means no structured content assets were emitted, not that the examination has no figures. Official answer preservation cannot be tested on absent extracted answers. No answer values were invented.

CER, WER, mathematical fidelity, answer-cell accuracy and boundary accuracy remain **null**. No independently verified references were supplied (the user previously confirmed this). Confidence and raw text length never substitute for correctness. The existing scorer correctly reports `not_scored`, zero scored regions.

## Pipeline capability matrix

| Stage | Automation | Source entry point | Actual evidence | Limitation |
|---|---|---|---|---|
| PDF registration/ingestion | Fully automated | src/konkur/cli.py:16; registry.py:16; ingestion/service.py:56 | 27 page rows; 1 source; duplicate skipped | Caller supplies trustworthy metadata; no downstream OCR orchestration |
| Page rendering | Fully automated | src/konkur/ingestion/pdf.py:76; benchmarks/ocr_eval/src/ocr_eval/prepare.py:18 | 27 fresh 100-DPI previews and 27 fresh 300-DPI samples | Whole-page rasters do not identify educational figures |
| Native PDF text | Fully automated | src/konkur/ingestion/pdf.py:29 | 14 empty pages; 13 footer-only pages | Image-only question content is not recovered by get_text |
| Question segmentation | Missing | src/konkur/ingestion/service.py:56-322; db/models.py:Question docstring | 0 canonical questions; no boundary/number parser entry point | No numbered/multipage question boundaries |
| Persian/English OCR | Partially automated | benchmarks/ocr_eval/src/ocr_eval/cli.py:11; worker.py:16; runner.py:80 | 27/27 page jobs; raw regions/boxes/confidence preserved | Native order and recognition unverified; no adapter to questions |
| Mathematical expression extraction | Partially automated | benchmarks/ocr_eval/src/ocr_eval/worker.py:76-153 (MinerU Basic) | Existing isolated API inspected; NOT rerun in Phase 3A. Current Paddle emits text, no typed equations | No validated Persian-aware math-to-contract stage; prior Basic language limitations remain |
| Four-option extraction | Missing | src/konkur/review/contract.py:109-151 validates supplied options only | 0 complete four-option records | Validator cannot discover labels/boundaries or associate options |
| Visual asset detection/cropping | Manual | src/konkur/review/content.py:207,267; visual_completion.py:23 | No 1405 content crops; Phase 2D manifest supplies hand-selected 1404 rectangles | Embedded page image inventory is not figure detection; crop path hardcodes 1404 |
| HTML table extraction | Manual | src/konkur/review/quality.py:23; data/1404-visual-audit.json | No 1405 HTML tables; safe cell structure validator exists | 1404 table values are supplied in source-audit manifest, not automatically parsed |
| Official answer-key extraction/alignment | Missing | worker.py:16 provides raw text; db/models.py:AnswerKey stores supplied verified data | Page 27 OCR only; 0 parsed/matched keys; official provenance absent | No grid/cell parser, special-answer interpretation or booklet matching |
| Structured question generation | Manual | src/konkur/review/source.py:52-93; content.py:364 | Handoff expects exchange.all.json, 115 records and supplied provenance | No conversion from new PDF/OCR to this record set |
| Shared Reading passages | Manual | src/konkur/review/content.py:48-64,150,252 | Groups/text loaded from originals/konkur1404_COMPLETE.zip | No new-exam passage boundary/group detector |
| Review Studio ingestion | Manual | src/konkur/review/source.py:53-93; content.py:48-64, 255, 305 | Fresh ingestion -> export probe rejected missing SHA 256 SUMS.json | Requires prepared handoff; hardcoded115/1404/original filenames |
| Contract validation | Fully automated | src/konkur/review/content_cli.py:19-35; contract.py:170; quality.py:12, 79 | Pageartifact rejected Expected JSON array; schema code unchanged | Cannot score truth; unknown 1405 IDs have no source completeness manifest |
| Draft ZIP export | Partially automated | src/konkur/review/content.py:417-530; content_cli.py:37 | No 1405 ZIP; export blocked before workspace creation | Requires existing question rows, canonical groups, official mapping, source audit |
| Accuracy scoring | Fully automated | benchmarks/ocr_eval/src/ocr_eval/metrics.py:score | CER/WER/math/key scores null; scored_regions 0 | No independently verified references |

The reusable primitives are registration, immutable evidence capture, rendering, OCR jobs, structural validation, and draft packaging for supplied historical records. The 1404 texts, passage boundaries, crop rectangles, table cells and source-specific audit requirements were supplied through human/assistant processing and manifests. `visual_completion.py` applies that fixed manifest; it is not a new-document visual detector. `ContentWorkspace` opens `originals/konkur1404_COMPLETE.zip`, assumes 115 records, creates 1404 group/crop paths, and consults a 1404-only audit. Those dependencies block generic new-exam import/export. A valid 1404 export never established a reusable extraction pipeline.

## Page-by-page diagnostic coverage

All pages remain unreviewed. Text counts include headers, labels, footer/watermark and errors. Native text is empty or distributor-only. Full raw text, boxes, confidence and original engine order are preserved without correction.

| PDF page | Native chars | OCR status | Regions | OCR chars | OCR process seconds |
|---|---:|---|---:|---:|---:|
| 1 | 0 | completed | 59 | 838 | 21.64 |
| 2 | 75 | completed | 96 | 2559 | 25.51 |
| 3 | 0 | completed | 60 | 2833 | 26.08 |
| 4 | 75 | completed | 65 | 2987 | 27.99 |
| 5 | 0 | completed | 56 | 2838 | 26.21 |
| 6 | 75 | completed | 62 | 470 | 14.94 |
| 7 | 0 | completed | 44 | 491 | 13.61 |
| 8 | 75 | completed | 49 | 797 | 14.20 |
| 9 | 0 | completed | 64 | 786 | 16.34 |
| 10 | 75 | completed | 43 | 1221 | 16.30 |
| 11 | 0 | completed | 46 | 1201 | 18.28 |
| 12 | 75 | completed | 57 | 993 | 17.06 |
| 13 | 0 | completed | 46 | 1851 | 20.15 |
| 14 | 75 | completed | 47 | 1407 | 19.61 |
| 15 | 0 | completed | 45 | 1455 | 16.69 |
| 16 | 75 | completed | 113 | 1025 | 20.67 |
| 17 | 0 | completed | 68 | 718 | 14.81 |
| 18 | 75 | completed | 81 | 1381 | 19.41 |
| 19 | 0 | completed | 40 | 1399 | 17.50 |
| 20 | 75 | completed | 67 | 1159 | 17.12 |
| 21 | 0 | completed | 52 | 991 | 15.30 |
| 22 | 75 | completed | 61 | 1403 | 17.49 |
| 23 | 0 | completed | 45 | 1087 | 16.27 |
| 24 | 75 | completed | 51 | 1688 | 20.00 |
| 25 | 0 | completed | 43 | 1130 | 17.03 |
| 26 | 75 | completed | 50 | 895 | 15.46 |
| 27 | 0 | completed | 235 | 662 | 31.45 |

[27-row diagnostics](../data/benchmarks/1405-phase3a-20261110/attempt-02/page-diagnostics.json); [115 expected-question diagnostics](../data/benchmarks/1405-phase3a-20261110/attempt-02/per-question-diagnostics.json); [coverage JSON](../data/benchmarks/1405-phase3a-20261110/attempt-02/extraction-coverage.json).

## Representative source/recognition observations

Visual spot review covers original cover, English/text page 3, Persian-math page 6, circuit page 20, final question page 26 and key page 27. It is diagnostic assistant inspection, **not independent reference transcription or a full 115-question accuracy audit**. Persian symbols and spacing, mathematical structure, table relationships and mixed Latin identifiers require review. Recognized text regions do not establish logical reading order, options, diagrams, shared passages or key cells. No mathematical meaning or answer semantics were inferred.

Concrete observations: page 3 preserves much English prose but loses underlining, changes closing quotation marks, and emits Q12's option text in an order that places `way` before `3 introduction`. Page 6 emits fragmented radicals/numerals and loses equation structure, with a damaged question-number prefix (`۶-مقدار...`) rather than a reliable question boundary. Page 20 interleaves circuit labels with the question/options; gates, wires and formula operators do not become a content image or valid mathematical expression. These are localized diagnostic observations only, with no whole-exam accuracy percentage or reference transcription created.

### PDF page 3: uncorrected OCR excerpt

```text
صفحه ٣
135A
مهندسی كامپیوتركد
PART C: Reading Comprehension
Directions: Read the following three passages and answer the questions by choosing
the best choice (1), (2), (3), or (4). Then mark the correct choice on your answer sheet.
PASSAGE 1:
Based on exponentially increasing computing power and big data availability, artificial
intelligence (AI) has gained substantial traction in recent years. In 2016, AlphaGo, a deep
reinforcement learning algorithm developed by Google, was able to beat Lee Sedol,
arguably one of the most renowned players of the board game “Go", which is considered
to be multiple times more complex than chess. With the introduction of ChatGPT, AI has
made its way to a bro
```

[Raw output](../data/benchmarks/1405-phase3a-20261110/attempt-02/paddle-300/p0003_300dpi/result.json), [source/overlay](../data/benchmarks/1405-phase3a-20261110/attempt-02/paddle-300/p0003_300dpi/overlay.png).

### PDF page 6: uncorrected OCR excerpt

```text
صفحه 
135A
مهندسی كامپیوتركد
رياضيات رياضى عمومىو، آمار واحتمال مهندسى، رياضيات گسسته
۶-مقدار{ma{z–==f كدام است؟

٣٢
٣
۴
فرض كنيدمجموعه نقاط ناپيوستگى تابع كدام است؟
D (
Z(
R -Q (۳
R-Z (۴
 در باه كام اس؟
٨
ساحت ناحيه محصور به منحنى های 
x +۴
۴π
+ ۴(√۳ +¯) (1
٣
٣
۴π
+۴(−) (
٣
π
٣
ع
٣
π
(۴
ع
٣
قادام ؟
١− e (
١−e
(
٣
e−١
(٣
٢
 -١۴
نار ع  ا،
كدام است؟
صفر

١
٣
(
٢
٢-
(٣
√٣
٣
٣
(۴
٣
Telegram Channel: @konkurcomputer
كنكو كاويوت
(
[www.konkurcomputer.ir]
konkurcomputer.ir
```

[Raw output](../data/benchmarks/1405-phase3a-20261110/attempt-02/paddle-300/p0006_300dpi/result.json), [source/overlay](../data/benchmarks/1405-phase3a-20261110/attempt-02/paddle-300/p0006_300dpi/overlay.png).

### PDF page 20: uncorrected OCR excerpt

```text
صفحه ٢
135A
مهندسی كامپیوتركد
٨٩مدار روبهرو چه عملي را انجام مى دهد؟
B
B,
A
تفريق دو عدد به روش پيش بينى رقم قرض
...
••
-
جمع دو عدد به روش پيش بينى رقم قرضي
Pi, G; Generator
 تفريق دو عدد به روش پيشبينى رقم نقلى
Gn Pn
..  G  P
جمع دو عدد به روش پيش بينى رقم نقلى
C – Generator
Cin
Cn-1

Ic
A
XOR Generator
I
Sn-1
n B
s,
[S.
••
Pi, G; Generator
C - Generator
Pi = Ai + Bj.Ai
C = Go +PCin
Gi = Ai Bi
C = G, + P,G + P,Pγ Cin
:
XOR Generator
n
Ci = Gj + PiGi−, + PpPi−,Gi−r +  + π PCin
i=١
S = A; Bj Ci−ۙ
٩٠كدامیك از موارد زیر برای دروازههای منطقی در فناوری  ایستا درست است؟
فزايش ولتاز تغذيه باعث افزايش تأخير دروازه مي شود
يكی از عوامل اصلى محدود كننده بار خروجی تأخير مطلوب طراح است
٣ توان مصرفي پويا
```

[Raw output](../data/benchmarks/1405-phase3a-20261110/attempt-02/paddle-300/p0020_300dpi/result.json), [source/overlay](../data/benchmarks/1405-phase3a-20261110/attempt-02/paddle-300/p0020_300dpi/overlay.png).

### PDF page 26: uncorrected OCR excerpt

```text
صفحه 
135A
مهندسی كامپیوتركد
١با توجه به مجموعه وابستگی هایتابعی دادهشده برای جدول،،، كدام مورد درست است؟
A  BCD
BC  DE
B D
D A
نيست ولىاست
اتولىنيت
BCNF(۴است
F٣نيت
٣ با توجه به وابستگی های تابعی دادهشده، كدام مورد درست است؟
شمایرابطه مفروضاست،ابركليد،كليد نامزد 
ومجموعه واتگيها  →
فقطابركليد است
ابركليد وكليد نامزد ات
٣ ابركليد وكلید نامزد ات
 و هر دو ابركليد و هر دو كليد نامزد هستند
كدامیك در مورد شاخص ) در پایگاه داده رابطهای درست است؟
در سطح پیادهسازى تعريف مى شود وبخشى از مدل رابطهاى نیست
در سطح مفهومی تعریف می شود وجزئی از مدل رابطهای است
٣ به روزرسانی دادهها در پایگاه داده، تأثیری در كارایی آن ندارد
۴ حاوی دادههای اصلی پایگاه داده بهصورت كدشده است
باقی مانده تقسیم جدول  بر جدول با داد
```

[Raw output](../data/benchmarks/1405-phase3a-20261110/attempt-02/paddle-300/p0026_300dpi/result.json), [source/overlay](../data/benchmarks/1405-phase3a-20261110/attempt-02/paddle-300/p0026_300dpi/overlay.png).

### PDF page 27: uncorrected OCR excerpt

```text
كليد
شماره سوال
كليد
شماره سوال
كليد
شماره سوال
كليد
شماره سوال
۴
٩١
٣
۶١
1
٣١
۲
1
–
٩٢
1
۶٢
۴
٣٢
–
۲
۴
٩٣
٣
۶٣
گزینه۱ با تاثير مثبت
٣٣
٣
٣
٣
٩۴
۴
۶۴
۲
۳۴
1
۴
٣
٩٥
حذف
۶٥
۴
٣٥
۴
ه
۲
٩۶
۲
۶۶
١
٣۶
۴
۶
٣٧
۴
٩٧
٣
۶٧
۴
٢
۷
۲
٩٨
۲
۶٨
٣
٣٨
٣
٨
–
٩٩
–
۶٩
۴
٣٩
–
۹
–
١٠٠
۴
٧
–
٤
٣
١٥
۴
١٥١
٣
۷١
۴
۴١
۴
١١
حذف
١٥٢
٣
٧٢
۲
۴٢
١۲
٣
١٥٣
۲
٧٣
٣
٣٣
٣
١۳

–
١٥۴
۴
۷۴
1
۴۴
–
۱۴
حذف
١٥٥
۲
٧٥
٤٥
–
١٥
C
۴
١٥۶
–
٧۶
۴
۱۶
C
–
١٥٧
٣
۷٧
٣

۴٧
٣
١٧
۲
١٥٨
٣
٧٨
۴٨
–
١۸
۴
١٠٩
۲
۴٩
٣
۱۹
۲
١١
۴
٥
۲
٢٠
o
١
۱١۱
٨١
٣
٥١
۴
٢١
٣
۱١۲
حذف
٨٢
۴
٥٢
۲
٢٢
Smpate
۴
۱١۳
C
٨٣
۲
٣٣
–
٢٣
١١F
w
1
٥۴
۴
۲۴


1p
&
١١٥
2
٨٥
۲
٥٥
٣
٢٥
٨۶
۴
٥۶
٣
٢۶
۴
٨٧
٣
٥٧
–
٢٧
٣
٨٨
1
٥٨
۲
٢٨
kon
١
٨٩
۴
٥٩
۲
٢٩
۲
٩٠
٢
٥ع
٣
٣٠
```

[Raw output](../data/benchmarks/1405-phase3a-20261110/attempt-02/paddle-300/p0027_300dpi/result.json), [source/overlay](../data/benchmarks/1405-phase3a-20261110/attempt-02/paddle-300/p0027_300dpi/overlay.png).

The existing OCR report generator was also executed unchanged and produced [local HTML with all27 overlays](../data/benchmarks/1405-phase3a-20261110/attempt-02/ocr-report/comparison.html). Its static headings/Markdown narrative still says Phase2A/five selected pages and discusses overlapping engine runs; these captions are inherited **report-template limitations**, not facts about this campaign. The dynamic 27 rows, raw JSON and this report are authoritative. Only Paddle was run here, sequentially page-by-page; no inter-engine comparison was performed.

## Human-review workload

Ready extracted-question verification queue: **0**. Blocked expected-question inventory: **115**. Each lacks a generated statement/options record and matched answer; the 115 structural-parsing, 115 missing-content and 115 answer-uncertainty tags overlap. They are not 345 separate questions. Per-question suspected OCR errors and required visual counts are **unknown**, because page regions have no question association. No synthetic per-question confidence/accuracy was assigned.

There are 27 page-level OCR triage items and one key-provenance/cell-review task, separate from the 115 expected inventory. These counts establish that the current workflow requires initial reconstruction of the whole exam rather than a small verification pass. Person-hours are **not estimated**: no timed human review study was conducted. See [review queue/workload](../data/benchmarks/1405-phase3a-20261110/attempt-02/review-workload.json). No record or answer key was auto-approved.

## Preservation and verification

- 373 protected files compared by SHA/size/mtime: 0 changed; added protected files: 0. This includes 1404 handoff, content assets/packages, production source, model environment definitions, contract and input PDFs.
- 1404 review database logical rows/history unchanged: **True**. A read-only SQLite backup was taken before the run. No rollback/restore/reset or volume deletion.
- Artifact validation: 0 sample/hash/geometry/output-presence errors. All OCR outputs retain original source/sample paths and checksums.
- Production regression: **105 passed, 3 skipped, 0 failed, 0 errors**. Skips are PostgreSQL-only. No new PostgreSQL pass claimed.
- Isolated OCR synthetic tests: **15 passed**. These verify tools, not real-document OCR accuracy. Ruff check and format passed (65 files).
- No production source, API/schema, established external contract, receiving platform or 1404 academic content was changed. Only benchmark evidence/orchestration scripts and this report were added.

[Preservation evidence](../data/benchmarks/1405-phase3a-20261110/attempt-02/preservation.json), [verification](../data/benchmarks/1405-phase3a-20261110/attempt-02/verification.json), [source/config/model inventory](../data/benchmarks/1405-phase3a-20261110/attempt-02/model-comparison.json). No package-integrity or browser-question-preview success is claimed: there is no generated 1405 package or Review Studio question to preview.

## Focused Phase 3B recommendation (not implemented)

1. **P 0: source-traced segmentation/options** for numbered/multipage questions and shared Reading groups, with abstention, missing/duplicate diagnostics and independent boundary fixtures.
2. **P 0: generic new-exam handoff/import/export adapter** removing 1404 package/path/audit coupling, preserving the existing approved workspace and unchanged external contract.
3. **P 0: authenticate and quarantine key cells** with booklet alignment, exact special/deleted/multiple entries and explicit human verification.
4. **P 1: visual/table/math and reading-order handling** with source-region references and independent checks; measure existing models before changing them.
5. **P 1: independently annotated references and timed review sample** before reporting accuracy or person-hour estimates.
6. **P 2: stage orchestration/checkpointing and manifest-derived report captions** so fresh campaigns report their own actual scope.

[Prioritized backlog with observed evidence and acceptance criteria](../data/benchmarks/1405-phase3a-20261110/attempt-02/automation-gap-backlog.json).

**Final decision: NOT READY.** Some foundational stages execute successfully, but the mission PDF-to-structured-validated-Draft flow depends substantially on missing stages and prior manual/one-off assembly. Work stops at this assessment; Phase 3B was not implemented.
