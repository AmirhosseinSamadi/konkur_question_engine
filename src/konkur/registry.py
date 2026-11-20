from pathlib import Path

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from konkur.db.models import Exam, ExamBooklet, SourceDocument
from konkur.schemas.source import SourceMetadata


class MetadataConflict(ValueError):
    pass


def register_source(
    session: Session,
    metadata: SourceMetadata,
    sha256: str,
    size: int,
    original_name: str,
    storage_path: Path,
) -> tuple[SourceDocument, bool]:
    """Uniqueness constraints arbitrate concurrent registrations; metadata is never overwritten."""
    payload = metadata.model_dump(mode="json")
    identity = {
        key: payload["exam"][key] for key in ("year", "calendar", "field", "level", "organizer")
    }

    def existing_source():
        source = session.scalar(select(SourceDocument).where(SourceDocument.sha256 == sha256))
        if source is None:
            return None
        original = source.submitted_metadata
        # Acquisition date and URL may vary between deliveries; exam/booklet/type must agree.
        original_identity = {key: original["exam"][key] for key in identity}
        if (
            original_identity != identity
            or original["booklet"]["code"] != payload["booklet"]["code"]
            or original["document_type"] != payload["document_type"]
        ):
            raise MetadataConflict("checksum already registered with a different exam/booklet/type")
        return source

    source = existing_source()
    if source is not None:
        return source, True
    try:
        with session.begin_nested():
            exam = session.scalar(select(Exam).filter_by(**identity))
            if exam is None:
                exam = Exam(**payload["exam"])
                session.add(exam)
                session.flush()
            booklet = session.scalar(
                select(ExamBooklet).filter_by(exam_id=exam.id, code=metadata.booklet.code)
            )
            if booklet is None:
                booklet = ExamBooklet(exam_id=exam.id, **payload["booklet"])
                session.add(booklet)
                session.flush()
            source = SourceDocument(
                exam_id=exam.id,
                booklet_id=booklet.id,
                sha256=sha256,
                byte_size=size,
                original_filename=original_name,
                storage_path=str(storage_path),
                document_type=metadata.document_type,
                title=metadata.title,
                publisher=metadata.publisher,
                source_url=str(metadata.source_url) if metadata.source_url else None,
                acquired_at=metadata.acquired_at,
                submitted_metadata=payload,
            )
            session.add(source)
            session.flush()
        return source, False
    except IntegrityError:
        source = existing_source()
        if source is not None:
            return source, True
        # Another import may have inserted just the exam or booklet. Retry once with fresh rows.
        return _retry_registration(session, metadata, sha256, size, original_name, storage_path)


def _retry_registration(session, metadata, sha256, size, original_name, storage_path):
    # Separate helper prevents unbounded retries under persistent integrity errors.
    exam = session.scalar(
        select(Exam).filter_by(
            **{
                key: getattr(metadata.exam, key)
                for key in ("year", "calendar", "field", "level", "organizer")
            }
        )
    )
    if exam is None:
        raise MetadataConflict("concurrent source registration failed; retry the import")
    with session.begin_nested():
        booklet = session.scalar(
            select(ExamBooklet).filter_by(exam_id=exam.id, code=metadata.booklet.code)
        )
        if booklet is None:
            booklet = ExamBooklet(exam_id=exam.id, **metadata.booklet.model_dump())
            session.add(booklet)
            session.flush()
        source = SourceDocument(
            exam_id=exam.id,
            booklet_id=booklet.id,
            sha256=sha256,
            byte_size=size,
            original_filename=original_name,
            storage_path=str(storage_path),
            document_type=metadata.document_type,
            title=metadata.title,
            publisher=metadata.publisher,
            source_url=str(metadata.source_url) if metadata.source_url else None,
            acquired_at=metadata.acquired_at,
            submitted_metadata=metadata.model_dump(mode="json"),
        )
        session.add(source)
        session.flush()
    return source, False
