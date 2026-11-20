"""Evaluate existing candidates by geometry only. Does not run or modify extraction."""

import argparse
import io
import json
import sys
from pathlib import Path

# Allows the existing isolated image-analysis runtime to use the local evaluation module.
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from konkur.segmentation.regions import digest, read  # noqa: E402
from konkur.segmentation.spatial_evaluation import audit_annotations, evaluate_spatial  # noqa: E402


def save(path, value):
    with path.open("x", encoding="utf-8") as stream:
        json.dump(value, stream, ensure_ascii=False, indent=2, allow_nan=False)
        stream.write("\n")


def render_overlays(pdf_path, reference, versions, results, output):
    import pymupdf
    from PIL import Image, ImageDraw, ImageFont

    target = output / "overlays"
    target.mkdir()
    font = ImageFont.truetype("C:/Windows/Fonts/arial.ttf", 18)
    small = ImageFont.truetype("C:/Windows/Fonts/arial.ttf", 14)
    pages = sorted({s["page"] for q in reference["questions"] for s in q["spans"]})
    files = []
    with pymupdf.open(pdf_path) as doc:
        for number in pages:
            page = doc[number - 1]
            pix = page.get_pixmap(dpi=144, alpha=False)
            original = Image.open(io.BytesIO(pix.tobytes("png"))).convert("RGB")

            def pixels(box, rotation=page.rotation_matrix):
                rect = pymupdf.Rect(box) * rotation
                return [int(round(v * 2)) for v in rect]

            for version, result in versions.items():
                image = original.copy()
                draw = ImageDraw.Draw(image)
                color = "#1353b5" if version == "baseline" else "#087345"
                ignored = set(results[version]["out_of_scope_candidate_ids"])
                for c in result["candidates"]:
                    for span in c["source_spans"]:
                        if span["page"] == number:
                            b = pixels(span["bbox_points"])
                            col = "#a0a0a0" if c["id"] in ignored else color
                            draw.rectangle(b, outline=col, width=3)
                            draw.text(
                                (b[0] + 4, b[1] + 3),
                                c["id"].replace("candidate-", "C:"),
                                fill=col,
                                font=small,
                                stroke_width=1,
                                stroke_fill="white",
                            )
                    for o in c["options"]:
                        for span in o.get("source_spans", []):
                            if span["page"] == number:
                                draw.rectangle(pixels(span["bbox_points"]), outline=color, width=1)
                for q in reference["questions"]:
                    for span in q["spans"]:
                        if span["page"] == number:
                            b = pixels(span["bbox_points"])
                            draw.rectangle(b, outline="#c01e2b", width=4)
                            draw.text(
                                (b[0] + 5, max(0, b[1] - 22)),
                                f"A:{q['number']}",
                                fill="#a20b18",
                                font=font,
                                stroke_width=2,
                                stroke_fill="white",
                            )
                    for option in q.get("options", []):
                        for span in option.get("spans", []):
                            if span["page"] == number:
                                b = pixels(span["bbox_points"])
                                draw.rectangle(b, outline="#c01e2b", width=2)
                                draw.text(
                                    (b[0] + 2, b[1] + 2),
                                    f"A{q['number']}.O{option['position']}",
                                    fill="#a20b18",
                                    font=small,
                                    stroke_width=1,
                                    stroke_fill="white",
                                )
                path = target / f"page-{number:02d}-{version}.png"
                image.save(path)
                files.append(
                    {
                        "page": number,
                        "version": version,
                        "path": str(path.relative_to(output)),
                        "sha256": digest(path),
                        "dpi": 144,
                        "pixel_scale": 2,
                        "annotation_ids_are_not_printed_numbers": True,
                    }
                )
                # Focused overlays retain the full page width, exposing over-wide candidate bands.
                for row_index, q in enumerate(reference["questions"]):
                    for span_index, span in enumerate(q["spans"]):
                        if span["page"] != number:
                            continue
                        b = pixels(span["bbox_points"])
                        clip = (0, max(0, b[1] - 24), image.width, min(image.height, b[3] + 24))
                        path = (
                            target
                            / f"annotation-row-{row_index + 1:02d}-span-{span_index}-{version}.png"
                        )
                        image.crop(clip).save(path)
    save(output / "overlay-manifest.json", files)
    panels = []
    for number in pages:
        panels.append(
            f"<h2>Source page {number}</h2><div class='pair'>"
            + "".join(
                f"<section><h3>{version}</h3><a href='overlays/page-{number:02d}-{version}.png'>"
                f"<img src='overlays/page-{number:02d}-{version}.png' "
                "alt='Source annotations and candidate boxes'></a></section>"
                for version in versions
            )
            + "</div>"
        )
    with (output / "overlays.html").open("x", encoding="utf-8") as stream:
        stream.write(
            "<!doctype html><html lang='en'><meta charset='utf-8'>"
            "<title>Spatial annotation evaluation</title><style>"
            "body{font:16px system-ui;margin:24px}.pair{display:flex;gap:20px}"
            "section{flex:1;min-width:0}img{width:100%}@media(max-width:700px){.pair{display:block}}"
            "</style><h1>Source annotations versus existing segmentation</h1>"
            "<p>Red: user annotations. Blue: baseline. Green: improved. Gray: outside scope. "
            "A labels are the user's sequential annotation IDs, never printed question numbers. "
            "Thin boxes are options. No source PDF or annotation was modified.</p>"
            + "".join(panels)
            + "</html>"
        )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--annotations", type=Path, required=True)
    parser.add_argument("--attestation", type=Path)
    parser.add_argument("--baseline", type=Path, required=True)
    parser.add_argument("--improved", type=Path)
    parser.add_argument("--pdf", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--no-overlays", action="store_true")
    args = parser.parse_args()
    output = args.output.resolve()
    if output.exists():
        parser.error("Use a new output directory; existing artifacts are never overwritten")
    reference = read(args.annotations)
    attestation = read(args.attestation) if args.attestation else None
    import pymupdf

    with pymupdf.open(args.pdf) as doc:
        bounds = {i + 1: list(p.rect * p.derotation_matrix) for i, p in enumerate(doc)}
    source_sha = digest(args.pdf)
    audit = audit_annotations(reference, bounds, source_sha, digest(args.annotations), attestation)
    versions = {"baseline": read(args.baseline)}
    if args.improved:
        versions["improved"] = read(args.improved)
    if any(v["source"]["sha256"] != source_sha for v in versions.values()):
        raise ValueError("Candidate/PDF source mismatch")
    output.mkdir(parents=True, exist_ok=False)
    results = {name: evaluate_spatial(data, audit) for name, data in versions.items()}
    save(output / "annotation-audit.json", audit)
    for name, result in results.items():
        save(output / f"{name}-evaluation.json", result)
    metrics = {
        key: {name: result["metrics"][key] for name, result in results.items()}
        for key in results["baseline"]["metrics"]
    }
    save(
        output / "comparison.json",
        {
            "source_sha256": source_sha,
            "annotation_ids_unchanged": [q["number"] for q in reference["questions"]],
            "matching_uses_question_number_equality": False,
            "metrics": metrics,
            "counts": {name: result["counts"] for name, result in results.items()},
            "verification_basis": audit["verification_basis"],
            "scope": audit["evaluation_scope"],
        },
    )
    matched = [
        {
            "annotation_id": q["number"],
            **{
                name: next(
                    (d for d in r["question_diagnostics"] if d["annotation_id"] == q["number"]),
                    None,
                )
                for name, r in results.items()
            },
        }
        for q in reference["questions"]
    ]
    save(output / "per-question-matches.json", matched)
    ambiguous = {}
    for name, result in results.items():
        merges = {m["candidate_id"] for m in result["potential_merges"]}
        ambiguous[name] = [
            d
            for d in result["question_diagnostics"]
            if d["status"] == "ambiguous"
            or d["potential_split_candidate_ids"]
            or d["status"] != "matched"
            and any(c["candidate_id"] in merges for c in d["overlapping_candidates"])
        ]
    save(output / "ambiguous-and-merged-cases.json", ambiguous)
    if not args.no_overlays:
        render_overlays(args.pdf, reference, versions, results, output)
    labels = {
        "question_detection_precision_scoped": "Question detection precision (annotated ROI scope)",
        "question_detection_recall_annotated": "Question detection recall (annotated questions)",
        "strict_question_boundary_accuracy": "Strict question boundary accuracy (IoU>=0.8)",
        "option_detection_precision_scoped": "Option detection precision (annotated ROI scope)",
        "option_detection_recall_annotated": "Option detection recall",
        "strict_option_boundary_accuracy": "Strict option boundary accuracy (IoU>=0.8)",
        "option_parent_association_given_question_and_option_detected": "Conditional parent match",
        "end_to_end_correct_parent_and_position": "End-to-end correct parent and option position",
    }

    def pct(n):
        return "UNAVAILABLE" if n is None else f"{n:.2%}"

    rows = "\n".join(
        "| " + labels[key] + " | " + " | ".join(pct(values[name]) for name in versions) + " |"
        for key, values in metrics.items()
        if key in labels
    )
    with (output / "report.md").open("x", encoding="utf-8") as stream:
        stream.write(
            "# Spatial evaluation of existing user annotations\n\n"
            "Annotation identifiers are opaque. No printed-number equality or renumbering is used. "
            "The original draft JSON is preserved; explicit user verification is separate.\n\n"
            f"Review basis: {audit['verification_basis']}. "
            f"Valid annotated questions: {len(audit['valid_questions'])}. "
            f"Options: {sum(len(q['options']) for q in audit['valid_questions'])}.\n\n"
            "Scope: annotated question interiors. Declared pages are not assumed fully annotated. "
            "Predictions outside that scope are unassessed. IoU includes over-wide margins, "
            "merged content and any extra pages. Ambiguous matches remain separate.\n\n"
            "| Metric | "
            + " | ".join(versions)
            + " |\n|---|"
            + "---|" * len(versions)
            + "\n"
            + rows
            + "\n\n"
            "Detection requires IoU>=0.5; strict boundaries require minimum per-page IoU>=0.8. "
            "Conditional association excludes undetected questions/options. End-to-end accuracy "
            "retains all annotated options. These are geometric measures, not text accuracy.\n\n"
            "See annotation-audit.json for missing fields and border warnings; "
            "per-question-matches.json for original IDs, overlaps and decisions. "
            "[Visual comparison](overlays.html). Extraction and canonical records are unchanged.\n"
        )
    inputs = [args.annotations, args.baseline, args.pdf] + (
        [args.improved] if args.improved else []
    )
    if args.attestation:
        inputs.append(args.attestation)
    save(
        output / "run.json",
        {
            "argv": sys.orig_argv,
            "cwd": str(Path.cwd()),
            "input_hashes": {str(p.resolve()): digest(p) for p in inputs},
            "evaluator_sha256": digest(ROOT / "src/konkur/segmentation/spatial_evaluation.py"),
            "script_sha256": digest(Path(__file__)),
            "extraction_performed": False,
        },
    )
    save(
        output / "SHA256SUMS.json",
        {
            str(p.relative_to(output)).replace("\\", "/"): digest(p)
            for p in sorted(output.rglob("*"))
            if p.is_file()
        },
    )
    print(
        json.dumps(
            {
                "status": "evaluated",
                "output": str(output),
                "counts": {name: r["counts"] for name, r in results.items()},
                "metrics": metrics,
            }
        )
    )


if __name__ == "__main__":
    main()
