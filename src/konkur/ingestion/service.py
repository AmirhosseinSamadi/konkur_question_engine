from dataclasses import asdict
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

import pymupdf
from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from konkur import __version__
from konkur.core.config import Settings
from konkur.db.models import ExtractionPage, ExtractionRun
from konkur.ingestion.diagnostics import diagnostic, page_counts
from konkur.ingestion.pdf import PageInspection, inspect_page
from konkur.ingestion.storage import snapshot_pdf, write_json
from konkur.registry import register_source
from konkur.schemas.source import SourceMetadata


def _contains_nul(value) -> bool:
    if isinstance(value, str):
        return "\x00" in value
    if isinstance(value, dict):
        return any(_contains_nul(key) or _contains_nul(item) for key, item in value.items())
    if isinstance(value, (list, tuple)):
        return any(_contains_nul(item) for item in value)
    return False


def _database_page_values(result: PageInspection) -> tuple[dict, list[str]]:
    # Retain original extraction in the artifact; do not silently replace unreadable text.
    values = asdict(result)
    omitted = [
        key
        for key in ("raw_text", "text_blocks", "image_metadata", "geometry")
        if _contains_nul(values[key])
    ]
    if omitted:
        result.diagnostics.append(
            diagnostic(
                "database_unsupported_text",
                "persistence",
                "NUL characters cannot be represented safely in PostgreSQL text/JSON operations. "
                "Original values remain in the page artifact; "
                f"database fields omitted: {', '.join(omitted)}.",
                "error",
            )
        )
        values = asdict(result)
        empty_values = {"raw_text": None, "text_blocks": [], "image_metadata": [], "geometry": {}}
        for key in omitted:
            values[key] = empty_values[key]
    return values, omitted


def ingest_pdf(
    input_path: Path,
    metadata: SourceMetadata,
    factory: sessionmaker[Session],
    settings: Settings,
    *,
    retry: bool = False,
) -> dict:
    """Checkpoint each page; the filesystem report is also an emergency DB-failure journal.

    An interrupted process leaves a running run and pending page (if any). --retry creates
    a new immutable run; it does not mutate evidence from the interrupted run.
    """
    run_id = uuid4()
    run_dir = settings.storage_dir.resolve() / "runs" / str(run_id)
    report_path = run_dir / "report.json"
    run_dir.mkdir(parents=True, exist_ok=False)
    configuration = {
        "preview_dpi": settings.preview_dpi,
        "min_text_characters": settings.min_text_characters,
        "max_pages": settings.max_pages,
    }
    report = {
        "schema_version": "1.0",
        "run_id": str(run_id),
        "source_document_id": None,
        "sha256": None,
        "status": "running",
        "duplicate": False,
        "input_path": str(input_path.resolve()),
        "submitted_metadata": metadata.model_dump(mode="json"),
        "engine_version": f"konkur/{__version__};pymupdf/{pymupdf.VersionBind}",
        "settings": configuration,
        "started_at": datetime.now(UTC).isoformat(),
        "finished_at": None,
        "expected_page_count": None,
        "pages": [],
        "counts": page_counts([]),
        "diagnostics": [],
        "report_path": str(report_path),
        "publication_status": "unreviewed",
    }

    def checkpoint():
        try:
            write_json(report_path, report)
        except OSError as exc:
            # A failed report must not roll back otherwise persistable page evidence.
            if not any(item["code"] == "report_write_failed" for item in report["diagnostics"]):
                report["diagnostics"].append(
                    diagnostic(
                        "report_write_failed", "storage", f"{type(exc).__name__}: {exc}", "error"
                    )
                )
            if report["status"] == "completed":
                report["status"] = "completed_with_errors"

    checkpoint()
    with factory() as session:
        run = ExtractionRun(
            id=run_id,
            created_at=datetime.now(UTC),
            input_path=report["input_path"],
            submitted_metadata=report["submitted_metadata"],
            status="running",
            engine_version=report["engine_version"],
            settings=configuration,
            report_path=str(report_path),
        )
        try:
            session.add(run)
            session.commit()
            snapshot = run_dir / "input.pdf"
            checksum, size = snapshot_pdf(input_path, snapshot)
            report["sha256"] = checksum
            source, duplicate = register_source(
                session, metadata, checksum, size, input_path.name, snapshot
            )
            run.source_document_id = source.id
            session.commit()
            report["source_document_id"] = str(source.id)
            report["duplicate"] = duplicate
            if duplicate and not retry:
                previous = session.scalar(
                    select(ExtractionRun)
                    .where(
                        ExtractionRun.source_document_id == source.id,
                        ExtractionRun.id != run_id,
                        ExtractionRun.status != "skipped",
                    )
                    .order_by(ExtractionRun.created_at.desc(), ExtractionRun.id.desc())
                    .limit(1)
                )
                if previous is not None:
                    report["previous_extraction"] = {
                        "run_id": str(previous.id),
                        "status": previous.status,
                        "report_path": previous.report_path,
                    }
                report["status"] = "skipped"
                report["diagnostics"].append(
                    diagnostic(
                        "duplicate_source",
                        "registration",
                        "Already registered; no new pages extracted. Use --retry for a new run.",
                        "info",
                    )
                )
            else:
                with pymupdf.open(snapshot) as document:
                    if not document.is_pdf:
                        raise ValueError("input is not a PDF")
                    if document.needs_pass:
                        raise ValueError(
                            "encrypted PDF requires a password; decryption is not supported"
                        )
                    if not 0 < document.page_count <= settings.max_pages:
                        raise ValueError(f"page count must be between 1 and {settings.max_pages}")
                    source.pdf_metadata = dict(document.metadata or {})
                    source.page_count = document.page_count
                    report["pdf_metadata"] = source.pdf_metadata
                    report["expected_page_count"] = document.page_count
                    if document.is_repaired:
                        report["diagnostics"].append(
                            diagnostic(
                                "repaired_pdf",
                                "validation",
                                "MuPDF repaired the PDF while opening; all pages require review.",
                            )
                        )
                    session.commit()
                    checkpoint()
                    for index in range(document.page_count):
                        page_number = index + 1
                        page = ExtractionPage(
                            run_id=run_id,
                            source_document_id=source.id,
                            page_number=page_number,
                            status="pending",
                        )
                        session.add(page)
                        session.commit()
                        reference = {
                            "extraction_page_id": str(page.id),
                            "page_number": page_number,
                            "source_document_id": str(source.id),
                            "run_id": str(run_id),
                            "sha256": checksum,
                        }
                        page_report = {**reference, "status": "pending", "diagnostics": []}
                        report["pages"].append(page_report)
                        report["counts"] = page_counts(report["pages"])
                        checkpoint()
                        try:
                            pdf_page = document.load_page(index)
                            result = inspect_page(
                                pdf_page, run_dir / f"page-{page_number:04d}.png", settings
                            )
                        except Exception as exc:
                            result = PageInspection(
                                diagnostics=[
                                    diagnostic(
                                        "page_inspection_failed",
                                        "page",
                                        f"{type(exc).__name__}: {exc}",
                                        "error",
                                    )
                                ]
                            )
                        if document.is_repaired:
                            result.diagnostics.append(
                                diagnostic(
                                    "repaired_pdf", "validation", "Page belongs to a repaired PDF."
                                )
                            )
                        database_values, omitted_fields = _database_page_values(result)
                        artifact_path = run_dir / f"page-{page_number:04d}.json"
                        payload = {
                            "schema_version": "1.0",
                            **reference,
                            **asdict(result),
                            "status": result.status,
                            "database_omitted_fields": omitted_fields,
                        }
                        try:
                            write_json(artifact_path, payload)
                            page.artifact_path = str(artifact_path)
                        except Exception as exc:
                            result.diagnostics.append(
                                diagnostic(
                                    "artifact_write_failed",
                                    "storage",
                                    f"{type(exc).__name__}: {exc}",
                                    "error",
                                )
                            )
                        # Include any artifact-write diagnostic added after preparing values.
                        database_values["diagnostics"] = result.diagnostics
                        for key, value in database_values.items():
                            setattr(page, key, value)
                        page.status = result.status
                        page_report.update(
                            status=result.status,
                            diagnostics=result.diagnostics,
                            artifact_path=page.artifact_path,
                            preview_path=result.preview_path,
                            text_character_count=len(result.raw_text or ""),
                            text_block_count=len(result.text_blocks),
                            image_count=len(result.image_metadata),
                        )
                        # Journal first: DB errors cannot erase the completed page's file evidence.
                        report["counts"] = page_counts(report["pages"])
                        checkpoint()
                        session.commit()
                    counts = report["counts"]
                    if counts["failed"] == document.page_count:
                        report["status"] = "failed"
                    elif counts["failed"]:
                        report["status"] = "completed_with_errors"
                    else:
                        report["status"] = "completed"
        except (Exception, KeyboardInterrupt) as exc:
            session.rollback()
            report["status"] = "failed"
            report["diagnostics"].append(
                diagnostic("ingestion_failed", "ingestion", f"{type(exc).__name__}: {exc}", "error")
            )
        report["finished_at"] = datetime.now(UTC).isoformat()
        report["counts"] = page_counts(report["pages"])
        if report["status"] == "completed" and any(
            item["severity"] == "error" for item in report["diagnostics"]
        ):
            report["status"] = "completed_with_errors"
        checkpoint()
        try:
            # get() also works after a rollback of the initial INSERT (database unavailable).
            saved_run = session.get(ExtractionRun, run_id)
            if saved_run is not None:
                saved_run.status = report["status"]
                saved_run.diagnostics = report["diagnostics"]
                saved_run.finished_at = datetime.now(UTC)
                session.commit()
        except Exception as exc:
            session.rollback()
            report["status"] = "failed"
            report["diagnostics"].append(
                diagnostic(
                    "audit_persistence_failed", "database", f"{type(exc).__name__}: {exc}", "error"
                )
            )
            checkpoint()
    return report
