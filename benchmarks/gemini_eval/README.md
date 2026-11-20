# Isolated Gemini scientific-content benchmark

This package only reads Phase 3D.1 samples/results. It never imports the segmentation
engine, accesses review databases, changes canonical records, or produces an import package.
Python 3.12; official `google-genai[httpx]==3.5.0`. `uv.lock` pins all transitive dependencies.

From `D:\Test Engine` (PowerShell):

```powershell
.tools\bin\uv.exe sync --frozen --project benchmarks/gemini_eval --python .venv\Scripts\python.exe
benchmarks\gemini_eval\.venv\Scripts\python.exe -m gemini_eval --manifest data/benchmarks/1405-phase3d1-20261118/manifest.json --output data/benchmarks/1405-phase3d2a-20261118/my-new-dry-run
```

Dry-run is the default, even if a key exists. It constructs no API client and sends no
requests. Output directories must not already exist. Selection defaults to Q28, Q37,
Q55, Q76; at most four unique samples are allowed. Samples, PDF and baseline image hashes
are checked. The images are the unchanged Phase 3D.1 locator windows, including known
localization limitations. No annotations or reference transcriptions are extractor inputs.

## Live gate — currently blocked

No key was available during implementation. The project model list, project Free Tier
and live responses have **not** been verified. Unit-test responses are synthetic and
are not benchmark results.

`GEMINI_API_KEY` is read from the process environment first. Only when the entry is absent,
the adapter loads that one key from `D:\Test Engine\.env`, using the project's existing
`python-dotenv==1.2.4` version in the isolated environment. Even an empty existing process
entry is preserved. No directory search, variable interpolation, other `.env` settings,
`GOOGLE_API_KEY` fallback, Vertex credentials or billing changes are used. The file is
never copied to artifacts, logs or export ZIPs; `.env` and `.env.*` are ignored by Git
and Docker. Existing Review Studio exports package selected records/images in fresh output
directories, not the repository's configuration files.

Check configuration without creating an SDK client, generating benchmark artifacts or
making any API request (output is only `configured` or `missing`):

```powershell
benchmarks\gemini_eval\.venv\Scripts\python.exe -m gemini_eval.config
```

Set the variable or local file through your normal secret-management mechanism; never put
the key in a command argument, evidence file, source control, report, screenshot, or chat.

The model-list API does not certify billing tier or free quota. Public pricing alone is
also insufficient. The adapter requires **human-confirmed, current account evidence**:

1. Check the project's AI Studio billing tier and active model quotas, without enabling
   billing. Confirm that this environment's key belongs to that same project, billing
   is disabled, the tier is Free, and at least four free requests remain.
2. Save a redacted evidence artifact locally (exclude API keys), copy
   `free-tier-evidence.template.json` to a new local evidence file, and fill the actual
   project/model/reviewer, timezone-aware timestamp, quota, artifact path and SHA-256.
   `Get-FileHash -Algorithm SHA256` can hash the artifact. Use lowercase hash text.
   Do not edit the deliberately unconfirmed template. Evidence expires after 24 hours.
3. Recheck official pricing and capabilities. The reviewed public policy currently
   includes only the exact `gemini-3.8-flash` name, checked 2026-11-18 and expiring
   2026-11-25. This is a public-policy candidate, **not a selected/available project model**.
   Refresh policy through review of official sources when it expires; do not simply extend
   the date or infer eligibility from a model name.
4. Only after those checks, explicitly opt in:

```powershell
benchmarks\gemini_eval\.venv\Scripts\python.exe -m gemini_eval --manifest data/benchmarks/1405-phase3d1-20261118/manifest.json --output data/benchmarks/1405-phase3d2a-20261118/first-live-run --live --model gemini-3.8-flash --free-tier-evidence PATH_TO_LOCAL_REDACTED_EVIDENCE_JSON
```

Human evidence is an attestation, not an automated Google billing lookup. The SDK/key
alone cannot establish that account state. Missing, stale, inconsistent, paid-tier or
unconfirmed evidence blocks **before any discovery or image request**. The adapter then
performs one bounded model-list request and checks exact name/generateContent support.
It does not use aliases, follow automatic pager continuation, or switch models if absent.
Vision/JSON support is independently checked against the public capability policy.

## Request, cache and recovery limits

- One inline-image generation call per sample, at most four per invocation. No uploads,
  token-count calls, tools, search, solving, parallelism, automatic retry or response repair.
- SDK retry attempts are explicitly **1**, including the original request. A fixed HTTPS
  Gemini Developer API endpoint and a nonredirecting, proxy-independent HTTP client are used.
- Temperature 0; one candidate; 8192 maximum output tokens (including the model's token
  accounting); low thinking level. A token cap is not a correctness or free-tier guarantee.
- Stop the entire remaining batch on rate limit, permission, network, invalid JSON, safety,
  truncation or other failure. Usage is recorded whenever returned. Missing usage stays null.
  A partially successful batch remains a failure, with pending cases explicitly not run.
- A durable attempt reservation is written **before** each generation. After an ambiguous
  timeout/crash, do not delete it to retry: a request might already have been processed.
  Review it manually; this phase does not implement a retry command.
- Successful unverified output is cached by exact model, image SHA-256, prompt version/hash,
  schema hash and generation configuration. A validated cache hit sends no image request.
  Default cache/attempt journal: `benchmarks/gemini_eval/.cache`. Keep it across invocations.
  Changing the cache location or prompt defines a different experiment; it is not authority
  to repeat this phase's first controlled run or expand beyond four cases.
- Generation errors retain the HTTP code, sanitized SDK API status/message, model,
  credential-free endpoint, elapsed time and only allowlisted response request IDs,
  Retry-After and content type. Missing fields stay null. Request/auth/cookie headers,
  exception strings, request bodies, echoed image bytes and prompt text are omitted or
  redacted. HTTP loggers are suppressed. The adapter never stores the key or its fingerprint.
- HTTP transport connection retries are explicitly zero as well as SDK attempts=1.
  A later manual repeat requires explicit authorization and a separate experiment/cache;
  keep the previous attempt reservation and all original outputs intact.

## Output and interpretation

`summary.json`, per-case JSON, `token-usage.json`, `comparison-index.json`, immutable copies
of the four source PNGs, previous baseline JSON/figures and offline `comparison.html`.
Successful live responses additionally produce raw JSON text, sparse options, uncertainty,
model-reported source coordinates, actual source figure crops (maximum width 1200), and
unverified region overlays. Coordinates are projected through each original sample's
pixel-to-PDF transform. These are **model-reported**, not independently checked boundaries.

All records remain unreviewed, accuracy-unverified, export-ineligible. Null/missing options
are retained; the schema never manufactures four choices. Formula LaTeX and table markup
are escaped in the report, not executed. Figure crops are pixels from the source, not
model-generated drawings. No CER/WER, formula, table, figure or invention score is available
without independently verified references. No model recommendation can follow from dry-run.

```powershell
Push-Location benchmarks/gemini_eval
.venv\Scripts\python.exe -m pytest -q
.venv\Scripts\ruff.exe check src tests
.venv\Scripts\ruff.exe format --check src tests
Pop-Location
```

Official sources, checked 2026-11-18:
[SDK](https://pypi.org/project/google-genai/3.5.0/),
[Free Tier pricing](https://aistudio.google.com/docs/pricing#gemini-3.8-flash),
[image and structured-output capability](https://aistudio.google.com/docs/models/gemini-3.8-flash),
[project rate limits](https://ai.google.dev/gemini-api/docs/rate-limits),
[billing tiers](https://ai.google.dev/gemini-api/docs/billing).
