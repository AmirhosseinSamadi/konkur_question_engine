# Independent segmentation reference annotation

Three attributed, effective content approvals exist for 1404 questions 26, 27 and 28. They
are exported separately as evaluation-only content references. They are not reviewed
question/option bounding boxes, do not cover an exhaustive representative page set, and
cannot provide 1405 segmentation accuracy. Records with machine/assistant independence
disclaimers were excluded even when their stored status said `verified`.

No verified 1405 geometric reference was found. The following workspaces are **unverified**:

- [1405 blind source annotation](../data/benchmarks/1405-phase3b2-20261111/annotation-1405-final/index.html):
  original pages 2, 3, 6, 11, 12, 16, 20, 23, 26. English and Persian, RTL/LTR,
  horizontal/two-column options, formulas, diagrams, a state table, multiline options,
  code and a cross-page continuation are represented. These pages are a representative
  development sample, not a randomly sampled or held-out accuracy set.
- [1404 source annotation](../data/benchmarks/1405-phase3b2-20261111/annotation-1404/index.html):
  original pages 6 and 7, which contain the three attributed content approvals. Complete
  page annotation also requires checking the other questions on those pages.

These pages contain multiple-column options and figure layouts. No independently verified
real two-column **question** layout is currently available. Synthetic regressions cover
that capability; a separately reviewed real example is still needed.

The tool shows original page pixels only. It deliberately does not show predictions,
approved text, guessed numbers, option assignments or suggested rectangles.

1. Open the local `index.html` link in a browser. Choose a page and enter the printed
   question number yourself. Select **Whole question** and draw its complete boundary.
2. Select each option position and draw its region. Include all lines and genuine figures.
   Add additional spans for continuations on another selected page. Coordinates are
   exported in unrotated, top-left PDF points; pixel-to-point transforms are preserved.
3. Check every question on every declared page. Include partially visible continuations,
   adding adjacent source pages when needed. Do not silently omit difficult questions.
   If content is unreadable, leave the export unverified and describe it in Notes.
4. Use Undo to redraw a span. Prepare/download an unverified draft during work. Resume
   that draft later with **Resume saved draft**; importing clears verification assertions.
5. Only after independent source checking, enter your reviewer identity and explicitly
   confirm independence and exhaustive page coverage. The tool refuses verification if
   any page is unrepresented, question/option spans are missing, or options lie outside
   their question. These guards cannot themselves prove exhaustive or correct annotation.
6. Save a new attributed reference file. Keep development annotations and a separate,
   independently reviewed held-out sample distinct. No canonical question is approved by
   this workflow. No answer values are extracted or verified.

No generated template has verified fields set, transcriptions filled or questions guessed.
The browser-test draft under `browser/TEST_ONLY-*` is an automated UI fixture, never a
ground-truth reference. An attributed content approval alone must never be converted into
`boundary_verified:true` or synthetic option rectangles.

Generate a new blind workspace with source checksums and samples, using a fresh directory:

```powershell
cd "D:\Test Engine"
.\.venv\Scripts\python.exe -X utf8 -B -m konkur.segmentation.annotate `
  --regions data/benchmarks/1405-phase3b2-20261111/baseline/regions.json `
  --pages 2,3,6,11,12,16,20,23,26 `
  --output data/benchmarks/1405-annotation-NEW
```

When a genuinely independently checked reference exists, evaluate the same fixed inputs:

```powershell
.\.venv\Scripts\python.exe -X utf8 -B -m konkur.segmentation `
  --summary data/benchmarks/1405-phase3a-20261110/attempt-02/paddle-300/summary.json `
  --pdf data/raw/1405/exam.pdf --pages 2-26 --expected-numbers 1-115 `
  --reference path/to/independent-reference.json `
  --output data/benchmarks/1405-scored-NEW
```

References are read after segmentation and never passed to the extractor. Evaluation is
restricted to declared, exhaustively annotated pages and checks the exact PDF checksum,
reviewer attribution, boolean verification fields and timestamp. Question-number detection
requires a one-to-one number match with its source anchor inside the reference question.
Boundary accuracy requires minimum per-page rectangle-union IoU ≥ 0.8; missing questions
fail. Option association uses the same spatial threshold plus the correct question and
option position, and includes missing options in its denominator. Reading-order errors
require explicit reviewer-supplied `reading_order_region_ids`; otherwise they stay null.
These measures do not validate OCR transcription, mathematical meaning or official answers.
