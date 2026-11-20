import html
import os
from pathlib import Path

from ocr_eval.common import read_json


def generate_report(summaries, output):
    output = Path(output).resolve()
    output.mkdir(parents=True, exist_ok=False)
    summaries = [read_json(path) for path in summaries]
    if len({s["manifest"]["source"]["sha256"] for s in summaries}) != 1:
        raise ValueError("cannot compare results from different source PDFs")

    def relative(path):
        return Path(os.path.relpath(path, output)).as_posix()

    rows, panels = [], {}
    for summary in summaries:
        for result in summary["results"]:
            resource = result["resources"]
            sample = result["sample"]
            conf = [r["confidence"] for r in result["regions"] if r["confidence"] is not None]
            rows.append(
                f"| {summary['engine']} | {sample['page_number']} | {sample['dpi']} | "
                f"{result['status']} | {len(result['regions'])} | "
                f"{len(result.get('text', ''))} | {resource['process_wall_seconds']:.2f} | "
                f"{resource['peak_process_tree_rss_bytes'] / 1024**2:.1f} | "
                f"{sum(conf) / len(conf):.4f}"
                if conf
                else f"| {summary['engine']} | {sample['page_number']} | {sample['dpi']} | "
                f"{result['status']} | {len(result['regions'])} | "
                f"{len(result.get('text', ''))} | {resource['process_wall_seconds']:.2f} | "
                f"{resource['peak_process_tree_rss_bytes'] / 1024**2:.1f} | unavailable"
            )
            rows[-1] += " |"
            directory = Path(result["output_directory"])
            overlay = directory / "overlay.png"
            texts = "\n".join(
                f"[{r['reading_order']}] ({r['confidence']}) {r['text']}" for r in result["regions"]
            )
            if result["status"] != "completed":
                texts = str(result.get("error"))
            picture = overlay if overlay.exists() else Path(sample["image_path"])
            panels.setdefault(sample["page_number"], []).append(
                f"<section><h3>{html.escape(summary['engine'])}: page {sample['page_number']}, "
                f"{sample['dpi']} DPI ({result['status']})</h3>"
                f"<a href='{html.escape(relative(directory / 'result.json'))}'>Raw result</a>"
                f"<img loading='lazy' src='{html.escape(relative(picture))}' "
                "alt='OCR region overlay'>"
                f"<pre dir='auto'>{html.escape(texts)}</pre></section>"
            )
    markdown = (
        """# Phase 2A OCR comparison (diagnostic benchmark)

No independently verified ground truth was supplied. **CER/WER, mathematical fidelity, and
answer-cell accuracy are NOT SCORED.** Text counts and confidence are not correctness scores.
All OCR text is unverified; no official answers were asserted or canonical records changed.

Five pages were chosen before OCR: 3 (English), 6 (Persian mathematics), 15 (Persian technical
prose), 20 (circuits/formula labels), 27 (unverified key table). Samples preserve PDF/page/hash
references and pixel-to-unrotated-point transforms. The source PDF is unchanged.

| Engine | Page | DPI | Status | Regions | Text chars | Wall s | Peak RSS MiB | Confidence* |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
"""
        + "\n".join(rows)
        + "\n"
    )
    markdown += """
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
"""
    with (output / "comparison.md").open("x", encoding="utf-8") as target:
        target.write(markdown)
    page = """<!doctype html><html lang="en"><meta charset="utf-8">
<title>Konkur OCR diagnostic comparison</title><style>
body{font:16px system-ui;margin:24px;background:#f5f6f8;color:#151922}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(420px,1fr));gap:20px}
section{background:white;border:1px solid #ccd2dc;border-radius:8px;padding:16px;overflow:auto}
img{width:100%;height:600px;object-fit:contain;background:#eee}
pre{white-space:pre-wrap;max-height:600px;overflow:auto;font-size:16px;unicode-bidi:plaintext}
.notice{padding:16px;background:#fff1ca;border:1px solid #dcbb65;margin-bottom:20px}
</style><h1>Phase 2A: OCR output comparison</h1>
<div class="notice">Unverified diagnostic output. No ground truth: no accuracy scores.
Confidence is not correctness. Answer keys remain unverified.</div>"""
    with (output / "comparison.html").open("x", encoding="utf-8") as target:
        target.write(
            page
            + "".join(
                f"<h2>PDF page {number}</h2><div class='grid'>" + "".join(items) + "</div>"
                for number, items in sorted(panels.items())
            )
            + "</html>"
        )
    print(output / "comparison.md")
