"""Serve the integrated local application."""

import argparse
import re
from dataclasses import replace
from pathlib import Path

import uvicorn

from konkur.processing.app import ROOT, create_app
from konkur.processing.pipeline import default_config
from konkur.review.source import load


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workspace", type=Path, default=ROOT / "data/konkur-studio")
    parser.add_argument("--port", type=int, default=8877)
    parser.add_argument("--ocr-summary", type=Path, action="append", default=[])
    parser.add_argument(
        "--vision-image-sha256",
        action="append",
        default=[],
        metavar="SHA256",
        help="Restrict optional vision generation to these exact source crops (repeatable)",
    )
    args = parser.parse_args()
    caches = {}
    for path in args.ocr_summary:
        data = load(path)
        caches[data["manifest"]["source"]["sha256"]] = path.resolve()
    if any(not re.fullmatch(r"[a-fA-F0-9]{64}", value) for value in args.vision_image_sha256):
        parser.error("Each vision image selector must be a SHA-256 digest")
    config = replace(
        default_config(caches),
        vision_images=frozenset(value.lower() for value in args.vision_image_sha256),
    )
    app = create_app(args.workspace, config)
    print(f"Konkur Question Engine: http://127.0.0.1:{args.port}", flush=True)
    uvicorn.run(app, host="127.0.0.1", port=args.port, access_log=False)


if __name__ == "__main__":
    main()
