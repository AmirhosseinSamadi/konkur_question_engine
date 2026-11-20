"""Portable SQLAlchemy mappings; PostgreSQL is the production database."""

from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import (
    JSON,
    CheckConstraint,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Integer,
    MetaData,
    String,
    Text,
    UniqueConstraint,
    Uuid,
    func,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    metadata = MetaData(
        naming_convention={
            "ix": "ix_%(table_name)s_%(column_0_name)s",
            "uq": "uq_%(table_name)s_%(column_0_name)s",
            "ck": "ck_%(table_name)s_%(constraint_name)s",
            "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
            "pk": "pk_%(table_name)s",
        }
    )


class Identity:
    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Exam(Identity, Base):
    __tablename__ = "exams"
    __table_args__ = (
        UniqueConstraint("year", "calendar", "field", "level", "organizer"),
        CheckConstraint("year > 0", name="positive_year"),
        CheckConstraint("calendar IN ('solar_hijri', 'gregorian')", name="calendar"),
    )
    year: Mapped[int] = mapped_column(Integer)
    calendar: Mapped[str] = mapped_column(String(20))
    field: Mapped[str] = mapped_column(String(160))
    level: Mapped[str] = mapped_column(String(80))
    organizer: Mapped[str] = mapped_column(String(160))
    title: Mapped[str] = mapped_column(String(300))


class ExamBooklet(Identity, Base):
    __tablename__ = "exam_booklets"
    __table_args__ = (UniqueConstraint("exam_id", "code"), UniqueConstraint("id", "exam_id"))
    exam_id: Mapped[UUID] = mapped_column(ForeignKey("exams.id"), index=True)
    code: Mapped[str] = mapped_column(String(80))
    title: Mapped[str] = mapped_column(String(300))


class Subject(Identity, Base):
    __tablename__ = "subjects"
    code: Mapped[str] = mapped_column(String(80), unique=True)
    name_fa: Mapped[str] = mapped_column(String(200))
    name_en: Mapped[str | None] = mapped_column(String(200))


class Topic(Identity, Base):
    __tablename__ = "topics"
    __table_args__ = (UniqueConstraint("subject_id", "code"),)
    subject_id: Mapped[UUID] = mapped_column(ForeignKey("subjects.id"), index=True)
    code: Mapped[str] = mapped_column(String(80))
    name_fa: Mapped[str] = mapped_column(String(200))


class SourceDocument(Identity, Base):
    __tablename__ = "source_documents"
    __table_args__ = (
        ForeignKeyConstraint(
            ["booklet_id", "exam_id"], ["exam_booklets.id", "exam_booklets.exam_id"]
        ),
        UniqueConstraint("id", "booklet_id"),
        CheckConstraint("length(sha256) = 64", name="checksum_length"),
        CheckConstraint("byte_size >= 0", name="byte_size"),
        CheckConstraint(
            "document_type IN ('question_booklet', 'answer_key', 'other')", name="type"
        ),
    )
    exam_id: Mapped[UUID] = mapped_column(Uuid, index=True)
    booklet_id: Mapped[UUID] = mapped_column(Uuid, index=True)
    sha256: Mapped[str] = mapped_column(String(64), unique=True)
    byte_size: Mapped[int] = mapped_column(Integer)
    original_filename: Mapped[str] = mapped_column(String(255))
    storage_path: Mapped[str] = mapped_column(Text)
    document_type: Mapped[str] = mapped_column(String(30))
    title: Mapped[str] = mapped_column(String(300))
    publisher: Mapped[str] = mapped_column(String(300))
    source_url: Mapped[str | None] = mapped_column(Text)
    acquired_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    submitted_metadata: Mapped[dict] = mapped_column(JSON)
    pdf_metadata: Mapped[dict] = mapped_column(JSON, default=dict, server_default="{}")
    page_count: Mapped[int | None] = mapped_column(Integer)


class ExtractionRun(Identity, Base):
    __tablename__ = "extraction_runs"
    __table_args__ = (
        UniqueConstraint("id", "source_document_id"),
        CheckConstraint(
            "status IN ('running', 'completed', 'completed_with_errors', 'failed', 'skipped')",
            name="status",
        ),
    )
    source_document_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("source_documents.id"), index=True
    )
    input_path: Mapped[str] = mapped_column(Text)
    submitted_metadata: Mapped[dict] = mapped_column(JSON)
    status: Mapped[str] = mapped_column(String(30), default="running", server_default="running")
    engine_version: Mapped[str] = mapped_column(String(80))
    settings: Mapped[dict] = mapped_column(JSON)
    diagnostics: Mapped[list] = mapped_column(JSON, default=list, server_default="[]")
    report_path: Mapped[str] = mapped_column(Text)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class ExtractionPage(Identity, Base):
    __tablename__ = "extraction_pages"
    __table_args__ = (
        ForeignKeyConstraint(
            ["run_id", "source_document_id"],
            ["extraction_runs.id", "extraction_runs.source_document_id"],
        ),
        UniqueConstraint("run_id", "page_number"),
        UniqueConstraint("id", "source_document_id"),
        CheckConstraint("page_number > 0", name="page_number"),
        CheckConstraint(
            "status IN ('pending', 'successful', 'review_required', 'failed')", name="status"
        ),
    )
    run_id: Mapped[UUID] = mapped_column(Uuid, index=True)
    source_document_id: Mapped[UUID] = mapped_column(ForeignKey("source_documents.id"), index=True)
    page_number: Mapped[int] = mapped_column(Integer)
    status: Mapped[str] = mapped_column(String(30), default="pending", server_default="pending")
    raw_text: Mapped[str | None] = mapped_column(Text)
    text_blocks: Mapped[list] = mapped_column(JSON, default=list, server_default="[]")
    image_metadata: Mapped[list] = mapped_column(JSON, default=list, server_default="[]")
    geometry: Mapped[dict] = mapped_column(JSON, default=dict, server_default="{}")
    diagnostics: Mapped[list] = mapped_column(JSON, default=list, server_default="[]")
    preview_path: Mapped[str | None] = mapped_column(Text)
    artifact_path: Mapped[str | None] = mapped_column(Text)


class Question(Identity, Base):
    """Canonical editorial records; ingestion never inserts these."""

    __tablename__ = "questions"
    __table_args__ = (
        UniqueConstraint("booklet_id", "question_number"),
        ForeignKeyConstraint(
            ["booklet_id", "exam_id"], ["exam_booklets.id", "exam_booklets.exam_id"]
        ),
        ForeignKeyConstraint(
            ["source_document_id", "booklet_id"],
            ["source_documents.id", "source_documents.booklet_id"],
        ),
        ForeignKeyConstraint(
            ["source_page_id", "source_document_id"],
            ["extraction_pages.id", "extraction_pages.source_document_id"],
        ),
        CheckConstraint("question_number > 0", name="question_number"),
        CheckConstraint(
            "review_status IN ('pending', 'approved', 'rejected')", name="review_status"
        ),
        CheckConstraint(
            "review_status != 'approved' OR "
            "(approved_at IS NOT NULL AND approved_by IS NOT NULL "
            "AND content_markdown IS NOT NULL AND subject_id IS NOT NULL)",
            name="approval_evidence",
        ),
    )
    exam_id: Mapped[UUID] = mapped_column(Uuid, index=True)
    booklet_id: Mapped[UUID] = mapped_column(Uuid, index=True)
    question_number: Mapped[int] = mapped_column(Integer)
    original_number: Mapped[str] = mapped_column(String(40))
    subject_id: Mapped[UUID | None] = mapped_column(ForeignKey("subjects.id"), index=True)
    content_markdown: Mapped[str | None] = mapped_column(Text)
    source_document_id: Mapped[UUID] = mapped_column(Uuid)
    source_page_id: Mapped[UUID] = mapped_column(Uuid)
    source_bbox: Mapped[list | None] = mapped_column(JSON)
    review_status: Mapped[str] = mapped_column(
        String(20), default="pending", server_default="pending"
    )
    approved_by: Mapped[str | None] = mapped_column(String(200))
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class QuestionTopic(Base):
    __tablename__ = "question_topics"
    question_id: Mapped[UUID] = mapped_column(ForeignKey("questions.id"), primary_key=True)
    topic_id: Mapped[UUID] = mapped_column(ForeignKey("topics.id"), primary_key=True)


class QuestionOption(Identity, Base):
    __tablename__ = "question_options"
    __table_args__ = (
        UniqueConstraint("question_id", "position"),
        CheckConstraint("position BETWEEN 1 AND 4", name="position"),
    )
    question_id: Mapped[UUID] = mapped_column(ForeignKey("questions.id"), index=True)
    position: Mapped[int] = mapped_column(Integer)
    original_label: Mapped[str] = mapped_column(String(20))
    content_markdown: Mapped[str] = mapped_column(Text)


class QuestionAsset(Identity, Base):
    __tablename__ = "question_assets"
    __table_args__ = (
        CheckConstraint(
            "option_position IS NULL OR option_position BETWEEN 1 AND 4", name="option"
        ),
        CheckConstraint("kind IN ('image', 'formula', 'diagram')", name="kind"),
    )
    question_id: Mapped[UUID] = mapped_column(ForeignKey("questions.id"), index=True)
    source_page_id: Mapped[UUID] = mapped_column(ForeignKey("extraction_pages.id"))
    kind: Mapped[str] = mapped_column(String(20))
    media_type: Mapped[str] = mapped_column(String(100))
    storage_path: Mapped[str] = mapped_column(Text)
    sha256: Mapped[str] = mapped_column(String(64))
    source_bbox: Mapped[list] = mapped_column(JSON)
    alt_text: Mapped[str | None] = mapped_column(Text)
    option_position: Mapped[int | None] = mapped_column(Integer)


class AnswerKey(Identity, Base):
    __tablename__ = "answer_keys"
    __table_args__ = (
        UniqueConstraint("question_id"),
        ForeignKeyConstraint(
            ["source_page_id", "source_document_id"],
            ["extraction_pages.id", "extraction_pages.source_document_id"],
        ),
        CheckConstraint(
            "status IN ('unmatched', 'official', 'disputed', 'withdrawn')", name="status"
        ),
        CheckConstraint(
            "option_position IS NULL OR option_position BETWEEN 1 AND 4", name="option"
        ),
        CheckConstraint(
            "status != 'official' OR (option_position IS NOT NULL AND verified_by IS NOT NULL "
            "AND verified_at IS NOT NULL AND source_page_id IS NOT NULL)",
            name="official_evidence",
        ),
    )
    question_id: Mapped[UUID] = mapped_column(ForeignKey("questions.id"))
    status: Mapped[str] = mapped_column(String(20), default="unmatched", server_default="unmatched")
    option_position: Mapped[int | None] = mapped_column(Integer)
    source_document_id: Mapped[UUID] = mapped_column(ForeignKey("source_documents.id"))
    source_page_id: Mapped[UUID | None] = mapped_column(Uuid)
    verified_by: Mapped[str | None] = mapped_column(String(200))
    verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class ReviewRecord(Identity, Base):
    __tablename__ = "review_records"
    __table_args__ = (
        CheckConstraint(
            "(question_id IS NOT NULL AND extraction_page_id IS NULL) OR "
            "(question_id IS NULL AND extraction_page_id IS NOT NULL)",
            name="one_target",
        ),
        CheckConstraint("decision IN ('approved', 'rejected', 'needs_changes')", name="decision"),
    )
    question_id: Mapped[UUID | None] = mapped_column(ForeignKey("questions.id"), index=True)
    extraction_page_id: Mapped[UUID | None] = mapped_column(ForeignKey("extraction_pages.id"))
    reviewer: Mapped[str] = mapped_column(String(200))
    decision: Mapped[str] = mapped_column(String(20))
    notes: Mapped[str] = mapped_column(Text)
