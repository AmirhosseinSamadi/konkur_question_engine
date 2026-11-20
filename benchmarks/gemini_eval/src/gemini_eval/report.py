"""Static, offline comparison. Untrusted OCR/model text is ALWAYS HTML escaped."""

import html
import json
import shutil
from pathlib import Path

from gemini_eval.core import digest, read, save


def escaped(value):
    return html.escape(
        value
        if isinstance(value, str)
        else json.dumps(
            value,
            ensure_ascii=False,
            indent=2,
            allow_nan=False,
        )
    )


def pre(value):
    return '<pre dir="auto">' + escaped(value) + "</pre>"


def compare(output, manifest_path, results, summary):
    prior = Path(manifest_path).parent
    images = output / "source-images"
    images.mkdir()
    baseline = output / "baselines"
    baseline.mkdir()
    sections = []
    index = []
    for result in results:
        sample = result["source"]["sample"]
        number = sample["requested_printed_number"]
        image = images / (sample["id"] + ".png")
        shutil.copyfile(sample["image_path"], image)
        if digest(image) != sample["image_sha256"]:
            raise ValueError("source copy hash mismatch")
        panels = [
            f'<div class="panel"><h3>Original source · p{sample["page_number"]}</h3>'
            f'<a href="source-images/{image.name}"><img alt="Original Q{number} locator" '
            f'src="source-images/{image.name}"></a>'
            + pre(
                {
                    "sha256": sample["image_sha256"],
                    "source_bbox_points": sample["source_bbox_points"],
                    "dpi": sample["dpi"],
                }
            )
            + "</div>"
        ]
        case = {"question": number, "image_sha256": sample["image_sha256"], "baselines": {}}
        for engine, folder, structured in (
            ("PaddleOCR", "paddle-crop-control", "A_crop_control"),
            ("MinerU", "mineru-basic", "B_MinerU_Basic_scientific_OCR"),
        ):
            raw_path = prior / folder / sample["id"] / "result.json"
            structured_path = prior / "structured-v2" / structured / f"q{number:03d}.json"
            raw = read(raw_path)
            if raw["sample"]["image_sha256"] != sample["image_sha256"]:
                raise ValueError("comparison baseline uses a different image")
            record = read(structured_path)
            save(baseline / f"q{number:03d}-{engine}.json", raw)
            save(baseline / f"q{number:03d}-{engine}-structured.json", record)
            case["baselines"][engine] = {
                "path": str(raw_path),
                "sha256": digest(raw_path),
                "structured_path": str(structured_path),
                "structured_sha256": digest(structured_path),
                "status": raw.get("status"),
                "text_characters": len(raw.get("text", "")),
                "math_regions": len(record.get("math", [])),
                "tables": len(record.get("tables", [])),
                "figures": len(record.get("figures", [])),
                "accuracy_verified": False,
            }
            assets = []
            for figure in record.get("figures", []):
                path = (prior / figure["path"]).resolve()
                if not path.is_relative_to(prior.resolve()) or digest(path) != figure["sha256"]:
                    raise ValueError("invalid baseline figure path/checksum")
                target = baseline / path.name
                if not target.exists():
                    shutil.copyfile(path, target)
                assets.append(
                    f'<img alt="Unverified {engine} figure crop" '
                    f'src="baselines/{html.escape(target.name, quote=True)}">'
                )
            panels.append(
                '<div class="panel"><h3>'
                + engine
                + "</h3>"
                + "<p>Actual Phase 3D.1 output · unverified</p>"
                + pre(raw.get("text", ""))
                + "".join(assets)
                + "<details><summary>Math / tables / warnings</summary>"
                + pre({k: record.get(k) for k in ("math", "tables", "warnings")})
                + "</details></div>"
            )
        gemini = (
            '<div class="panel gemini"><h3>Gemini</h3><p class="status">'
            + escaped(result["status"])
            + "</p>"
        )
        if result["transcription"] is None:
            gemini += "<p>No Gemini extraction exists for this case. No quality claim or score.</p>"
        else:
            gemini += pre(result["transcription"])
            if result.get("overlay"):
                gemini += f'<img alt="Unverified Gemini regions" src="{result["overlay"]}">'
            for region in result["transcription"]["regions"]:
                if region.get("asset"):
                    gemini += (
                        '<img alt="Actual source figure crop" src="'
                        + region["asset"]["path"]
                        + '">'
                    )
        gemini += pre({k: result.get(k) for k in ("warnings", "usage", "wall_seconds")}) + "</div>"
        panels.append(gemini)
        sections.append(
            f'<section id="q{number}"><h2>Q{number}</h2><div class="grid">'
            + "".join(panels)
            + "</div></section>"
        )
        case["gemini_status"] = result["status"]
        index.append(case)
    save(output / "comparison-index.json", index)
    body = """<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; img-src 'self';
style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'">
<title>Phase 3D.2A · Gemini vision benchmark</title>
<style>body{font:16px system-ui;margin:24px;color:#182434;background:#f4f6f9}
h1{margin-bottom:8px}h2{scroll-margin-top:12px}.notice,.panel{background:white;padding:16px;
border:1px solid #d7dfea;border-radius:10px}.grid{display:grid;
grid-template-columns:repeat(4,minmax(0,1fr));
gap:12px}.panel{min-width:0}.panel img{width:100%;height:auto;object-fit:contain}
pre{white-space:pre-wrap;overflow-wrap:anywhere;font:14px/1.8 Consolas,monospace;
unicode-bidi:plaintext}.status{font-weight:700;color:#8c350b}details{border-top:1px solid #ddd}
section{margin:28px 0}.gemini{border-color:#d59e60}a{color:#1657a0}
@media(max-width:1100px){.grid{grid-template-columns:repeat(2,minmax(0,1fr))}}
@media(max-width:650px){body{margin:12px}.grid{grid-template-columns:1fr}}</style>
<h1>Scientific-question extraction · controlled Gemini benchmark</h1>
<div class="notice"><strong>Diagnostic comparison, not verified academic content.</strong>
<p>No independently verified transcriptions are available. CER, WER, mathematical correctness,
table accuracy, figure completeness and invented-content assessments are NOT SCORED.
Raw LaTeX and table markup are displayed as escaped text for inspection, never executed.</p>
<p>Q37's unchanged locator includes Q38. Q55's plot touches the locator edge.
Baseline issues are inherited from Phase 3D.1, not Gemini observations.</p>"""
    body += (
        pre(summary)
        + "</div><nav>"
        + " · ".join(
            f'<a href="#q{r["requested_printed_number"]}">Q{r["requested_printed_number"]}</a>'
            for r in results
        )
        + "</nav>"
        + "".join(sections)
        + "</html>"
    )
    (output / "comparison.html").write_text(body, encoding="utf-8")
