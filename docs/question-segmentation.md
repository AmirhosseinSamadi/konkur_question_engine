# OCR question segmentation (Phase 3B.2)

The current algorithm is `geometry-label-abstention/v2`. The byte-reproduced v1 baseline
and the paired real-input comparison are recorded in
[Phase 3B.2](phase3b2-ground-truth-benchmark.md). Real-exam accuracy remains unscored
without independently reviewed geometric references. Version 2 separates section-heading
bands from columns, uses explicit option labels for math-row direction, associates separate
label/text fragments, and recognizes corroborated compact Persian option markers.

Use the [blind annotation workflow](segmentation-reference-annotation.md) to create new
references. `python -m konkur.segmentation.annotate --help` describes its CLI. Preparing
an annotation workspace never creates verified references or modifies canonical records.

This local, offline module turns existing OCR page regions into **unreviewed candidates**.
It does not import candidates into Review Studio, extract answers, generate a Draft ZIP,
correct academic text, or approve content. No new dependencies are required.

From `D:\Test Engine`, using the unchanged Phase 3A OCR outputs:

```powershell
.\.venv\Scripts\python.exe -X utf8 -B -m konkur.segmentation `
  --summary data/benchmarks/1405-phase3a-20261110/attempt-02/paddle-300/summary.json `
  --pdf data/raw/1405/exam.pdf `
  --pages 2-26 --expected-numbers 1-115 `
  --output data/benchmarks/1405-phase3b1-NEW-RUN
```

Use a **new output directory** for every run. Existing directories are refused. Page selection
is an explicit operator-supplied scope: pages 1 and 27 of this document are the cover and an
unverified key candidate. The engine has no hardcoded exam page positions. Omitting `--pages`
processes every OCR page, which is unsuitable when covers or keys are included.
`--expected-numbers` affects missing/duplicate diagnostics only; it never assigns or repairs
a number, creates a question, or completes options. `--no-crops` keeps source coordinates and
immutable original page-image references without creating PNG previews.

## Intermediate representation

`regions.json` uses `segmentation-regions/1`. Each region contains its page, stable
`pNNNN-{native_id}` identity, unrotated top-left PDF-point bbox, original pixel/point polygons,
recognized text, native OCR order, confidence (nullable), inferred type/direction,
uncertainty flags and source PDF/result/sample paths and SHA-256 checksums. Text is unchanged.
Digit and bidi-control normalization is used only when interpreting labels. The raw OCR,
rendered samples and original PDF are never rewritten. Source checksum, geometry, rotation,
sample checksum and agreement with each page's original result are checked before use.

## Candidate generation

Entry points:

- `konkur.segmentation.regions.load_regions(summary, pdf)` normalizes and checks inputs.
- `konkur.segmentation.engine.segment(ir, selected_pages)` proposes question/option boundaries.
- `konkur.segmentation.evidence.retain_evidence(...)` adds source spans and reference crops.
- `konkur.segmentation.evaluation.coverage(...)` reports machine coverage.
- `konkur.segmentation.evaluation.evaluate(...)` evaluates separately supplied references.

Repeated marginal text is retained with a separate assignment role. Geometry groups same-line
regions, infers prose-column gutters, orders columns by dominant direction, and orders pieces
within each row without reversing characters inside an OCR string. Numeric label syntax,
prose peers and outer indentation provide boundary evidence. Numbers in prose, decimals,
isolated math fragments and diagram cells do not alone establish question starts.

Punctuated starts and weaker unpunctuated starts remain distinguishable. Missing-number
boundary proposals have `number: null`. Options retain their observed positions, label text,
source IDs and multiline continuations. Missing labels are not reconstructed from geometry or
position; duplicate options warn that questions may have merged. Cross-page continuation is
flagged as potentially ambiguous and stops across omitted, blank or failed OCR pages.

Cloze/Reading heading detection retains shared source context separately. It can span pages;
language changes and section boundaries end the context. Identical context strings are
available to associated candidates as unverified drafts. Paragraph semantics, underlining,
emphasis and correct passage grouping are not certified by OCR.

Each candidate has a source-derived ID independent of its observed number, statement,
observed option list, source regions/spans/pages, missing/duplicate positions, warnings,
completeness and confidence signals. Segmentation probability and OCR accuracy are null;
native OCR confidence is descriptive and never proof of correctness. Every candidate remains
`unreviewed`, `ready_for_import: false` and either `content-incomplete` or
`human-review-required`.

`contract_fragment` bridges field names used by `CONTENT_STANDARD.md`: text/options are
HTML-escaped; four options are supplied only when four distinct nonempty observed options
exist. Otherwise `options` is null rather than invented. `number` can also be null.
`answer: []`, `key_status: unresolved`, `explanation: null`, `authored: false` are explicit
pending values, not statements about an official key. This **fragment is not a valid import
record**. Exam metadata, validated notation, true content assets, source completeness and
human corrections must be resolved by a later adapter/reviewer. The external contract and
existing Review Studio APIs remain unchanged.

## Preservation of visuals

`source-crops/` contains PNG **reference evidence**, at most 1200 pixels wide. Crops preserve
the proposed question band including areas with no recognized text; a small margin protects
glyphs at approximate OCR box edges. They can include extra questions or uncertain boundaries.
The exact padded crop box and the unpadded boundary proposal are recorded separately.
Every page's immutable image reference is also retained, including unassigned regions and
excluded pages. Equations, wires, tables and figures remain available even if no OCR label
exists for them. These reference crops never become `images` or `{{img:n}}` content assets.

## Independent evaluation

The real 1405 user has confirmed no verified references are available. Consequently the
real precision, recall, boundary accuracy, option-boundary accuracy and reading-order errors
remain null. Machine coverage and source traceability can still be measured. No number count
establishes readiness. Hand-checked diagnostic examples are not independent ground truth.

`reference.template.json` starts empty and unverified. A reviewer must annotate the original
source independently, exhaustively for selected pages. Example format (illustrative only):

```json
{
  "source_sha256": "SHA256 of the exact PDF",
  "verified": false,
  "independent_of_ocr": false,
  "reviewer": null,
  "verified_at": null,
  "scope": "complete_selected_pages",
  "pages": [2],
  "questions": [
    {
      "number": 1,
      "spans": [{"page": 2, "bbox_points": [40, 300, 550, 330]}],
      "options": [{"position": 1, "spans": [{"page": 2, "bbox_points": [80, 316, 150, 330]}]}]
    }
  ]
}
```

Only after actual independent checking may the reviewer set the verification fields and
provide an attributed, timezone-aware timestamp. `--reference path/to/reference.json` reads
this file **after segmentation** and scores it without changing candidates. Reference input
is never passed into the segmentation function. A new output directory is still required.

Number precision/recall use one-to-one observed-number matches whose source anchor lies in
the reference question. Duplicate numbered detections affect precision; unnumbered proposals
are excluded from its denominator. Missing reference numbers affect recall. Boundary accuracy
requires rectangle-union IoU of at least 0.8 on every source page, including extra/missing
pages, and counts missing reference questions as failures. Option boundary checks include
missing questions/options. Optional `reading_order_region_ids` explicitly records reviewer
approved region order; unannotated reading-order units remain unscored. Matching numbers
alone does not validate boundaries, text, options or visual completeness.

## Checks and limitations

```powershell
.\.venv\Scripts\python.exe -X utf8 -B -m pytest tests/test_segmentation.py -q
.\.venv\Scripts\python.exe -X utf8 -B -m pytest -q
.\.venv\Scripts\ruff.exe check .
.\.venv\Scripts\ruff.exe format --check .
```

Tests use known synthetic layouts, not independently verified real-exam transcriptions.
The heuristics intentionally abstain when OCR loses a label; dense grids, mathematical
statements, nested enumerations, spanning headings, missing punctuation and ambiguous column
continuations remain review cases. A source-traced candidate can merge several real questions
or split one question. The real benchmark report records those limitations and acceptance
status explicitly.
