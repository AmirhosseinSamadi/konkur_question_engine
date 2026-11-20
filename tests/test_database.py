import os
from uuid import UUID, uuid4

import pytest
from alembic import command
from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from sqlalchemy import JSON, cast, inspect, literal, literal_column, select, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.exc import IntegrityError

from konkur.db.models import (
    AnswerKey,
    Base,
    Exam,
    ExamBooklet,
    ExtractionPage,
    Question,
    QuestionOption,
    ReviewRecord,
    SourceDocument,
)
from konkur.ingestion.service import ingest_pdf
from konkur.registry import register_source
from tests.conftest import migration_config


def compare_json_server_default(
    context,
    inspected_column,
    metadata_column,
    inspected_default,
    metadata_default,
    rendered_metadata_default,
):
    # Alembic's generic PostgreSQL comparator uses equality, which json lacks.
    # Compare JSON values via jsonb, retaining real default-drift detection.
    if (
        context.dialect.name == "postgresql"
        and isinstance(metadata_column.type, JSON)
        and inspected_default is not None
        and rendered_metadata_default is not None
    ):
        expected = (
            literal(metadata_default.arg)
            if isinstance(metadata_default.arg, str)
            else metadata_default.arg
        )
        equal = context.connection.scalar(
            select(cast(literal_column(inspected_default), JSONB) == cast(expected, JSONB))
        )
        return not equal
    return None


def test_migration_matches_models_and_round_trip(db_engine):
    with db_engine.connect() as connection:
        context = MigrationContext.configure(
            connection,
            opts={"compare_type": True, "compare_server_default": compare_json_server_default},
        )
        assert compare_metadata(context, Base.metadata) == []
    assert set(Base.metadata.tables) <= set(inspect(db_engine).get_table_names())
    config = migration_config(db_engine.url)
    command.downgrade(config, "base")
    assert inspect(db_engine).get_table_names() == ["alembic_version"]
    command.upgrade(config, "head")
    assert "questions" in inspect(db_engine).get_table_names()


def test_foreign_keys_are_enforced(factory):
    with factory() as session:
        session.add(ExamBooklet(exam_id=uuid4(), code="a", title="orphan"))
        with pytest.raises(IntegrityError):
            session.commit()


def canonical_question(source, page, **overrides):
    values = dict(
        exam_id=source.exam_id,
        booklet_id=source.booklet_id,
        question_number=1,
        original_number="۱",
        source_document_id=source.id,
        source_page_id=page.id,
    )
    return Question(**(values | overrides))


def test_question_uniqueness_context_and_approval_guards(sample_pdf, metadata, factory, settings):
    report = ingest_pdf(sample_pdf, metadata, factory, settings)
    with factory() as session:
        source = session.get(SourceDocument, UUID(report["source_document_id"]))
        page = session.scalar(select(ExtractionPage).where(ExtractionPage.page_number == 1))
        question = canonical_question(source, page)
        session.add(question)
        session.commit()
        assert question.review_status == "pending"
        with session.begin_nested():
            with pytest.raises(IntegrityError):
                with session.begin_nested():
                    session.add(canonical_question(source, page))
                    session.flush()
        for changes in (
            {"question_number": 2, "exam_id": uuid4()},
            {"question_number": 2, "review_status": "approved"},
            {"question_number": 0},
        ):
            with pytest.raises(IntegrityError):
                with session.begin_nested():
                    session.add(canonical_question(source, page, **changes))
                    session.flush()
        # An existing but different exam must also be rejected by the composite FK.
        other = Exam(**(metadata.exam.model_dump() | {"year": metadata.exam.year + 1}))
        session.add(other)
        session.flush()
        with pytest.raises(IntegrityError):
            with session.begin_nested():
                session.add(canonical_question(source, page, question_number=2, exam_id=other.id))
                session.flush()


def test_numbering_is_scoped_to_booklet_and_pages_cannot_cross_sources(
    sample_pdf, tmp_path, metadata, factory, settings
):
    import pymupdf

    first = ingest_pdf(sample_pdf, metadata, factory, settings)
    second_pdf = tmp_path / "second.pdf"
    with pymupdf.open(sample_pdf) as document:
        document.set_metadata({"title": "Another booklet, different bytes"})
        document.save(second_pdf)
    changed = metadata.model_copy(
        update={"booklet": metadata.booklet.model_copy(update={"code": "b"})}
    )
    second = ingest_pdf(second_pdf, changed, factory, settings)
    with factory() as session:
        a = session.get(SourceDocument, UUID(first["source_document_id"]))
        b = session.get(SourceDocument, UUID(second["source_document_id"]))
        pa = session.get(ExtractionPage, UUID(first["pages"][0]["extraction_page_id"]))
        pb = session.get(ExtractionPage, UUID(second["pages"][0]["extraction_page_id"]))
        session.add_all([canonical_question(a, pa), canonical_question(b, pb)])
        session.commit()
        assert a.exam_id == b.exam_id
        assert a.booklet_id != b.booklet_id
        with pytest.raises(IntegrityError):
            with session.begin_nested():
                session.add(canonical_question(a, pb, question_number=2))
                session.flush()


def test_option_answer_and_review_constraints(sample_pdf, metadata, factory, settings):
    report = ingest_pdf(sample_pdf, metadata, factory, settings)
    with factory() as session:
        source = session.get(SourceDocument, UUID(report["source_document_id"]))
        page = session.get(ExtractionPage, UUID(report["pages"][0]["extraction_page_id"]))
        question = canonical_question(source, page)
        session.add(question)
        session.commit()
        session.add(
            QuestionOption(
                question_id=question.id, position=1, original_label="۱", content_markdown="a"
            )
        )
        session.commit()
        for position in (1, 0, 5):
            with pytest.raises(IntegrityError):
                with session.begin_nested():
                    session.add(
                        QuestionOption(
                            question_id=question.id,
                            position=position,
                            original_label="x",
                            content_markdown="x",
                        )
                    )
                    session.flush()
        with pytest.raises(IntegrityError):
            with session.begin_nested():
                session.add(
                    AnswerKey(
                        question_id=question.id,
                        source_document_id=source.id,
                        status="official",
                        option_position=1,
                    )
                )
                session.flush()
        for targets in ({}, {"question_id": question.id, "extraction_page_id": page.id}):
            with pytest.raises(IntegrityError):
                with session.begin_nested():
                    session.add(
                        ReviewRecord(
                            **targets, reviewer="tester", decision="approved", notes="synthetic"
                        )
                    )
                    session.flush()


@pytest.mark.postgres
@pytest.mark.skipif(not os.environ.get("TEST_DATABASE_URL"), reason="TEST_DATABASE_URL is not set")
def test_postgresql_backend_is_used(db_engine):
    assert db_engine.dialect.name == "postgresql"
    assert "source_documents" in inspect(db_engine).get_table_names()


@pytest.mark.postgres
@pytest.mark.skipif(not os.environ.get("TEST_DATABASE_URL"), reason="TEST_DATABASE_URL is not set")
def test_postgresql_json_default_drift_is_detected(db_engine):
    with db_engine.begin() as connection:
        connection.execute(
            text("ALTER TABLE extraction_pages ALTER COLUMN text_blocks SET DEFAULT '{}'::json")
        )
        context = MigrationContext.configure(
            connection,
            opts={
                "compare_type": True,
                "compare_server_default": compare_json_server_default,
            },
        )
        differences = compare_metadata(context, Base.metadata)
        assert len(differences) == 1
        assert differences[0][0][0] == "modify_default"
        assert differences[0][0][2:4] == ("extraction_pages", "text_blocks")


@pytest.mark.postgres
@pytest.mark.skipif(not os.environ.get("TEST_DATABASE_URL"), reason="TEST_DATABASE_URL is not set")
def test_postgresql_registration_rolls_back_without_orphans(factory, metadata, sample_pdf):
    import hashlib

    payload = sample_pdf.read_bytes()
    with factory() as session:
        source, duplicate = register_source(
            session,
            metadata,
            hashlib.sha256(payload).hexdigest(),
            len(payload),
            sample_pdf.name,
            sample_pdf,
        )
        assert duplicate is False
        source_id, exam_id, booklet_id = source.id, source.exam_id, source.booklet_id
        # Registration released its savepoint, but must still belong to this outer transaction.
        session.add(ExamBooklet(exam_id=uuid4(), code="invalid", title="synthetic FK failure"))
        with pytest.raises(IntegrityError):
            session.flush()
        session.rollback()
        assert session.scalar(select(1)) == 1
    with factory() as session:
        assert session.get(SourceDocument, source_id) is None
        assert session.get(ExamBooklet, booklet_id) is None
        assert session.get(Exam, exam_id) is None
