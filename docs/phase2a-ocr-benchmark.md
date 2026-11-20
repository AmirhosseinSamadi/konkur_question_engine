# Phase 2A: real Persian OCR evaluation

Evaluated on 2026-11-05 using the unchanged 27-page `data/raw/1405/exam.pdf`. The benchmark is isolated from production ingestion, its environment, database and schema.

## Actual result

**Diagnostic evaluation completed; accuracy-based acceptance is BLOCKED by missing independently verified references.** The user confirmed no verified references are available. CER, WER, formula fidelity and answer-cell accuracy are **NOT SCORED**, with null values throughout the real-document results.

Five representative pages (3, 6, 15, 20, 27) were rendered at 150 and 300 DPI. PP-OCRv5 mobile ran at both resolutions; MinerU Basic ran at 300 DPI. All **15 final comparison jobs completed on CPU**. Initial failed/partial attempts and their errors remain preserved.

| Area | Finding |
| --- | --- |
| Persian/English prose | PP-OCRv5 recovered useful draft text, with spacing, numeral and RTL-order defects. |
| Formulas/diagrams | Paddle fragments notation; MinerU Basic sometimes misclassifies Persian prose as formulas and generates repetitive LaTeX. Neither establishes print-faithful mathematical recovery. |
| MinerU compatibility | Basic runs locally, but its tested default OCR dictionary has no Arabic-script characters and the installed public API exposes no Persian selector. Other tiers/GPU were not tested. |
| Page 27 key table | Raw text and images remain unverified. Deleted, special and multiple-option cells require review. MinerU supplies one parent table region, without usable cell geometry for the current scorer. |
| Resolution | Body scans have approximately 600 × 594 effective DPI; the final page is 300 × 300. Detector resizing means 300-DPI input alone does not establish superior recognition. |
| Runtime | Per-page process wall time, CPU time, sampled RAM and shared GPU observations are recorded. Engine runs overlapped; timings are not a controlled speed ranking. |
| Preservation | PDF hash/mtime, 10 sample hashes, 23 production source/config hashes and the PostgreSQL snapshot match their baselines. No canonical records changed. |
| Checks | 15 benchmark tests passed; production regression: 37 passed, 3 PostgreSQL-only tests skipped. Ruff and three isolated lock checks passed. No new PostgreSQL integration pass is claimed. |

## Deliverables

- [Detailed evidence and actual extraction examples](../data/ocr_benchmarks/1405-phase2a-20261105/phase2a-report.md).
- [Side-by-side HTML comparison with overlays](../data/ocr_benchmarks/1405-phase2a-20261105/comparison/comparison.html).
- [Structured results and resource summary](../data/ocr_benchmarks/1405-phase2a-20261105/benchmark-results.json).
- [Page samples, source checksum and geometry manifest](../data/ocr_benchmarks/1405-phase2a-20261105/manifest.json).
- [Ground-truth annotation template](../data/ocr_benchmarks/1405-phase2a-20261105/ground-truth.regions.template.json).
- [Model checksums](../data/ocr_benchmarks/1405-phase2a-20261105/model-inventory.json) and [preservation evidence](../data/ocr_benchmarks/1405-phase2a-20261105/production-preservation.json).
- [Final artifact validation](../data/ocr_benchmarks/1405-phase2a-20261105/artifact-validation.json): 15 overlays and 988 region geometries checked; all 48 checked local report links resolve.
- [Evaluation CLI and reproduction instructions](../benchmarks/ocr_eval/README.md).

The output directory is `data/ocr_benchmarks/1405-phase2a-20261105/`. Each successful run contains per-page sample references, native engine JSON, normalized text/coordinates/native reading order, confidence when available, PNG overlays, commands, package versions, stdout/stderr and resources. See `paddle-mobile-300-attempt-02`, `paddle-mobile-150-attempt-03`, and `mineru-basic-300-mirror-attempt-02`. Failed attempts were not overwritten.

## Reproducing the evaluated profiles

Use the isolated environments described in the CLI README. The evaluated configuration corresponds to the following commands; **change output paths for a new run** because existing output directories are protected against overwrite. The per-page `command.json` files retain the executed subprocess arguments. Model downloads require network access; documents are processed locally.

```powershell
$env:PYTHONUTF8 = '1'
.\benchmarks\ocr_eval\.venv\Scripts\konkur-ocr-eval.exe prepare `
  --pdf data/raw/1405/exam.pdf `
  --output data/ocr_benchmarks/new-campaign --pages 3,6,15,20,27 --dpis 150,300

.\benchmarks\ocr_eval\environments\paddle\.venv\Scripts\konkur-ocr-eval.exe run `
  --engine paddle --manifest data/ocr_benchmarks/new-campaign/manifest.json `
  --output data/ocr_benchmarks/new-campaign/paddle-300 --dpi 300 --threads 1

.\benchmarks\ocr_eval\environments\paddle\.venv\Scripts\konkur-ocr-eval.exe run `
  --engine paddle --manifest data/ocr_benchmarks/new-campaign/manifest.json `
  --output data/ocr_benchmarks/new-campaign/paddle-150 --dpi 150 --threads 1

$env:MINERU_MODEL_SOURCE = 'modelscope'
.\benchmarks\ocr_eval\environments\mineru\.venv\Scripts\konkur-ocr-eval.exe run `
  --engine mineru --manifest data/ocr_benchmarks/new-campaign/manifest.json `
  --output data/ocr_benchmarks/new-campaign/mineru-basic-300 --dpi 300 --threads 4
```

## Phase 2B recommendation

First obtain independent region transcriptions and exact key-cell annotations, then score the fixed samples. Keep the tested PP-OCRv5 mobile profile as a provisional, review-only prose candidate. Evaluate RTL/layout separately and retain formulas/diagrams as image evidence until fidelity is demonstrated. Keep answer-key data quarantined and preserve ambiguity exactly; neither OCR confidence nor table structure verifies an answer. Do not use the evaluated MinerU Basic profile as a Persian authority. No segmentation, answer matching or production ingestion change was introduced.
