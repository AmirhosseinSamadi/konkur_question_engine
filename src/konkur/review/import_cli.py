"""Initialize an isolated exam and safely import segmentation candidates."""

import argparse
import json
import sqlite3
from contextlib import closing
from pathlib import Path

from konkur.review.candidates import CandidateSource, import_candidates, initialize
from konkur.review.store import ReviewError


def recovery(directory):
    source = CandidateSource(directory)
    source.verify()
    uri = (source.directory / "reviews.sqlite3").as_uri() + "?mode=ro"
    with closing(sqlite3.connect(uri, uri=True)) as connection:
        receipts = [
            json.loads(row[0])
            for row in connection.execute("SELECT receipt FROM candidate_imports ORDER BY rowid")
        ]
    referenced = {
        value["path"] for entry in source.entries.values() for value in entry["references"]
    }
    referenced.add(source.manifest["source_pdf"]["path"])
    if source.manifest.get("official_key"):
        referenced.add(source.manifest["official_key"]["path"])
    referenced.update(receipt["candidate_document"] for receipt in receipts)
    return {
        "committed_batches": receipts,
        "visible_candidates": len(source.records),
        "failed_receipts": [
            str(path) for path in (source.directory / "import-receipts").glob("*.failed.json")
        ],
        "unreferenced_files": [
            str(path)
            for path in (source.root / "files").iterdir()
            if path.relative_to(source.root).as_posix() not in referenced
        ],
        "recovery": "No files deleted. Failed batches are invisible; fix cause and retry import.",
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    init = commands.add_parser("init", help="Create a new workspace; never replace an existing one")
    init.add_argument("--workspace", type=Path, required=True)
    init.add_argument("--field", choices=["cs", "ce", "it"], required=True)
    init.add_argument("--level", choices=["msc", "phd"], required=True)
    init.add_argument("--year", type=int, required=True)
    init.add_argument("--booklet-type", required=True)
    init.add_argument("--source-pdf", type=Path, required=True)
    init.add_argument(
        "--official-key",
        type=Path,
        help="Optional immutable reference only; no answers are applied or verified",
    )
    ingest = commands.add_parser(
        "import", help="Atomically add drafts; never update existing records"
    )
    ingest.add_argument("--workspace", type=Path, required=True)
    ingest.add_argument("--candidates", type=Path, required=True)
    ingest.add_argument("--dry-run", action="store_true")
    recover = commands.add_parser("recovery", help="Inspect committed/failed imports; read only")
    recover.add_argument("--workspace", type=Path, required=True)
    args = parser.parse_args()
    try:
        if args.command == "init":
            report = initialize(
                args.workspace,
                {
                    "field": args.field,
                    "level": args.level,
                    "year": args.year,
                    "booklet_type": args.booklet_type,
                },
                args.source_pdf,
                args.official_key,
            )
        elif args.command == "import":
            report = import_candidates(args.workspace, args.candidates, dry_run=args.dry_run)
        else:
            report = recovery(args.workspace)
    except (ValueError, OSError, RuntimeError, ReviewError) as exc:
        print(json.dumps({"valid": False, "error": str(exc)}, ensure_ascii=False))
        raise SystemExit(1) from exc
    print(json.dumps(report, ensure_ascii=False, indent=2))
    if report.get("valid") is False:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
