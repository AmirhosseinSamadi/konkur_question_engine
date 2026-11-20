# Offline scientific extraction quality gate

Experimental library and CLI, independent of production ingestion, Review Studio and export.
Python 3.12 standard library only; no new installation or cloud dependency is required.
It does not read dotenv, construct inference clients, execute TeX, choose a correct reading,
apply substitutions, approve records, or perform retries.

From `D:\Test Engine`:

```powershell
benchmarks\gemini_eval\.venv\Scripts\python.exe -X utf8 benchmarks/scientific_quality_gate/run_benchmark.py --output data/benchmarks/1405-phase3d2f-20261118/my-new-offline-run
```

The output directory must be new. Existing files are never overwritten. The runner loads
the nine Phase 3D.1 cases (Paddle crop output, MinerU and hybrid), the saved successful
Q37/Q28 Gemini whole-question outputs, and the Q28 region reconstruction: 30 evidence
records total. Diagnostic error/reference labels are not gate inputs.

Generic use with an explicit evidence IR:

```powershell
Push-Location benchmarks/scientific_quality_gate
..\gemini_eval\.venv\Scripts\python.exe -m quality_gate --input ../../data/benchmarks/1405-phase3d2f-20261118/release/evidence-ir.json --output ../../data/benchmarks/1405-phase3d2f-20261118/new-warnings.json
..\gemini_eval\.venv\Scripts\python.exe -m pytest -q
..\gemini_eval\.venv\Scripts\ruff.exe check .
Pop-Location
```

Both executable entry points install a process audit guard that blocks socket operations,
HTTP dispatch and subprocess execution before dispatch. Core code contains no network or
SDK imports. The benchmark verifies that no cloud/HTTP/dotenv client was imported.

## Evidence IR

`check_records(records)` accepts JSON-compatible records with:

- `id`, `question` (evidence-group identifier, not a rewritten exam/annotation number).
- `source`: input JSON path/hash/pointer, PDF hash, page, available bounding rectangle,
  original image path/hash and localization uncertainty.
- `fields`: `path` (original JSON pointer), `role` (`statement`, `option`, `unassigned`),
  nullable `text`, optional `slot`, printed `marker`, and associated `formulae`.
- Optional explicit `comparison_group`, only when candidate fields can be compared.
  Matching PDF hash/page are additionally required. A declared option slot is an
  unverified alignment hint, not proof of correct association.
- `assets`: declared asset root, relative path, checksum and field role (`statement` or
  `option:n`). Checks verify confinement/existence/hash, not image relevance, decoding
  integrity or completeness of the drawing.
- `unassigned_math`, `tables` and `mapping_unresolved` as applicable.

The adapters keep unmapped OCR regions unmapped. A synthetic absent statement in raw OCR
points to its actual JSON root, not a fabricated source text field. Global MinerU formula
blocks are not silently assigned to question fields. Source scopes can be coarse;
warnings never fabricate a glyph-level bounding box.

## Rules and limits

The output includes stable warning IDs, severity, rule, field, source provenance, compared
readings and `correct_reading_selected:false`. Input text is never changed. Sorting and
warning IDs are deterministic for identical inputs. No timestamp/random ID enters the core.

The static TeX profile is explicitly limited. It recognizes base/AMS-like commands,
delimiters, brace balance, incomplete plain-TeX root syntax and suspicious repeated math
tokens. It is **not a full MathJax compiler**. It is deliberately stricter than the current
frontend about macros/extensions; outside-profile does not mean academically wrong.
Valid `\rho`, `\pi`, `\lambda`, and `\circ` are never blacklisted.

Control codepoints from incorrectly escaped JSON strings are flagged without restoring
commands. Corrupted strings are excluded from math comparisons. For comparison only,
Persian/Arabic digits, Unicode Greek spellings, whitespace, style wrappers and explicit
printed option markers are normalized. No rho-to-pi, lambda-to-8, circ-to-zero or root
reinterpretation is implemented.

Unique matching-LHS equations can expose internal contradictions. Similar token structure
in explicitly aligned fields can expose cross-output disagreements. This cannot prove
equivalence or decide which reading is true. Repeated definitions, dissimilar formulas,
unmapped text and unsupported syntax can escape comparison. Legitimate equivalent
expressions can still trigger review. Geometry warnings compare source rectangles; they
are not independent boundary-accuracy estimates.

An image-only choice with an existing linked asset is not flagged as empty merely because
its text is null. Peer visual differences are explicitly unverified. Incorrect nonempty
table cells, plausible wrong symbols, clipped figures and shared mistakes remain blind spots
without independent references. Every warning, including formatting information, currently
marks the evidence record for review. No-warning is never a correctness certificate.

## Evaluation and retry proposal

Historical Phase 3D text/formula references are unverified. Precision, recall and real-data
false-positive/negative counts remain null. Diagnostic probes reuse prior assistant
observations and are development checks. Unit tests use synthetic fixtures; they test
rule behavior, not exam accuracy.

`selective-retry-policy.json` is documentation only: no executor or scheduling. A later
explicitly authorized run may select at most one reviewed source crop, with request budget
1, input budget 2000 tokens and max output 2048 (combined budget 4048). If a trustworthy
offline input-token bound cannot be established, do not send. No token-count API is used.

Only a clearly localized content conflict or genuine missing field could justify manual
selection. Formatting differences alone never justify an API request. Recover missing
assets offline, review order/geometry against the original, stop on access/quota/service
errors, preserve conflicting readings, and require human review after the retry.
Running this offline tool does not authorize execution of that policy.
