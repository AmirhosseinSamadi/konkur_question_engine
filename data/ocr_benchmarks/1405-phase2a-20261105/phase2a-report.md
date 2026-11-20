# Phase 2A: first Persian OCR benchmark

Date: 2026-11-05 (Asia/Tehran). Source: `data/raw/1405/exam.pdf`, 27 pages, SHA-256 `1c3ef609bcf5c6c7b2a4339f78c6f3af9676ab6c8d01f97b649c8941b8511e6c`.

## Result and limits

**The benchmark ran successfully, but no accuracy ranking is supported.** Five pages were processed with Persian-configured PP-OCRv5 at two resolutions and MinerU Basic at 300 DPI: **15 successful comparison jobs**. The user explicitly confirmed that independently verified reference transcriptions do not exist. Therefore **CER, WER, mathematical-expression fidelity and answer-cell accuracy are all NOT SCORED / null**, not zero and not perfect scores. No reference was fabricated or copied from an OCR engine.

PP-OCRv5 recovered Persian prose and English passages absent from native PDF extraction. Its mathematics and diagram labels are fragmented, RTL/option order needs review, and the key page has mixed numeral forms and watermark detections. MinerU Basic recovered the English page but failed to recover Persian prose meaningfully in the evaluated default configuration; it also emitted long repetitive LaTeX from Persian text. Its structured table output is not a trustworthy answer mapping. These are assistant visual/diagnostic findings, not human-verified transcriptions or numerical fidelity scores.

**Phase 2B recommendation:** keep the successful PP-OCRv5 mobile profile as a candidate for review-only Persian/English text drafts. First obtain independently reviewed reference regions and score them. Keep formulas/diagrams as image-backed evidence pending a separate fidelity evaluation. Do not adopt the evaluated MinerU Basic profile as the Persian text or answer-key authority. Standard/Advanced MinerU VLM tiers and GPU inference were not evaluated and are not ruled out by this result.

## Samples and optical resolution

| PDF page | Selected before OCR to cover | 150-DPI image | 300-DPI image |
| --- | --- | --- | --- |
| 3 | English prose, Persian header, reading-comprehension options | 1241 x 1772 | 2481 x 3544 |
| 6 | Persian mathematics: integrals, radicals, exponents, inline Latin | 1241 x 1772 | 2481 x 3544 |
| 15 | Dense Persian technical prose, embedded English terms and options | 1241 x 1772 | 2481 x 3544 |
| 20 | Circuit/block diagrams, formula labels, Persian question/options | 1241 x 1772 | 2481 x 3544 |
| 27 | Unverified answer-key table, Persian digits, ambiguous/deleted cells and watermark | 1204 x 1236 | 2408 x 2471 |

The main embedded scans on pages 3/6/15/20 are approximately **600 x 594 effective DPI**, computed from pixel dimensions and their PDF transforms, not their misleading declared 96-DPI tags. The final key image is effectively **300 x 300 DPI**. The 300-DPI key rendering is 2408 x 2471 pixels, approximately its native resolution. The body-page renders are 2481 x 3544 pixels at 300 DPI. Source pixels and PDF references remain preserved in the original PDF; no source image or PDF was edited. Rendering downsampled review PNGs does not replace the source evidence.

## Engines and environment

- Windows 11 x64; Intel Core i7-11370H, 4 physical / 8 logical CPUs; 16 GB installed RAM. NVIDIA RTX 3050 Laptop GPU, 4096 MiB VRAM, driver 566.26 is present. **All evaluated inference used CPU**, not CUDA.
- Separate locked projects under `benchmarks/ocr_eval`, `environments/paddle`, and `environments/mineru`. No OCR dependencies were added to the production `.venv` or root lockfile.
- PaddleOCR **3.7.0**, PaddlePaddle **3.3.1**, explicit `PP-OCRv5_mobile_det` + `arabic_PP-OCRv5_mobile_rec`; CPU one thread, MKL-DNN off, detector maximum edge 1536 pixels, recognition batch one, recognition threshold zero. Zero-confidence/empty detections remain uncorrected. The detector internally resizes; a 300-DPI sample does not imply full 300-DPI detector inference.
- The official [PP-OCRv5 multilingual model table](https://www.paddleocr.ai/main/en/version3.x/algorithm/PP-OCRv5/PP-OCRv5_multi_languages.html) lists Persian and English for the Arabic recognizer. Explicit model names take precedence over the language shorthand; the resulting warning is retained in stderr.
- MinerU **4.1.7**, local stateless Basic tier, ONNX CPU, four CPU threads requested. The installed public parse API has no `lang`/`language` parameter; its Basic PP-OCRv6 dictionary contains **zero Arabic-script characters**. It is labeled `engine_default`, not falsely labeled Persian-configured. Its public MiddleJson block results expose no per-block confidence here, so confidence is null. See official [tier/runtime documentation](https://opendatalab.github.io/MinerU/usage/tiers/) and [stateless SDK](https://opendatalab.github.io/MinerU/usage/sdk_api/), plus each run's compatibility JSON.
- Basic runs include layout, formula and table models when requested by detected content. No remote inference or document upload was used. The first model downloads were from the official Hugging Face repositories; the later MinerU retry used its official ModelScope mirror. Model files and hashes are in `model-inventory.json`; the formula model's SHA-256 matches the official repository LFS digest.

## Execution results and resource measurements

Each row below is one completed subprocess. Wall time and RSS include imports/model setup and any first-use downloads. CPU is worker-process CPU seconds (all its threads); GPU utilization is **device-wide shared**, not process-attributable. The engines explicitly used CPU; desktop/background GPU samples do not demonstrate OCR GPU use. Pages were sequential within each run, but separate engine runs overlapped on the host. These are diagnostic one-shot resource records, not fair controlled throughput or efficiency rankings. Sampling can miss short peaks.

| Engine / input DPI | Page | Regions | Text chars | Wall s | CPU s | Peak tree RSS MiB | Shared GPU peak % |
| --- | --- | --- | --- | --- | --- | --- | --- |
| paddle / 300 | 3 | 60 | 2833 | 37.56 | 30.16 | 811.9 | 0.0 |
| paddle / 300 | 6 | 62 | 470 | 15.01 | 13.75 | 485.7 | 0.0 |
| paddle / 300 | 15 | 45 | 1455 | 18.02 | 16.78 | 496.9 | 0.0 |
| paddle / 300 | 20 | 67 | 1159 | 19.30 | 17.94 | 484.9 | 0.0 |
| paddle / 300 | 27 | 235 | 662 | 32.93 | 31.84 | 976.0 | 0.0 |
| paddle / 150 | 3 | 60 | 2833 | 29.65 | 29.03 | 784.2 | 0.0 |
| paddle / 150 | 6 | 61 | 473 | 16.61 | 14.72 | 723.5 | 0.0 |
| paddle / 150 | 15 | 45 | 1439 | 18.90 | 17.67 | 781.1 | 0.0 |
| paddle / 150 | 20 | 63 | 1144 | 16.54 | 15.84 | 776.6 | 0.0 |
| paddle / 150 | 27 | 228 | 640 | 33.84 | 32.58 | 451.4 | 0.0 |
| mineru / 300 | 3 | 17 | 2828 | 11.39 | 20.53 | 1075.4 | 0.0 |
| mineru / 300 | 6 | 18 | 12980 | 67.51 | 226.42 | 2978.9 | 0.0 |
| mineru / 300 | 15 | 7 | 16579 | 42.62 | 128.34 | 2072.8 | 0.0 |
| mineru / 300 | 20 | 19 | 5430 | 79.00 | 267.80 | 2509.3 | 0.0 |
| mineru / 300 | 27 | 1 | 3733 | 42.44 | 37.02 | 1024.3 | 0.0 |

Region counts are not directly comparable: Paddle emits lines/fragments, while MinerU emits larger layout blocks and one parent HTML-table block for page 27. Longer generated text is not necessarily more complete or more correct; the repetitive MinerU formulas demonstrate the opposite. Confidence values are preserved but never used as proof of correctness. Full sampled GPU memory/utilization and process-tree CPU/RSS are in each sample's `resources.json`; worker JSON separates initialization and inference where available.

### Failed / partial attempts retained

1. `paddle-300-attempt-01`: server detector at its initial default detector-size policy and four CPU threads exited natively with **3221225477** on page 3, without a Python exception/usable regions. Peak sampled tree RSS was **5611.9 MiB**, process wall **292.12 s**. Exact native cause is undetermined. The successful retry changed several factors together (mobile detector, maximum detector edge, batch size, thread count), so this is not a controlled single-factor crash diagnosis.
2. `mineru-basic-300-attempt-01`: page 3 completed (273.51 s including first-use setup). The page-6 formula-weight fetch did not progress through the initial downloader; the identified benchmark worker alone was stopped after **604.53 s**. The parent recorded failure. No unrelated process was stopped. A new run using the official ModelScope mirror completed all five pages. Logs/results from both attempts remain intact.
3. Initial MinerU dependency resolution rejected Pillow 13 due to Gradio's `<13` bound. The isolated project was pinned to Pillow **12.0.0**, then installed successfully. Production dependencies were not involved.

These failures are execution/setup diagnostics. They were not hidden as empty successful OCR or included as accuracy scores. Initial successful MinerU page 3 is retained but is not counted twice in the 15-job comparison.

## Actual output examples (uncorrected prefixes)

The following are raw prefixes, not complete reference transcriptions. They are included to expose engine behavior. No model output was promoted to ground truth.

### PP-OCRv5: page 15, 300 DPI

```text
فحه 
135A
مهندسیكامپیوترك
٩كداميك از الگوريتمهای زير زمانی مناسب است كه تعداد زيادی ويزگی دستهایوجود داشته
باشد وفكر مى كنيد بسیارى از آنها ممكن است بى اهمیت باشند؟
رگرسيون لجستيك
جنگل تصادفي
۴نزديكترین همسايه
٣ ماشين بردار پشتیبان
كدام مورد جزو كاستی های مدلهای زبانی توالی به توالی نیست؟
پردازشترتیبیكندتر
محدوديتاندازه متنثابت
٣سوگيرىزمينه نزديك
 بيش برازشسريع
این كه كارگزار چه اندازه بتواند خوب رفتار كند، به چه عام
```

### PP-OCRv5: page 6, 300 DPI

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
```

### MinerU Basic: page 6, 300 DPI

```text
135A
\because ( \sin \omega t \cos ^ { \alpha } \omega t \cos \omega t ) \rightarrow \cos \omega t \sin ^ { \alpha } \omega \cos \omega t \cos \omega t \cos \omega t \cos \omega t \cos \omega t \cos \omega t \cos \omega t \cos \omega t \cos \omega t \cos \omega t \cos \omega t \cos \omega t \cos \omega t \cos \omega t \cos \omega t \cos \omega t \cos \omega t \cos \omega t \cos \omega t \cos \omega t \cos \omega t \c
```

The long repetition of `\cos \omega t` in MinerU's actual output is a degenerate generation example. Its boxes include Persian prose regions classified as formulas. The page image is preserved for inspection; this is not evidence that the printed exam contains the generated expression. Page 15 likewise produced thousands of characters of repetitive math-like output instead of its Persian prose.

### Page 27: special cells and ambiguous choices

Paddle's raw regions include `حذف` and `گزینه۱ با تاثير مثبت`; the native output also mixes numeral systems, splits/misses some cells, and detects the diagonal watermark. The printed multi-choice/ambiguous row remains image-backed and unverified; no code collapsed it to a single option. MinerU returned one parent table with HTML and malformed digit/text content, not a reliable sequence of answers or cell-level geometry. Exact print-faithful transcription is **not established** for either engine.

Scoring the full answer-key grid is blocked by missing independently verified cells. The template preserves whole-cell text, deletion labels, ambiguity notes and explicitly reviewed alternatives. It does not assume a single 1-4 answer. No question-to-answer matching or official verification occurs. For MinerU's parent-table output, per-cell geometric text accuracy is also not applicable until native cells can be aligned to reviewed reference cells; no such alignment was implemented here.

## Ground truth and metric policy

- User response: **No verified references available.** Both annotation templates have null reference text/boxes and `verified=false`.
- `ground-truth.regions.template.json` supplies separate prose, formula and answer-cell placeholders. Fill a copy independently from the source imagery, with reviewer identity, timezone-aware verification time, PDF-point bboxes, and exact printed text. OCR-derived drafts are not verified truth.
- CER uses NFC and CRLF-to-LF normalization only; WER uses whitespace tokenization. Arabic/Persian letter variants, digits, punctuation and ZWNJ are not silently folded. Whitespace/layout differences can contribute to strict CER and must be considered when defining reference regions/joiners.
- Formula and answer-cell metrics are separate exact-transcription matches, not symbolic-equivalence tests or proof that an official answer is correct. Only explicitly reviewed alternatives are accepted. Reference scope is selected regions, not the whole paper.
- The CLI refused to score the unverified template in an executed check: `unverified-reference-score.json` has `not_scored` and null accuracy metrics. Synthetic unit tests exercise the metric arithmetic; their numbers are not real-exam scores.

## Isolation, preservation and quality checks

- Original PDF SHA-256 and modification time match preparation; all **10 rendered sample hashes** remain unchanged after overlays and OCR.
- All **23 protected production source/configuration files**, including root `pyproject.toml`, `uv.lock`, application modules and migrations, have unchanged hashes.
- A read-only PostgreSQL comparison matches the last real-ingestion snapshot exactly. No canonical question, option, asset, answer-key, review or taxonomy data changed. The benchmark CLI itself has no database connection or production imports.
- Production metadata confirms `paddleocr`, `paddlepaddle` and `mineru` are absent from the production environment. The API and schema contracts were not changed.
- **15 benchmark tests passed**. **37 production regression tests passed, 3 PostgreSQL-only checks skipped** in this default SQLite regression run. PostgreSQL acceptance remains the previously executed Phase 1 result; no new PostgreSQL integration pass is claimed here. Ruff lint and benchmark formatting pass. Separate lock consistency checks pass for the base, Paddle and MinerU environments.
- No full question segmentation, answer matching, automatic verification or ingestion-policy change was implemented. Engine-native layout blocks are diagnostic output, not canonical questions.

## Phase 2B recommendation

1. Obtain independent reference regions for all five pages, including exact Persian digits/ZWNJ, mixed Latin text, representative formulas, and deleted/multiple-choice key cells. Complete a fixed scoring protocol before choosing a winner.
2. Retain PP-OCRv5 mobile as a **provisional text draft** candidate. Keep raw text, confidence, coordinates and native order. Add review/layout experiments for RTL option order and exclude branding from body-quality assessment; do not silently repair printed text.
3. Quarantine formulas and diagrams as source crops/regions until a separate formula fidelity evaluation passes. The tested MinerU Basic profile's false formula generation is a reason to withhold automatic LaTeX, not a reason to trust longer output.
4. Evaluate answer-table row/cell structure separately, preserving all printed ambiguity and validating source provenance. No official answer assertion or matching should use the current raw OCR alone.
5. If trying a different MinerU tier/backend or GPU, create a new isolated, versioned run and record its actual hardware/model requirements. These results apply only to the tested CPU Basic profile; they are not a benchmark of all MinerU variants.

## Artifacts and reproduction

- [Interactive local side-by-side comparison](comparison/comparison.html), grouped by PDF page, with labeled region overlays and escaped raw text.
- [Comparison Markdown](comparison/comparison.md) and [structured benchmark results](benchmark-results.json).
- [Sample/source manifest](manifest.json), [reference template](ground-truth.regions.template.json), [model inventory](model-inventory.json), [attempt events](attempt-events.json).
- [Production/database preservation](production-preservation.json), [benchmark tests](benchmark-tests-final.xml), [production regression tests](production-regression-tests.xml).
- [Final artifact validation](artifact-validation.json): 15 overlays, 988 finite region geometries, 48 local report links, source/sample hashes and protected production files checked.
- Per sample: original sample reference/hash, native JSON, normalized region JSON, overlay PNG, command, stdout/stderr, package versions and resource log. Missing confidence is null, never invented.

Use the documented CLI from `benchmarks/ocr_eval/README.md`: `prepare`, `run`, `score`, and `report`. Each output directory is exclusive; use a new path for every attempt. To repeat the successful MinerU mirror run set `MINERU_MODEL_SOURCE=modelscope`; downloads are cached under the isolated benchmark project. Documents are never sent to a remote OCR API.
