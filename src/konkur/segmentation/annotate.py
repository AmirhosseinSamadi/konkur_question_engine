"""Prepare a blind, source-only boundary annotation workspace; no predictions are copied."""

import argparse
import json
import shutil
from pathlib import Path

import pymupdf

from konkur.segmentation.__main__ import save, selection
from konkur.segmentation.regions import digest, read


def prepare(ir_path, output, pages):
    ir = read(ir_path)
    pdf_path = Path(ir["source"]["pdf"])
    if digest(pdf_path) != ir["source"]["sha256"]:
        raise ValueError("PDF checksum changed")
    known = {p["number"]: p for p in ir["pages"]}
    if not set(pages) <= set(known):
        raise ValueError("Annotation page has no source sample")
    output = Path(output).resolve()
    output.mkdir(parents=True, exist_ok=False)
    (output / "pages").mkdir()
    samples = []
    with pymupdf.open(pdf_path) as pdf:
        for number in pages:
            page = known[number]
            source = Path(page["sample_image"])
            if digest(source) != page["sample_sha256"]:
                raise ValueError("Sample image checksum changed")
            target = output / "pages" / f"p{number:04d}.png"
            shutil.copyfile(source, target)
            pix = pymupdf.Pixmap(source)
            doc_page = pdf[number - 1]
            matrix = (
                pymupdf.Matrix(doc_page.rect.width / pix.width, doc_page.rect.height / pix.height)
                * doc_page.derotation_matrix
            )
            samples.append(
                {
                    "page": number,
                    "image": f"pages/p{number:04d}.png",
                    "image_sha256": digest(target),
                    "width": pix.width,
                    "height": pix.height,
                    "pixel_to_points": list(matrix),
                    "rotation": doc_page.rotation,
                }
            )
    reference = {
        "schema_version": "segmentation-reference/1",
        "source_sha256": ir["source"]["sha256"],
        "verified": False,
        "independent_of_ocr": False,
        "reviewer": None,
        "verified_at": None,
        "scope": "complete_selected_pages",
        "pages": pages,
        "questions": [],
        "notes": "Blind source annotation; draft until independently reviewed.",
    }
    save(output / "reference.draft.json", reference)
    save(
        output / "source-manifest.json",
        {"source": ir["source"], "pages": samples, "predictions_included": False},
    )
    template = Path(__file__).with_name("annotation.html").read_text(encoding="utf-8")
    payload = json.dumps({"reference": reference, "pages": samples}, ensure_ascii=False).replace(
        "<", "\\u003c"
    )
    with (output / "index.html").open("x", encoding="utf-8") as stream:
        stream.write(template.replace("__SOURCE_DATA__", payload))
    return output / "index.html"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--regions", type=Path, required=True)
    parser.add_argument("--pages", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    print(prepare(args.regions, args.output, selection(args.pages)))


if __name__ == "__main__":
    main()
