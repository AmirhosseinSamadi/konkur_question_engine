"""Small synthetic PDF; contains no historical exam material or accuracy claims."""

import argparse
from pathlib import Path

import pymupdf


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=Path("examples/sample.pdf"))
    args = parser.parse_args()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with pymupdf.open() as document:
        document.set_metadata({"title": "Synthetic Konkur ingestion sample", "author": "Konkur"})
        for number in (1, 2):
            page = document.new_page(width=400, height=500)
            page.insert_text((30, 60), f"SYNTHETIC SAMPLE PAGE {number}. Not an official exam.")
            page.insert_text((30, 90), "Only PDF inspection is implemented in Phase 1.")
            if number == 2:
                page.set_rotation(90)
        page = document.new_page(width=400, height=500)
        pixmap = pymupdf.Pixmap(pymupdf.csRGB, pymupdf.IRect(0, 0, 32, 32), False)
        pixmap.clear_with(180)
        page.insert_image(pymupdf.Rect(30, 30, 370, 470), stream=pixmap.tobytes("png"))
        document.save(args.output)
    print(f"Created synthetic sample: {args.output.resolve()}")


if __name__ == "__main__":
    main()
