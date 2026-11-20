# Phase 2A: isolated OCR evaluation

This is a separate Python project. It never imports the production service, connects to its database, changes API/schema contracts, segments questions, matches answers, or marks a key verified. Original PDFs, rendered PNGs, native OCR JSON, normalized regions, and generated overlays remain separate. Output directories and JSON artifacts are created exclusively; reruns need a new output path.

## Reproduce on Windows

Use the project's uv executable or uv 0.9.7. The three included lockfiles pin the benchmark core and two independent engine environments. Python 3.12.12 is selected; production dependencies and `uv.lock` are untouched.

```powershell
uv sync --locked --project benchmarks/ocr_eval
uv sync --locked --project benchmarks/ocr_eval/environments/paddle
uv sync --locked --project benchmarks/ocr_eval/environments/mineru

.\benchmarks\ocr_eval\.venv\Scripts\konkur-ocr-eval.exe prepare `
  --pdf data/raw/1405/exam.pdf --output data/ocr_benchmarks/new-campaign `
  --pages 3,6,15,20,27 --dpis 150,300

.\benchmarks\ocr_eval\environments\paddle\.venv\Scripts\konkur-ocr-eval.exe run `
  --engine paddle --manifest data/ocr_benchmarks/new-campaign/manifest.json `
  --output data/ocr_benchmarks/new-campaign/paddle-300 --dpi 300 --threads 1

.\benchmarks\ocr_eval\environments\mineru\.venv\Scripts\konkur-ocr-eval.exe run `
  --engine mineru --manifest data/ocr_benchmarks/new-campaign/manifest.json `
  --output data/ocr_benchmarks/new-campaign/mineru-basic-300 --dpi 300 --threads 4
```

Set `PYTHONUTF8=1` when redirecting Persian text. Model downloads require network access on first use; documents are processed locally, with no remote inference fallback. The runner puts PaddleX/Hugging Face/MinerU caches under `benchmarks/ocr_eval/.models`, not global user caches. Do not remove old failed runs; their stderr/resource files explain compatibility failures. All commands take `--help`.

Paddle is pinned to PaddleOCR 3.7.0 / PaddlePaddle 3.3.1. The evaluated working profile explicitly selects `PP-OCRv5_mobile_det`, `arabic_PP-OCRv5_mobile_rec`, CPU, no MKL-DNN, max detector side 1536, recognition batch one, and one CPU thread. A 300-DPI input does not mean the detector operates on every original pixel: its internal resize is recorded. `OCR_EVAL_DETECTOR` can explicitly select a different compatible PP-OCRv5 detector, with a new output directory.

MinerU 4.1.7 uses the stateless local Basic API with ONNX CPU execution. Its current public API has no explicit Persian selector; the bundled Basic OCR dictionary contains no Arabic-script characters. That run is labeled `language=engine_default` and must not be called a Persian-configured recognizer. Its formulas/layout can still be inspected diagnostically. Standard/Advanced VLM tiers and GPU execution are not evaluated by these commands.

## Annotation and scoring

The user confirmed that no independently verified reference transcriptions are available. Templates therefore contain null text, null boxes, and `verified=false`. **Do not populate them from an OCR engine and then call them ground truth.** Do not mark assistant visual observations as human-verified transcriptions.

For each independently reviewed region, record:

- `id`, `kind` (`text`, `math`, or `answer_cell`), and source page number.
- `bbox_points` in unrotated PyMuPDF top-left points, not rendered pixels. Use the manifest's coordinate transform.
- `reference_text` exactly as seen; preserve Persian/Arabic variants, ZWNJ, numerals, punctuation, deletion labels and multiple/ambiguous answer choices.
- `accepted_alternatives` only when a human explicitly approves an ambiguity policy; do not infer one option.
- `verified=true`, reviewer identity, and timezone-aware verification time only after actual independent checking.
- `hypothesis_joiner` appropriate to the annotated region (`\n` for lines, often a space for a cell).

For math, declare the reference representation consistently in notes. The implemented metric is exact transcription match, not symbolic mathematical equivalence. Answer-cell exact match preserves the entire cell and does not verify answer correctness or official provenance.

```powershell
.\benchmarks\ocr_eval\.venv\Scripts\konkur-ocr-eval.exe score `
  --summary data/ocr_benchmarks/new-campaign/paddle-300/summary.json `
  --ground-truth path/to/independently-reviewed-reference.json `
  --output data/ocr_benchmarks/new-campaign/reviewed-metrics.json
```

Scoring checks the PDF checksum and reviewer evidence. It chooses OCR regions whose centers lie within each reference bbox, retaining native engine order. CER uses NFC and CRLF-to-LF only; WER splits on whitespace. There is no letter/digit folding or answer normalization. Engine reading order is not assumed correct. Incomplete annotation limits the scored scope; failed/missing page outputs are reported as unscored coverage. Without eligible references, all accuracy metrics are null and status is `not_scored`.

## Comparison and resource records

```powershell
.\benchmarks\ocr_eval\.venv\Scripts\konkur-ocr-eval.exe report `
  --summaries path/to/paddle/summary.json path/to/mineru/summary.json `
  --output data/ocr_benchmarks/new-campaign/comparison
```

The report creates Markdown and local HTML grouped by source page, with source-region overlays, original engine sequence IDs/confidence, and escaped uncorrected text. Overlays do not change source images. MinerU coordinates are adapted from its normalized `[0,1]` MiddleJson bboxes; Paddle polygons are in sample pixels. Both map to PDF points. MinerU block confidence is null where the public result has none; confidence is never a correctness claim. Native JSON retains engine-specific detail omitted by the normalized projection.

Each page has a fresh subprocess, stdout/stderr, exit code, timeout status, wall time, sampled process-tree CPU seconds and RSS peak, and device-wide GPU utilization/memory samples. Worker JSON records CPU time and model initialization/inference timings where available. These measurements include imports/cold initialization/downloads unless a separate timing is exposed, may miss short peaks, and can be affected by other host processes. They are not controlled throughput benchmarks. The initial server-detector crash is retained, not silently replaced by the successful mobile-detector results.

## Tests

```powershell
.\benchmarks\ocr_eval\.venv\Scripts\python.exe -m pytest benchmarks/ocr_eval/tests -q
```

Tests use synthetic strings/PDFs and need no model download or database. They verify scoring eligibility, missing-reference behavior, text normalization boundaries, exact ambiguous-cell/formula metrics, geometry scaling, original preservation, and refusal to overwrite an output directory. They do not claim real OCR accuracy.

See the actual campaign report linked from `docs/phase2a-ocr-benchmark.md` for executed results, limitations and the Phase 2B recommendation.
