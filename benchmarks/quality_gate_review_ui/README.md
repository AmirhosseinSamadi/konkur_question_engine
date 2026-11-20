# Phase 3D.2G.1 — readable scientific review presentation

Presentation-only, isolated upgrade of the existing calibration workspace. Reads its exact
dataset and label template; reuses its original JavaScript label helpers and Python validator
unchanged. No detector/extractor, inference client, scientific normalization, new runtime
dependency, annotation schema or production integration.

From `D:\Test Engine`:

```powershell
benchmarks\gemini_eval\.venv\Scripts\python.exe -B -X utf8 benchmarks/quality_gate_review_ui/build_ui.py --output data/benchmarks/1405-phase3d2g1-20261118/final/review-workspace
```

Open the new `index.html` locally. The builder refuses an existing destination. All previous
Phase 3D artifacts remain unchanged; images, dataset and template are byte-identical copies.
The dataset/storage identifiers and annotation JSON format stay stable. Import an existing
labels JSON if the browser isolates local-file storage by path. The old page and every saved
label file remain available. There is no automatic transfer/approval or production write.

That is the actual final build command; use an unused destination for any later rebuild.
Authoritative UI/browser evidence is under `data/benchmarks/1405-phase3d2g1-20261118/final`.
Retained development/earlier release directories are not the final delivery.

Existing vendored **MathJax 3.2.2** and its safe extension are copied with license/hash manifest.
Only base/AMS TeX is enabled, no macro/extension loading or external links. Content is built
through DOM text nodes; HTML/SVG input is not interpreted. Rendering failure/control corruption
falls back to an explicit warning and raw expression. TeX is passed unchanged after the single
outer JSON parse, including row-break backslashes. Undelimited inline math uses conservative
presentation boundaries, not content reconstruction; original source text is always available.
An identical secondary formula is hidden from the primary view; differing readings remain
separately available and open for conflict warnings. No equivalence or correct-symbol inference.

Run Python tests with the existing Gemini benchmark Python environment. Browser smoke checks
use the existing `.cache/review-browser-env` Playwright and local Chromium binary only.
Synthetic UI labels and fixtures are never saved as calibration labels or scientific references.
