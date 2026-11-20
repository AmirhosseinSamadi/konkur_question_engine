# Phase 3D.2G — calibration pending human labels

**READY FOR REVIEW; calibration metrics NOT AVAILABLE.** No human label is prefilled or
silently inferred from previous assistant observations. Zero new API calls; no gate rerun,
gate tuning, production integration, automatic correction or source overwrite.

The existing frozen 30 extraction outputs and 73 warnings are reused. A purposive sample
contains **18 warning cases across all 11 active rules**, plus **10 unflagged field cases**,
covering **all nine benchmark questions**. The original PNG images and linked extracted
figure assets are copied byte-for-byte, checked against their recorded SHA256 hashes.
All original record text, source image paths, PDF hashes, page coordinates and unverified
localization qualifications remain available. No proposed correction is treated as truth.

Open **index.html** locally in Chrome or Edge. Read **REVIEW_INSTRUCTIONS.md**, inspect
source and field, record verdict/impact/evidence and explicitly verify each reviewed label.
Download the time-stamped labels JSON; use file import to resume. Original data and the
empty template are not changed. Browser storage is convenience only. The interface blocks
network connections through its content security policy and contains no API client.

## What can be calculated after valid human labels are returned

- **Reviewed warning precision** = verified confirmed-warning errors / (verified confirmed
  errors + verified false alarms), on the reviewed warning sample only. Unreviewed,
  unverified and uncertain labels are excluded and their counts must be reported.
- Per-rule reviewed numerator/denominator and confirmed substantive/critical yield.
  Small, purposive category samples require counts alongside any percentage; no ranking
  from severity/count alone. One or two examples cannot establish reliable population precision.
- Distinct confirmed critical errors detected and missed, deduplicated by human `error_id`.
  Repeated warnings on the same issue are not independent errors. Conflicting labels with
  the same issue ID require adjudication before counting. A missed-error label requires
  review of all 73 warnings, not merely absence of a field-level warning.
- False-positive examples and rationale; distinguish a wrong scientific reading from
  harmless formatting, adapter-mapping issues and unsupported-profile warnings.
- Retry-relevant categories based on confirmed substantive, source-localized errors that
  cannot be recovered from existing artifacts offline. This is potential usefulness,
  not proof that an API retry will correct an error.

**Do not calculate full-dataset precision or recall.** The selection intentionally balances
rules and includes diagnostic unflagged controls; it is not a probability sample. Even
control-sample missed-error counts do not establish exhaustive recall. There are no verified
transcriptions for CER/WER, scientific accuracy or a complete error inventory here.

Current metrics: reviewed warning precision **null**; detected/missed critical errors
**null**; confirmed false positives **null**; empirical retry-category ranking **pending**.
Zero verified labels is not zero errors, and no-warning is not proof of correctness.

## Error types that currently remain undetectable or incompletely covered

- Plausible valid symbols used incorrectly, such as circle versus zero, without aligned
  trustworthy source transcription; this report does not decide the correct symbol.
- The same wrong symbol, omission, exponent or option text shared by all compared engines.
- Incorrect nonempty table cells, swapped labels, omitted table cells within a rectangular shape.
- Cropped/missing diagram strokes, incorrect figure meaning, or wrong asset placement despite
  file existence/hash passing. Text descriptions do not replace a source figure.
- Wrong associations/order when existing alignment hints agree incorrectly; some bad boxes
  escape geometry thresholds. Source provenance does not prove field localization accuracy.
- Dissimilar formulas, ambiguous repeated definitions and OCR text left unmapped.
- Scientific mistakes in otherwise valid syntax or mathematically different yet syntactically
  plausible expressions. Equivalent expressions can conversely produce false alarms.

Recommended actions and bounded future retry prerequisites are in **RETRY_CRITERIA.md**.
They are provisional; no retry has been run or scheduled. Stop here until human labels exist.
