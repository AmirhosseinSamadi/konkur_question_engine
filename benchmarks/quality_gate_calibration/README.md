# Phase 3D.2G human calibration workspace

This is an offline annotation package builder, **not a new or modified quality gate**.
It reads the frozen Phase 3D.2F release IR and 73 warnings without running the detector.
No scientific labels/corrections, API clients, credentials, production writes or new dependencies.

From `D:\Test Engine`, prepare a **new** destination:

```powershell
benchmarks\gemini_eval\.venv\Scripts\python.exe -B -X utf8 benchmarks/quality_gate_calibration/prepare.py --output data/benchmarks/1405-phase3d2g-20261118/review-workspace
```

Open its `index.html` in Chrome/Edge. Everything loads from local files; no server or
internet is required. Read `REVIEW_INSTRUCTIONS.md`. The 18 purposively sampled warnings
cover all 11 active rules; 10 field-local unflagged controls search for missed errors.
Original images are hash-checked copies, never retouched or inferred from predictions.
All 73 warning details are available for checking whether a discovered error was missed.

The label template is completely empty. Human name, source judgment, notes, impact,
issue deduplication ID and explicit verification are recorded separately from extraction
records. Draft edits revoke verification and retain previous values in local history.
Download labels to save; import a matching file to resume. Browser storage is convenience
only. File import retains the previous session in the export history and never writes to
the template or original source files. There is no production import or automatic retry.

Stop when prepared until human labels are available. No whole-dataset precision/recall
can be inferred from this purposive sample. The pending report defines future sample-only
metrics and deduplication/adjudication requirements. `RETRY_CRITERIA.md` is a provisional
human triage recommendation, not a measured retry outcome or execution authorization.

Tests (synthetic labels, never benchmark ground truth):

```powershell
Push-Location benchmarks/quality_gate_calibration
..\gemini_eval\.venv\Scripts\python.exe -B -m pytest -q
..\gemini_eval\.venv\Scripts\ruff.exe check .
..\gemini_eval\.venv\Scripts\ruff.exe format --check .
Pop-Location
```
