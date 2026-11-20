import argparse
import json
import os
import sys
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

from konkur.core.config import Settings
from konkur.db.session import make_engine, session_factory
from konkur.ingestion.service import ingest_pdf
from konkur.ingestion.storage import write_json
from konkur.schemas.source import SourceMetadata


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="konkur")
    commands = parser.add_subparsers(dest="command", required=True)
    ingest = commands.add_parser("ingest", help="Register and inspect a local PDF")
    ingest.add_argument("pdf", type=Path)
    ingest.add_argument("--metadata", type=Path, required=True)
    ingest.add_argument(
        "--retry", action="store_true", help="Extract a new run of an existing source"
    )
    arguments = parser.parse_args(argv)
    settings = None
    engine = None
    try:
        settings = Settings()
        metadata = SourceMetadata.model_validate_json(
            arguments.metadata.read_text(encoding="utf-8")
        )
        engine = make_engine(settings.database_url)
        report = ingest_pdf(
            arguments.pdf, metadata, session_factory(engine), settings, retry=arguments.retry
        )
    except Exception as exc:
        # Invalid metadata / engine construction / storage errors are explicit rejection journals.
        report = {
            "schema_version": "1.0",
            "run_id": str(uuid4()),
            "status": "failed",
            "input_path": str(arguments.pdf.resolve()),
            "metadata_path": str(arguments.metadata.resolve()),
            "finished_at": datetime.now(UTC).isoformat(),
            "diagnostics": [
                {
                    "code": "request_rejected",
                    "stage": "cli",
                    "severity": "error",
                    "message": f"{type(exc).__name__}: {exc}",
                }
            ],
        }
        storage = settings.storage_dir if settings else Path(os.environ.get("STORAGE_DIR", "data"))
        path = storage.resolve() / "rejected" / f"{report['run_id']}.json"
        report["report_path"] = str(path)
        try:
            write_json(path, report)
        except OSError as storage_error:
            report["journal_write_error"] = str(storage_error)
    finally:
        if engine is not None:
            engine.dispose()
    print(json.dumps(report, ensure_ascii=False, indent=2))
    previous_status = report.get("previous_extraction", {}).get("status")
    failed = report["status"] in ("failed", "completed_with_errors") or any(
        diagnostic["severity"] == "error" for diagnostic in report["diagnostics"]
    )
    incomplete_duplicate = report["status"] == "skipped" and previous_status != "completed"
    return 1 if failed or incomplete_duplicate else 0


if __name__ == "__main__":
    sys.exit(main())
