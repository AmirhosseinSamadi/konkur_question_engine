import hashlib
import json
from pathlib import Path
from uuid import UUID

import pymupdf
import pytest
from sqlalchemy import func, select

from konkur.db.models import ExtractionPage, ExtractionRun, Question, SourceDocument
from konkur.ingestion import pdf, service
from konkur.ingestion.service import ingest_pdf


def test_metadata_text_page_order_and_provenance(sample_pdf, metadata, factory, settings):
    report = ingest_pdf(sample_pdf, metadata, factory, settings)
    assert report["status"] == "completed"
    assert report["counts"] == {"successful": 2, "review_required": 1, "failed": 0, "pending": 0}
    checksum = hashlib.sha256(sample_pdf.read_bytes()).hexdigest()
    assert report["sha256"] == checksum
    assert report["pdf_metadata"]["title"] == "Synthetic fixture"
    assert report["expected_page_count"] == 3
    assert [page["page_number"] for page in report["pages"]] == [1, 2, 3]
    with factory() as session:
        source = session.get(SourceDocument, UUID(report["source_document_id"]))
        assert source.submitted_metadata == metadata.model_dump(mode="json")
        assert Path(source.storage_path).read_bytes() == sample_pdf.read_bytes()
        assert source.page_count == 3
        pages = session.scalars(select(ExtractionPage).order_by(ExtractionPage.page_number)).all()
        assert "Page one" in pages[0].raw_text
        assert "Page two" in pages[1].raw_text
        assert pages[1].geometry["rotation_degrees"] == 90
        assert pages[1].geometry["unrotated_bounds"] == [0, 0, 300, 400]
        block = pages[0].text_blocks[0]
        assert len(block["bbox"]) == 4
        assert block["bbox"][0] == pytest.approx(30)
        assert block["lines"][0]["spans"][0]["font"]
        assert pages[2].raw_text == ""
        assert pages[2].image_metadata[0]["width"] == 16
        assert len(pages[2].image_metadata[0]["digest_md5"]) == 32
        assert "ocr_candidate" in [d["code"] for d in pages[2].diagnostics]
        for page in pages:
            artifact = json.loads(Path(page.artifact_path).read_text(encoding="utf-8"))
            assert artifact["source_document_id"] == str(source.id)
            assert artifact["sha256"] == checksum
            assert artifact["extraction_page_id"] == str(page.id)
            assert artifact["page_number"] == page.page_number
            assert Path(page.preview_path).read_bytes().startswith(b"\x89PNG")
        assert session.scalar(select(func.count()).select_from(Question)) == 0
    assert json.loads(Path(report["report_path"]).read_text(encoding="utf-8")) == report


def test_duplicate_is_idempotent_and_retry_is_explicit(sample_pdf, metadata, factory, settings):
    first = ingest_pdf(sample_pdf, metadata, factory, settings)
    duplicate = ingest_pdf(sample_pdf, metadata, factory, settings)
    assert duplicate["status"] == "skipped"
    assert duplicate["source_document_id"] == first["source_document_id"]
    assert duplicate["duplicate"] is True
    assert duplicate["previous_extraction"]["run_id"] == first["run_id"]
    assert duplicate["previous_extraction"]["status"] == "completed"
    with factory() as session:
        assert session.scalar(select(func.count()).select_from(SourceDocument)) == 1
        assert session.scalar(select(func.count()).select_from(ExtractionPage)) == 3
    retry = ingest_pdf(sample_pdf, metadata, factory, settings, retry=True)
    assert retry["run_id"] != first["run_id"]
    assert retry["status"] == "completed"
    with factory() as session:
        assert session.scalar(select(func.count()).select_from(SourceDocument)) == 1
        assert session.scalar(select(func.count()).select_from(ExtractionPage)) == 6
    after_retry = ingest_pdf(sample_pdf, metadata, factory, settings)
    assert after_retry["previous_extraction"]["run_id"] == retry["run_id"]


def test_duplicate_metadata_conflict_is_audited(sample_pdf, metadata, factory, settings):
    ingest_pdf(sample_pdf, metadata, factory, settings)
    changed = metadata.model_copy(
        update={"booklet": metadata.booklet.model_copy(update={"code": "different-booklet"})}
    )
    report = ingest_pdf(sample_pdf, changed, factory, settings)
    assert report["status"] == "failed"
    assert "MetadataConflict" in report["diagnostics"][0]["message"]
    with factory() as session:
        run = session.get(ExtractionRun, UUID(report["run_id"]))
        assert run.status == "failed"
        assert run.submitted_metadata["booklet"]["code"] == "different-booklet"


@pytest.mark.parametrize("kind", ["missing", "corrupt", "encrypted", "not_pdf"])
def test_invalid_document_is_recorded(kind, tmp_path, metadata, factory, settings):
    path = tmp_path / "bad.pdf"
    if kind == "corrupt":
        path.write_bytes(b"%PDF-1.7\nnot actually a PDF")
    elif kind == "encrypted":
        with pymupdf.open() as document:
            document.new_page()
            document.save(
                path, encryption=pymupdf.PDF_ENCRYPT_AES_256, owner_pw="owner", user_pw="secret"
            )
    elif kind == "not_pdf":
        image = pymupdf.Pixmap(pymupdf.csRGB, pymupdf.IRect(0, 0, 8, 8), False)
        image.clear_with(100)
        path.write_bytes(image.tobytes("png"))
    report = ingest_pdf(path, metadata, factory, settings)
    assert report["status"] == "failed"
    assert report["diagnostics"][0]["severity"] == "error"
    with factory() as session:
        run = session.get(ExtractionRun, UUID(report["run_id"]))
        assert run.status == "failed"
        assert run.finished_at is not None
        assert run.diagnostics
    assert Path(report["report_path"]).is_file()


def test_page_failure_preserves_other_pages_and_partial_results(
    sample_pdf, metadata, factory, settings, monkeypatch
):
    original = pdf.extract_text

    def broken_text(page):
        if page.number == 1:
            raise RuntimeError("synthetic text extractor failure")
        return original(page)

    monkeypatch.setattr(pdf, "extract_text", broken_text)
    report = ingest_pdf(sample_pdf, metadata, factory, settings)
    assert report["status"] == "completed_with_errors"
    assert report["counts"] == {"successful": 1, "review_required": 1, "failed": 1, "pending": 0}
    failed = report["pages"][1]
    payload = json.loads(Path(failed["artifact_path"]).read_text(encoding="utf-8"))
    assert payload["raw_text"] is None
    assert payload["geometry"]["rotation_degrees"] == 90
    assert Path(payload["preview_path"]).is_file()
    assert payload["diagnostics"][0]["code"] == "text_extraction_failed"


def test_preview_failure_does_not_lose_text(sample_pdf, metadata, factory, settings, monkeypatch):
    def fail(*_args):
        raise OSError("synthetic preview write failure")

    monkeypatch.setattr(pdf, "render_preview", fail)
    report = ingest_pdf(sample_pdf, metadata, factory, settings)
    assert report["status"] == "failed"
    assert report["counts"]["failed"] == 3
    payload = json.loads(Path(report["pages"][0]["artifact_path"]).read_text(encoding="utf-8"))
    assert "Page one" in payload["raw_text"]
    assert payload["preview_path"] is None
    assert "preview_failed" in [d["code"] for d in payload["diagnostics"]]


def test_page_load_failure_continues(sample_pdf, metadata, factory, settings, monkeypatch):
    original = service.inspect_page

    def fail_one(page, *args):
        if page.number == 0:
            raise RuntimeError("synthetic page error")
        return original(page, *args)

    monkeypatch.setattr(service, "inspect_page", fail_one)
    report = ingest_pdf(sample_pdf, metadata, factory, settings)
    assert report["status"] == "completed_with_errors"
    assert len(report["pages"]) == 3
    assert report["pages"][0]["diagnostics"][0]["code"] == "page_inspection_failed"


def test_page_limit_failure_is_recorded(sample_pdf, metadata, factory, settings):
    report = ingest_pdf(sample_pdf, metadata, factory, settings.model_copy(update={"max_pages": 2}))
    assert report["status"] == "failed"
    assert "page count" in report["diagnostics"][0]["message"]


def test_blank_page_is_review_required(tmp_path, metadata, factory, settings):
    path = tmp_path / "blank.pdf"
    with pymupdf.open() as document:
        document.new_page()
        document.save(path)
    report = ingest_pdf(path, metadata, factory, settings)
    assert report["pages"][0]["status"] == "review_required"
    assert report["pages"][0]["diagnostics"][0]["code"] == "sparse_or_blank_text"


def test_database_failure_leaves_emergency_journal(sample_pdf, metadata, settings, tmp_path):
    from konkur.db.session import make_engine, session_factory

    engine = make_engine(f"sqlite:///{tmp_path / 'unmigrated.db'}")
    try:
        report = ingest_pdf(sample_pdf, metadata, session_factory(engine), settings)
    finally:
        engine.dispose()
    assert report["status"] == "failed"
    assert "audit_persistence_failed" in [d["code"] for d in report["diagnostics"]]
    assert Path(report["report_path"]).is_file()


def test_page_artifact_failure_retains_database_text(
    sample_pdf, metadata, factory, settings, monkeypatch
):
    original = service.write_json

    def fail_one_artifact(path, payload):
        if path.name == "page-0001.json":
            raise OSError("synthetic artifact write failure")
        return original(path, payload)

    monkeypatch.setattr(service, "write_json", fail_one_artifact)
    report = ingest_pdf(sample_pdf, metadata, factory, settings)
    assert report["status"] == "completed_with_errors"
    with factory() as session:
        page = session.get(ExtractionPage, UUID(report["pages"][0]["extraction_page_id"]))
        assert "Page one" in page.raw_text
        assert page.artifact_path is None
        assert page.status == "failed"
        assert page.diagnostics[-1]["code"] == "artifact_write_failed"


def test_interrupted_run_retains_pending_page_and_can_retry(
    sample_pdf, metadata, factory, settings, monkeypatch
):
    def interrupt(*_args):
        raise KeyboardInterrupt("synthetic interruption")

    with monkeypatch.context() as patch:
        patch.setattr(service, "inspect_page", interrupt)
        report = ingest_pdf(sample_pdf, metadata, factory, settings)
    assert report["status"] == "failed"
    assert report["expected_page_count"] == 3
    assert report["counts"]["pending"] == 1
    with factory() as session:
        page = session.get(ExtractionPage, UUID(report["pages"][0]["extraction_page_id"]))
        assert page.status == "pending"
    retry = ingest_pdf(sample_pdf, metadata, factory, settings, retry=True)
    assert retry["status"] == "completed"
    assert retry["source_document_id"] == report["source_document_id"]
    assert retry["run_id"] != report["run_id"]


@pytest.mark.parametrize("failure_stage", ["after_page", "final"])
def test_report_write_failure_preserves_page_data_and_original_run(
    sample_pdf, metadata, factory, settings, monkeypatch, failure_stage
):
    original = service.write_json

    def fail_after_extraction(path, payload):
        after_page = (
            path.name == "report.json"
            and payload.get("pages")
            and payload["pages"][0]["status"] != "pending"
        )
        final = path.name == "report.json" and payload.get("finished_at") is not None
        if (failure_stage == "after_page" and after_page) or (failure_stage == "final" and final):
            raise OSError("synthetic persistent report write failure")
        return original(path, payload)

    monkeypatch.setattr(service, "write_json", fail_after_extraction)
    report = ingest_pdf(sample_pdf, metadata, factory, settings)
    assert report["status"] == "completed_with_errors"
    assert len(report["pages"]) == 3
    assert "report_write_failed" in [d["code"] for d in report["diagnostics"]]
    with factory() as session:
        run = session.get(ExtractionRun, UUID(report["run_id"]))
        assert run.status == "completed_with_errors"
        assert run.diagnostics == report["diagnostics"]
        page = session.get(ExtractionPage, UUID(report["pages"][0]["extraction_page_id"]))
        assert "Page one" in page.raw_text
        assert page.status == "successful"


def test_nul_text_keeps_raw_artifact_and_does_not_abort_remaining_pages(
    sample_pdf, metadata, factory, settings, monkeypatch
):
    from psycopg.adapt import PyFormat, Transformer
    from sqlalchemy import event

    original = pdf.extract_text

    def text_with_nul(page):
        raw_text, blocks = original(page)
        if page.number == 0:
            raw_text += "\x00"
            blocks[0]["text"] += "\x00"
        return raw_text, blocks

    monkeypatch.setattr(pdf, "extract_text", text_with_nul)

    @event.listens_for(factory, "before_flush")
    def enforce_psycopg_text_adaptation(session, *_args):
        # Executes the real driver adapter offline; this is NOT a live PostgreSQL test.
        transformer = Transformer()
        for row in session.dirty:
            if isinstance(row, ExtractionPage) and row.raw_text is not None:
                dumper = transformer.get_dumper(row.raw_text, PyFormat.TEXT)
                dumper.dump(row.raw_text)

    report = ingest_pdf(sample_pdf, metadata, factory, settings)
    assert report["status"] == "completed_with_errors"
    assert len(report["pages"]) == 3
    assert report["counts"] == {"successful": 1, "review_required": 1, "failed": 1, "pending": 0}
    artifact = json.loads(Path(report["pages"][0]["artifact_path"]).read_text(encoding="utf-8"))
    assert artifact["raw_text"].endswith("\x00")
    assert artifact["text_blocks"][0]["text"].endswith("\x00")
    assert artifact["database_omitted_fields"] == ["raw_text", "text_blocks"]
    assert artifact["status"] == "failed"
    with factory() as session:
        page = session.get(ExtractionPage, UUID(report["pages"][0]["extraction_page_id"]))
        assert page.raw_text is None
        assert page.text_blocks == []
        assert page.diagnostics[-1]["code"] == "database_unsupported_text"
