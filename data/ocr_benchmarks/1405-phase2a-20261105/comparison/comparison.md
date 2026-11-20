# Phase 2A OCR comparison (diagnostic benchmark)

No independently verified ground truth was supplied. **CER/WER, mathematical fidelity, and
answer-cell accuracy are NOT SCORED.** Text counts and confidence are not correctness scores.
All OCR text is unverified; no official answers were asserted or canonical records changed.

Five pages were chosen before OCR: 3 (English), 6 (Persian mathematics), 15 (Persian technical
prose), 20 (circuits/formula labels), 27 (unverified key table). Samples preserve PDF/page/hash
references and pixel-to-unrotated-point transforms. The source PDF is unchanged.

| Engine | Page | DPI | Status | Regions | Text chars | Wall s | Peak RSS MiB | Confidence* |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| paddle | 3 | 300 | completed | 60 | 2833 | 37.56 | 811.9 | 0.9760 |
| paddle | 6 | 300 | completed | 62 | 470 | 15.01 | 485.7 | 0.7098 |
| paddle | 15 | 300 | completed | 45 | 1455 | 18.02 | 496.9 | 0.8731 |
| paddle | 20 | 300 | completed | 67 | 1159 | 19.30 | 484.9 | 0.8105 |
| paddle | 27 | 300 | completed | 235 | 662 | 32.93 | 976.0 | 0.7605 |
| paddle | 3 | 150 | completed | 60 | 2833 | 29.65 | 784.2 | 0.9766 |
| paddle | 6 | 150 | completed | 61 | 473 | 16.61 | 723.5 | 0.7203 |
| paddle | 15 | 150 | completed | 45 | 1439 | 18.90 | 781.1 | 0.8677 |
| paddle | 20 | 150 | completed | 63 | 1144 | 16.54 | 776.6 | 0.8325 |
| paddle | 27 | 150 | completed | 228 | 640 | 33.84 | 451.4 | 0.7463 |
| mineru | 3 | 300 | completed | 17 | 2828 | 11.39 | 1075.4 | unavailable |
| mineru | 6 | 300 | completed | 18 | 12980 | 67.51 | 2978.9 | unavailable |
| mineru | 15 | 300 | completed | 7 | 16579 | 42.62 | 2072.8 | unavailable |
| mineru | 20 | 300 | completed | 19 | 5430 | 79.00 | 2509.3 | unavailable |
| mineru | 27 | 300 | completed | 1 | 3733 | 42.44 | 1024.3 | unavailable |

## Measurement and interpretation

*Confidence is not accuracy. Missing confidence is not assigned a fabricated score.

Each page runs in a fresh subprocess; wall time and peak RSS include interpreter/model
initialization and any first-use downloads. Worker JSON separates inference and initialization
where the engine exposes the boundary. Resource logs contain sampled process-tree CPU/RSS and
device-wide GPU samples; shared GPU samples cannot be attributed to this process. Execution
device is explicitly CPU. Sampling may miss short peaks. Pages are sequential within each
engine run, but engine runs overlapped on the host. These are diagnostic one-shot measurements,
not controlled inter-engine speed comparisons, warmed throughput statistics, or accuracy rankings.

Native output is preserved alongside a normalized region representation. Region reading order
is the engine's sequence, not independently validated Persian reading order. Coordinates refer
to the exact rendered sample and map to unrotated PDF points. Null confidence means unavailable.
No textual correction, digit folding, or guessing of ambiguous cells occurs. Inspect the raw
JSON rather than inferring correctness from visually plausible overlays.

The scoring CLI accepts only explicitly verified, reviewer-attributed reference regions with
timezone-aware verification timestamps and matching source checksum. Text CER uses NFC and
CRLF-to-LF normalization only; WER uses whitespace tokenization. Mathematical expression
fidelity and answer-cell fidelity are separate exact-transcription metrics, with only explicitly
annotated alternatives permitted. Their scoring does not verify an official answer key.

See `comparison.html` for side-by-side images and uncorrected text. Missing/failed engine runs
are recorded as failures, not empty successful OCR. Fill a copy of the ground-truth template
independently and rescore without modifying these native outputs.
