"""Export/validate the historical CONTENT_STANDARD package without modifying sources."""

import argparse
import json
from pathlib import Path

from konkur.review.app import DEFAULT_HANDOFF, DEFAULT_WORKSPACE
from konkur.review.content import ContentWorkspace
from konkur.review.contract import ContentQuestion, validate_content
from konkur.review.source import Handoff, load
from konkur.review.store import ReviewError, ReviewStore, save_json


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    export = commands.add_parser("export")
    export.add_argument("--handoff", type=Path, default=DEFAULT_HANDOFF)
    export.add_argument("--workspace", type=Path, default=DEFAULT_WORKSPACE)
    export.add_argument("--mode", choices=["draft", "reviewed", "complete"], default="draft")
    validate = commands.add_parser("validate")
    validate.add_argument("json", type=Path)
    validate.add_argument("--images", type=Path, required=True)
    validate.add_argument("--expected", type=int)
    schema = commands.add_parser("schema")
    schema.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.command == "schema":
        save_json(args.output, ContentQuestion.model_json_schema())
        return 0
    if args.command == "validate":
        result = validate_content(load(args.json), args.images, expected=args.expected)
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0 if result["valid"] else 1
    store = ReviewStore(Handoff(args.handoff), args.workspace)
    try:
        result = ContentWorkspace(store).package(args.mode)
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0
    except ReviewError as exc:
        print(json.dumps({"error": str(exc), "details": exc.details}, ensure_ascii=False))
        return 1
    finally:
        store.engine.dispose()


if __name__ == "__main__":
    raise SystemExit(main())
