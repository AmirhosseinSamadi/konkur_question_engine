# Phase 3D.2A — Gemini Free-Tier vision benchmark

Date: 2026-11-18. Repository: `D:\Test Engine`.

**Decision: BLOCKED for live evaluation. The adapter and four-case dry-run are complete.**
`GEMINI_API_KEY` is absent from the execution environment. No Gemini model-list,
generation, upload, token-count, billing or other project API request was made. No project
model was selected, no project Free Tier was confirmed, and no Gemini extraction exists.
The user explicitly authorized the adapter/dry-run fallback when credentials are unavailable.

## Actual execution and evidence

Executed from the repository root:

```powershell
benchmarks\gemini_eval\.venv\Scripts\python.exe -m gemini_eval --manifest data/benchmarks/1405-phase3d1-20261118/manifest.json --output data/benchmarks/1405-phase3d2a-20261118/dry-run-01
```

Exit code 0 (successful **dry-run**, not successful API evaluation). Actual stdout:

```text
BLOCKED_CREDENTIALS_UNAVAILABLE; generation_requests=0; model_list_requests=0
```

Output: `D:\Test Engine\data\benchmarks\1405-phase3d2a-20261118`.

- [Offline four-column comparison](../data/benchmarks/1405-phase3d2a-20261118/dry-run-01/comparison.html)
- [Execution summary](../data/benchmarks/1405-phase3d2a-20261118/dry-run-01/summary.json)
- [Per-question baseline provenance](../data/benchmarks/1405-phase3d2a-20261118/dry-run-01/comparison-index.json)
- [Token report](../data/benchmarks/1405-phase3d2a-20261118/dry-run-01/token-usage.json)
- Per-question `q028_300dpi.json`, `q037_300dpi.json`, `q055_300dpi.json`, `q076_300dpi.json`
  in `dry-run-01`; each has null transcription/usage, zero requests, unreviewed status.
- `environment.json`, `implementation-hashes.json`, `execution.json`, `failure-analysis.json`,
  `preservation-before.json`, `preservation-after.json`, `tests.log`, `tests.junit.xml`, `ruff.log`.

## API and cost gates

| Gate | Result | Evidence / limit |
|---|---|---|
| Official SDK, isolated dependencies | PASS | `google-genai[httpx]==3.5.0`, separate `.venv` and `uv.lock` |
| Four original Phase 3D.1 images | PASS | Manifest/PDF/PNG hashes and dimensions checked; byte-identical copies |
| API credential | BLOCKED | `GEMINI_API_KEY_present=false`; no secret-file search or alternate key |
| Project model availability | NOT TESTED | Requires authenticated project model listing |
| Project Free Tier and active free quota | BLOCKED | No project evidence; public pricing is insufficient |
| Live image requests | NOT TESTED | 0 requests, 0 cache hits, no response data |
| Token consumption | NOT AVAILABLE | No returned usage; values null, not invented zero-token responses |
| OCR/math/table accuracy | NOT TESTED | No Gemini response and no independently verified text reference |
| Adapter safety/regression tests | PASS | 35 passed; Ruff checks/format clean |
| Existing datasets/history/contract | PASS | Preservation hashes and read-only database row snapshots unchanged |

Public policy was checked against current official sources. The exact
`gemini-3.8-flash` model currently documents image input and structured JSON output, and
its Standard input/output pricing includes a Free Tier. This is only a **public-policy
candidate**, not a claim that this project can use it for free.
[Capabilities](https://aistudio.google.com/docs/models/gemini-3.8-flash),
[pricing](https://aistudio.google.com/docs/pricing#gemini-3.8-flash).

Project eligibility must also be checked in AI Studio. A model appearing in `models.list`
does not verify its billing tier or remaining free quota. No billing was enabled.
[Project rate limits](https://ai.google.dev/gemini-api/docs/rate-limits),
[billing tiers](https://ai.google.dev/gemini-api/docs/billing).

Live mode is fail-closed: it requires `--live`, the environment key, an exact model in a
recently reviewed public free-vision policy, and a matching, current, human-confirmed
project evidence file with a redacted evidence artifact/checksum. Account evidence is
**an explicit human attestation, not a programmatic billing lookup**. Evidence expires
after 24 hours; the current public policy expires 2026-11-25. The unfilled template cannot
authorize execution. No discovery/image call occurs before these gates pass.

After the gates, one bounded model-list request checks exact model name and generateContent
support. No aliases, fallback model or automatic pagination. Generation uses original PNG
bytes inline, temperature 0, one candidate, low thinking and max 8192 output tokens. No
search, tools, answer selection, token-count preflight or file upload. SDK retry attempts
are explicitly 1, including the first attempt; HTTP 429/500 transport tests confirm one
request. The remaining batch stops on any error, safety block, truncation or invalid JSON.

Each generation is durably reserved before sending. A timeout/crash cannot silently resend
the image. Successful unverified responses are cached by model, source-image hash,
prompt version/hash, JSON schema hash and generation configuration. A corrupted cache blocks
instead of triggering paid/regenerated work. Missing usage remains null, including errors.

## Four-question comparison and inherited failure analysis

The report uses the **actual, already executed** Phase 3D.1 Paddle crop controls and MinerU
Basic outputs on these same PNGs. Neither OCR framework was rerun. Text-character and
region counts below describe outputs, not accuracy. Formulas inside merged windows cannot
be attributed to a single question without further review.

| Case / page | Original PNG | Paddle chars | MinerU chars | MinerU math / tables / figures | Gemini |
|---|---|---:|---:|---|---|
| Q28 / 6 | 1806×670, 300 DPI | 109 | 158 | 2 / 0 / 0 | NOT RUN |
| Q37 / 8 | 2095×1827, 300 DPI | 295 | 3667 | 11 / 0 / 0 | NOT RUN |
| Q55 / 12 | 2006×607, 300 DPI | 103 | 164 | 2 / 0 / 1 | NOT RUN |
| Q76 / 16 | 1953×1616, 300 DPI | 358 | 467 | 0 / 1 / 4 | NOT RUN |

Source: unchanged Phase 3D.1 `manifest.json`; original PDF SHA-256:
`1c3ef609bcf5c6c7b2a4339f78c6f3af9676ab6c8d01f97b649c8941b8511e6c`.
All original image hashes and PDF-point rectangles are in per-case JSON. Prior diagnostic
findings remain attributed to [Phase 3D.1](phase3d1-scientific-content-benchmark.md):

- **Q28, p6, [109.60,314.56,542.72,475.20] pt:** Paddle fragments the expressions;
  MinerU produces unverified fraction/radical LaTeX with suspect numeral recognition.
  Example native output: `\frac { r \pi } { r }`. This is an OCR example, not a corrected formula.
- **Q37, p8, [52.48,386.96,555.00,825.28] pt:** the unchanged locator contains printed
  Q37 and Q38; original candidate options belong to the later block. MinerU's 3667-character
  output includes a long repeated `\tan \alpha` sequence. Do not interpret extra output as
  improved recovery. The Gemini prompt explicitly requires adjacent-question separation,
  but that capability has not been exercised against the API.
- **Q55, p12, [61.00,401.00,542.24,546.48] pt:** MinerU supplies one actual source plot
  crop and two unverified formula candidates. The plot touches the locator edge; a model
  cannot recover content outside the supplied image. Source clipping remains a review concern.
- **Q76, p16, [72.00,117.52,540.56,505.00] pt:** MinerU preserves four actual state-diagram
  crops and emits one table; its native table has eight rows and three combined cells per
  row, suspect header math and missing/merged values. Paddle flattens table/diagram labels
  into text. The existing table is shown escaped, never silently repaired or trusted.

There is no Gemini evidence for text fidelity, mathematical symbols, missing information,
tables, figures, invention or structure. These assessments remain **NOT TESTED**. CER/WER,
mathematical fidelity, cell accuracy and invention metrics are all null. No academic
correctness, superiority, model-selection outcome or production readiness is claimed.

## Implementation and verification

Only new files under `benchmarks/gemini_eval`, this report, and the separate Phase 3D.2A
diagnostic directory were added. Main modules: `cli.py` (orchestration/input validation),
`adapter.py` (SDK/cache/source projection), `schema.py` (sparse transcription), `safety.py`
(free-access gates), `report.py` (escaped offline comparison), `core.py`, and versioned
`prompt.txt`. See the package [README](../benchmarks/gemini_eval/README.md) for launch/live
gate instructions and recovery limitations.

Automated checks executed in the isolated benchmark environment:

```powershell
Push-Location benchmarks/gemini_eval
.venv\Scripts\python.exe -m pytest -q -rA --junitxml ../../data/benchmarks/1405-phase3d2a-20261118/tests.junit.xml
.venv\Scripts\ruff.exe check src tests
.venv\Scripts\ruff.exe format --check src tests
Pop-Location
```

Results: **35 passed**, no failures/skips; Ruff clean; 9 Python files formatted. Tests cover
no-client dry-run, credential fallback prevention, project/paid/expired/quota/model guards,
four-case cap, sparse options, raw Persian/LaTeX preservation, no duplicate slots, original
PNG bytes through the real SDK's mock HTTP transport, single HTTP attempt on 429/500,
cache reuse/corruption, interrupted-attempt recovery, batch stop, usage, figure dimensions,
PDF-coordinate projection, original-source preservation and escaped HTML injection.
**All HTTP transports in tests were mocked. These tests are not live Gemini results.**

The HTML was opened in a real browser at its default 1280×720 viewport: four columns,
all nine images loaded (four sources plus five prior MinerU figure crops), and all four
Gemini statuses visibly blocked. Screenshot:
`data/benchmarks/1405-phase3d2a-20261118/report-q76-browser.jpg`.
Mobile layout was not browser-tested in this phase. An initial sandboxed loopback server
was inaccessible; a loopback-only server outside the sandbox resolved that diagnostic issue.
No production services, firewall settings or existing browser pages were changed.

Preservation check: **1096 pre-existing files** match their before hashes, and all tables
in **two Review Studio databases** match their original row counts and hashes. Source
PDF/OCR, prior benchmarks/annotations, segmentation source, 1404 handoff/review history,
production configuration/lock and CONTENT_STANDARD remain unchanged. Production pytest,
PostgreSQL and new extraction/segmentation runs were not needed or claimed in this phase.

## Next step and expansion gate

1. Make `GEMINI_API_KEY` available locally and provide current redacted project Free Tier
   evidence. Do not paste the key into chat or enable billing. Recheck current official
   pricing/capabilities before the first live run.
2. Execute the same four-case command with explicit live gates **once**. Keep its attempt
   journal; stop on quota/error. Inspect raw output against the original image for skipped
   text, symbol changes, diagram loss, table cell alignment and invented content.
3. Obtain independent source transcriptions for text/formula/table accuracy. A human may
   inspect generated results diagnostically, but that does not create independent ground truth.
4. Decide whether to expand to the five remaining Phase 3D.1 cases only after that review
   and a new explicit run budget. Treat corrected Q37/Q55 crops as a separate experiment,
   preserving the original locator benchmark. Do not integrate Gemini into production yet.

Stop condition respected: adapter/dry-run completed; live benchmark and superiority decision
remain blocked by missing credentials/project evidence. No attempt to bypass those gates.
