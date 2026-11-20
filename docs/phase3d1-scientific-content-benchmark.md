# Phase 3D.1 — Scientific content extraction benchmark

Date: 2026-11-18. **Final decision: INCONCLUSIVE.** The available local methods were actually
executed and an isolated hybrid adapter was compared, but trustworthy content accuracy cannot
be measured without independent references. The user confirmed no verified references exist.
No production extractor, segmentation, Review Studio, exporter, content standard or review
record was changed. Phase3D.2 is not implemented.

## What was actually tested

- **A — Existing pipeline:** exact saved Phase3B.4 candidate payloads derived from the original
  Phase3A Persian PP-OCRv5 outputs. These baseline records were reused, not manually corrected.
- **A crop control:** the same PP-OCRv5 mobile detector / Arabic-script recognizer was rerun on
  nine 300-DPI locator crops. This separates a crop-size/resizing effect from a model replacement.
  It is an additional diagnostic control, not a replacement for the original A results.
- **B — Available specialized scientific OCR:** installed **MinerU 4.1.7 Basic**, using existing
  isolated ONNX weights: PP-DocLayoutV2, PP-FormulaNet_plus-M, default PP-OCRv6 Basic recognizer,
  and table models including SLANet-plus. This is **not** a VLM run.
- **C — Hybrid diagnostic adapter:** unchanged segmentation localization; Persian-capable
  Paddle crop-control prose; MinerU top-level formula/table/image proposals; actual source
  image assets, unverified field placement and preserved raw alternatives. This adapter is
  entirely inside the benchmark directory and does not feed production ingestion/review/export.

Both fresh engines completed **9/9 cases** without a worker failure. That is execution success,
not content accuracy. All 27 A/B/C common-representation records remain unreviewed and explicitly
not export eligible. No official answer, explanation, option text or formula was supplied by hand.

## Dataset and verified source identities

The source is the original 27-page PDF, SHA-256
`1c3ef609bcf5c6c7b2a4339f78c6f3af9676ab6c8d01f97b649c8941b8511e6c`. Printed question identities were visually checked against the
actual PDF, using full-page source images before selecting candidate crops. This identity check
is separate from independently verified content transcription and is not a human approval.

| Printed identity | PDF page | Existing candidate ID (independent of printed number) | B LaTeX candidates | B source figures | B tables |
| --- | ---: | --- | ---: | ---: | ---: |
| Q3 | 2 | candidate-p0002-r0027 | 0 | 0 | 0 |
| Q5 | 2 | candidate-p0002-r0043 | 0 | 0 | 0 |
| Q27 | 6 | candidate-p0006-r0009 | 0 | 0 | 0 |
| Q28 | 6 | candidate-p0006-r0016 | 2 | 0 | 0 |
| Q30 | 6 | candidate-p0006-r0042 | 6 | 0 | 0 |
| Q37 | 8 | candidate-p0008-r0023 | 11 | 0 | 0 |
| Q43 | 9 | candidate-p0009-r0059 | 4 | 0 | 0 |
| Q55 | 12 | candidate-p0012-r0026 | 2 | 1 | 0 |
| Q76 | 16 | candidate-p0016-r0004 | 0 | 4 | 1 |

Nine source windows use the original **source_spans**, not hand-corrected question boundaries.
Rendering retains exact pixel-to-global-PDF transforms (including raster-origin rounding), source
coordinates, PNG hashes and the source PDF hash. Full-resolution source crops remain separate
from OCR text and from proposed content images.

Known localization defects are intentionally visible: Q37 includes printed Q38; its original
options belong to Q38. Q3 includes a preceding choice fragment; Q27 includes part of the next
question; some end-of-question/figure edges may be clipped or over-wide. Thus the experiment
measures the available content stage under its current locator, not an oracle single-question
crop benchmark. These cases form a **diagnostic development set**, not an independent final test.
Q37 overlaps the formerly held-out source region; the frozen first Phase3B.5 results remain
preserved, and no new generalization claim is made using this development sample.

## Common representation and safety

`scientific-content-candidate/1` is a benchmark-side representation, not a modification to
CONTENT_STANDARD.md. Every record contains statement text/elements; actual observed option
records; unverified MathJax-wrapped native LaTeX; native and safely represented HTML table rows;
actual figure asset paths/hashes/dimensions/placement; unreadable or unresolved regions; source
coordinates and uncertainty warnings. Missing options remain absent. Q43 consequently has zero
option records in A/C; no four empty choices were generated to satisfy the import contract.

Native JSON/Markdown and confidence values are retained unchanged. OCR confidence is never
used as proof of correctness. Broad MinerU paragraphs cannot be safely split into question and
option payloads by the current geometry adapter; they remain unassigned rather than fabricated.
Inline formulas lacking individual boxes remain alternative proposals and are not silently
inserted into different Paddle prose. Top-level table/image/formula regions can replace overlapping
Paddle fragments, with suppressed fragments retained for audit. Unvalidated adapter geometry
choices (0.50 containment / 0.10 mixed-field overlap / 0.80 prose suppression) are documented,
not tuned against references and not installed in the production segmenter.

There are **25 native LaTeX candidates**, one native table and **5 unique actual PNG assets**
(Q55 plot; four Q76 state diagrams). These are component counts, not recovery/accuracy rates;
some formulas arise from the merged Q37/Q38 window. Figure placement follows original source
option geometry and stays unverified. All five assets are at most 1200px wide; original source
images/PDF remain unchanged. A figure is retained as pixels rather than replaced by a prose description.

The Q76 native table is kept with its actual eight-row/three-cell output; merged columns,
missing values and malformed headers are not manually repaired. The safe display extracts only
cell text and converts native equation wrappers into MathJax markers; raw native HTML remains
available. The static gallery constructs DOM text/table cells and never injects untrusted model
HTML or executes generated LaTeX. Syntax-compatible delimiters do not establish valid mathematics.

The first adapter assembly is retained in `structured/`; the final separation of prose, formula,
table and image elements is in **`structured-v2/`**. Native model inference was not rerun or altered
during this adapter correction. The gallery uses v2; images are shared immutable assets.

## Quality findings and unavailable scores

CER/WER, Persian/English text accuracy, mathematical-expression fidelity, option text completeness,
figure completeness accuracy, table-structure fidelity, hallucination rate and human correction
minutes are **unavailable/null**. There are zero independently verified statement/option/math/
table/figure references. The CLI's unscored metric records are retained; no accuracy is inferred
from a successful job, a nonempty string, a model's published benchmarks or a count of four slots.

- **Q3:** Existing reconstruction retains English text/options. MinerU returns one paragraph that includes statement and choices; the adapter cannot safely split it into four fields. The locator also includes a preceding option-line fragment. No spelling score is available.

- **Q5:** English prose remains visibly legible in raw outputs, but MinerU combines all choices into one coarse block. Hybrid retains the Persian-capable Paddle option geometry/text rather than inventing a four-choice split.

- **Q27:** Existing OCR omits the floor-function expression. MinerU returns a garbled short string with number-set glyphs and no usable formula candidate. The raw output is preserved; no formula was hand-written to fill the gap.

- **Q28:** Fractions/radicals are fragmented by Paddle. MinerU emits two inline LaTeX candidates, including literal r characters where the source shows numerals. Their parent region spans the question; no precise formula-to-option anchor is supplied.

- **Q30:** MinerU emits six LaTeX candidates, including a corrupted constraint/exponent sequence. Hybrid keeps these as unverified alternatives because inline formula boxes are unavailable. It does not silently replace prose or missing symbols.

- **Q37:** The unchanged locator merges Q37 and Q38. The original four option records refer to the later block. All methods retain this localization defect; eleven formula candidates in the mixed window are not eleven verified Q37 expressions.

- **Q43:** The original segmenter has zero distinct option records although the source has four displayed logical choices. The new OCR recovers fragments/LaTeX candidates but does not invent missing slot boundaries. Negation/operator fidelity remains unverified.

- **Q55:** MinerU identifies the signal plot as an image. B/C retain an actual PNG and its statement insertion position. Two generated formula candidates remain unverified. The proposed visual touches the locator edge, so full-PDF inspection remains necessary.

- **Q76:** MinerU identifies one table and four image blocks. All four state diagrams are retained as actual PNGs and associated with option fields; hybrid also retains Paddle Persian prose. The native table has eight rows and three combined cells per row, with corrupted header math and omitted/merged values. The printed source has grouped next-state/output columns; no cells were manually repaired.

These are qualitative source/output observations made by the agent, not independent reference
transcriptions or a numerical content-quality test. The strongest engineering result is actual
figure retention and source tracing. It does not establish high-fidelity scientific reconstruction.
MinerU Basic's inspected OCR dictionary contains **zero Arabic-script characters**, and the
installed parse interface has no explicit Persian selector; compatibility evidence is saved for
every B run. It is unsuitable as the sole Persian text authority in this tested configuration.

## Runtime, memory and cost

Hardware measured locally: **4 physical / 8 logical CPU cores**, **15.79 GiB RAM**,
NVIDIA GeForce RTX3050 Laptop with **4096 MiB** VRAM, driver566.26. Both tested profiles explicitly
ran on CPU. Paddle used one requested CPU thread, MinerU four. Jobs were sequential across
engines and cases; each case started a fresh process, so timings include cold initialization.
Peak RSS is sampled every0.1s; CPU time is sampled process-tree time. GPU observations are
device-wide/shared and are not a process-attributable utilization measurement.

| Measured profile | Completed | Campaign wall | Sampled CPU total | Peak process-tree RSS |
| --- | ---: | ---: | ---: | ---: |
| Paddle crop control | 9/9 | 91.16s | 68.45s | 900 MiB |
| MinerU Basic | 9/9 | 159.22s | 277.72s | 1891 MiB |

| Case | Paddle process wall | MinerU process wall | Paddle peak RSS | MinerU peak RSS |
| --- | ---: | ---: | ---: | ---: |
| Q3 | 13.39s | 10.79s | 335 MiB | 936 MiB |
| Q5 | 8.10s | 8.63s | 433 MiB | 944 MiB |
| Q27 | 6.57s | 8.34s | 355 MiB | 724 MiB |
| Q28 | 8.12s | 15.62s | 401 MiB | 1498 MiB |
| Q30 | 8.08s | 20.10s | 406 MiB | 1717 MiB |
| Q37 | 11.06s | 38.16s | 900 MiB | 1891 MiB |
| Q43 | 6.56s | 17.59s | 404 MiB | 1663 MiB |
| Q55 | 7.26s | 15.98s | 366 MiB | 1501 MiB |
| Q76 | 17.38s | 18.33s | 868 MiB | 1598 MiB |

The hybrid's two measured inference stages total **250.38s**;
the final A/B/C adapter and asset-preparation pass took
**0.185s** over all nine cases.
This is not a warm-model service latency measurement. Original A is cached historical output;
its reuse time must not be compared with fresh inference. Different CPU-thread profiles and
cold starts prevent a general throughput ranking. Local external-API charges were **$0**;
electricity/ownership cost is not estimated without power/rate measurements.

## Local VLM and API feasibility (researched, not executed)

The locally available package/checkpoint inventory is saved in `model-inventory.json`, with
29 configuration/weight files hashed. The tested package versions are PaddleOCR3.7.0,
PaddlePaddle3.3.1 and MinerU4.1.7. Startup logs retain full dependency inventories, engine arguments
and devices. No production dependency/environment was installed or upgraded.

MinerU documents Basic as small-model OCR/formula/table processing; Standard/Advanced add a VLM.
Its automatic ONNX GPU selection requires at least6GiB, and an eight-logical-core CPU profile
normally selects Basic. The present4GiB GPU does not meet that automatic GPU policy; forced
CPU Basic was actually tested. This is not proof that every small VLM is impossible on this machine.
[Official MinerU tiers/platform requirements](https://opendatalab.github.io/MinerU/usage/tiers/).

**PaddleOCR-VL-1.6** is a realistic future local candidate to test; official documentation lists
Persian support in the VLM family and describes CPU/GPU deployment paths. No cached VLM
checkpoint was found and no such model was run. Runtime, peak RAM and fidelity for that option
remain unmeasured; Windows/backend/dependency compatibility and a pinned model hash would need
an isolated feasibility run. Do not transfer published benchmark accuracy to these nine questions.
[Official usage/hardware matrix](https://www.paddleocr.ai/latest/en/version3.x/pipeline_usage/PaddleOCR-VL.html),
[official language/model overview](https://www.paddleocr.ai/main/en/version3.x/algorithm/PaddleOCR-VL/PaddleOCR-VL.html).

No supported inference API key was present in normal environment variables or project `.env`
(which is absent). Credentials outside those scopes were not searched. The benchmark runner made no additional
extraction-API request/upload and no API response was invented. Source images were inspected
through this assistant session for identity and qualitative diagnostics; that inspection is
not counted as a reproducible alternative model run or independent transcription reference.
As a documented, **untested** API candidate, `gpt-6.2-sol` accepts images; account access and a
pinned service snapshot were not verified. The checked standard price is $2/M input tokens
and $10/M output tokens. A hypothetical nine-call budget of exactly3,000 input and2,000 output
billable tokens per call costs **$0.234**. That is conditional arithmetic, not measured image
tokenization, a quote or an incurred charge; retries, tools, storage and additional billable
tokens change it. [Official model catalog](https://developers.openai.com/api/docs/models),
[official pricing](https://developers.openai.com/api/docs/pricing).

Local inference reads the source crops on this computer. An API trial would transmit selected
crops to its provider. OpenAI's documented API defaults do not train on supplied API content;
abuse-monitoring retention can be up to30days, with endpoint/account-specific storage exceptions
and controls. Confirm the actual account policy before any future upload. No production review
records, annotations, keys or unrelated files were supplied to inference here.
[Official data controls](https://developers.openai.com/api/docs/guides/your-data).

## References, validation and reproducibility

`reference-workspace/index.html` is a **source-only** nine-case reference workspace, with no
model predictions, guessed formulas or OCR transcriptions. `reference.template.json` is empty
and unverified; `START-HERE.md` explains exact source transcription, language separation,
MathJax notation, table/visual regions, reviewer provenance, unreadable regions and timed
correction sessions. Independent human review remains a real blocker, not an inferred approval.
`measurement-protocol.json` records future scoring separately from current output diagnostics.

Validation passed for **27** A/B/C structured records, all9 crop checksums and all5 content
asset paths/dimensions. Baseline strings/options are unchanged; generated outputs remain
unreviewed. All **15 existing OCR benchmark tests passed**. The static comparison was checked
in a real browser at1440×1000 (Q76) and390×844 (Q55): source/asset images load, diagrams appear
inside their associated choice panels, tables remain visibly unverified, and no horizontal
overflow or JavaScript error was observed. The temporary report server was then stopped.
No new PostgreSQL or broad production regression pass is claimed; production code was untouched.
Final preservation checks match all766 protected file hashes, every review database table,
all99 frozen Phase3B.5 files and395 recorded original inputs. The original Phase3B.4 release
manifest also matches. Source pixels of all five written assets exactly match their selected
source windows; this storage check does not establish complete figure bounds or correctness.

Actual commands from `D:\Test Engine`:

```powershell
.\benchmarks\ocr_eval\.venv\Scripts\python.exe -X utf8 -B data/benchmarks/1405-phase3d1-20261118/prepare.py
.\benchmarks\ocr_eval\environments\paddle\.venv\Scripts\python.exe -X utf8 -B -m ocr_eval.cli run --engine paddle --manifest data/benchmarks/1405-phase3d1-20261118/manifest.json --output data/benchmarks/1405-phase3d1-20261118/paddle-crop-control --dpi 300 --threads 1 --timeout 180
$env:MINERU_MODEL_SOURCE = 'modelscope'
.\benchmarks\ocr_eval\environments\mineru\.venv\Scripts\python.exe -X utf8 -B -m ocr_eval.cli run --engine mineru --manifest data/benchmarks/1405-phase3d1-20261118/manifest.json --output data/benchmarks/1405-phase3d1-20261118/mineru-basic --dpi 300 --threads 4 --timeout 240
.\benchmarks\ocr_eval\.venv\Scripts\python.exe -X utf8 -B data/benchmarks/1405-phase3d1-20261118/assemble.py
.\benchmarks\ocr_eval\.venv\Scripts\python.exe -X utf8 -B data/benchmarks/1405-phase3d1-20261118/build_gallery.py
.\.venv\Scripts\python.exe -X utf8 -B data/benchmarks/1405-phase3d1-20261118/validate_artifacts.py
.\benchmarks\ocr_eval\.venv\Scripts\python.exe -X utf8 -B -m pytest benchmarks/ocr_eval/tests -q -p no:cacheprovider --basetemp .cache/phase3d1-ocr-tests-20261118 --junitxml data/benchmarks/1405-phase3d1-20261118/ocr-tests.xml
```

All commands refuse overwriting their artifacts. For a repeat, copy the benchmark-side scripts
to a fresh campaign directory (or configure fresh output paths); do not rerun exclusive writes
into this completed campaign. Per-case `command.json`, `sample.json`, `startup.json`, native
JSON/Markdown, normalized regions, overlays, stdout/stderr and resource observations are retained.
The original mobile-detector/recognizer configuration matches the historical A OCR profile.

## Deliverables and decision

Output: `D:\Test Engine\data\benchmarks\1405-phase3d1-20261118`.

- `manifest.json`, `samples/`, `source-contact-sheet.jpg`, `question-contact-sheet.jpg`
- `baseline-existing/`, `paddle-crop-control/`, `mineru-basic/`: original and actual fresh results
- `structured-v2/`, schema, `comparison-data-v2.json`, `assets/`: common representation and actual figures
- `comparison.html`: original source alongside A/B/C; self-contained data, local assets, no API needed
- `reference-workspace/`: blind source-only workflow and unverified reference template
- `qualitative-findings.json`, `accuracy-metrics.json`, `resource-comparison.json`, `api-feasibility.json`
- `decision.json`, `model-inventory.json`, artifact/browser checks, tests and preservation manifests

**INCONCLUSIVE** is the production-selection decision. Available Basic fails Persian scientific
content; C demonstrates useful source-pixel preservation but inherits localization and table/math
defects. API and local VLM fidelity were not measured, and no trustworthy accuracy/correction-effort
comparison exists. Consequently LOCAL, API or HYBRID cannot yet be justified as a measured winner.

The recommended **architecture hypothesis** is a review-gated hybrid: immutable source localization;
Persian-capable prose plus a validated scientific model; separately preserved source figures;
structured table/math candidates with uncertainty, raw alternatives and source coordinates.
Treat it as a candidate to test, not a production acceptance decision.

### Minimal Phase3D.2 plan — not implemented

1. Independently transcribe/check these nine source questions, options, math, table and visual
   bounds; record correction effort through actual timed sessions. Keep this set development-only.
2. Fix/explicitly review localization defects before content scoring. Run a pinned Persian-capable
   scientific VLM and, if credentials become available, one budget-limited API model on identical
   crops. Capture native outputs, usage, resource data and privacy settings.
3. Choose a backend only after separate prose/math/table/figure/option validation. Preserve
   disagreement and unreadable regions; gate corrections through existing Review Studio history.
4. Only after those gates, add a narrow optional adapter producing editable drafts through the
   existing generic importer and image-placeholder contract. Preserve keys and default publication
   status; no auto-verification. Reserve fresh unseen source for final generalization testing.

Stop after this benchmark. No receiving-platform or production Phase3D.2 change was made.
