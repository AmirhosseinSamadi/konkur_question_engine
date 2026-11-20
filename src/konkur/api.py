from contextlib import asynccontextmanager
from typing import Annotated

from fastapi import Depends, FastAPI, Query
from fastapi.responses import JSONResponse
from sqlalchemy import select, text
from sqlalchemy.engine import Engine
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from konkur import __version__
from konkur.core.config import Settings
from konkur.db.models import Exam, ExamBooklet, Subject, Topic
from konkur.db.session import make_engine, session_factory
from konkur.schemas.api import (
    ExamsResponse,
    ExamWithBooklets,
    HealthResponse,
    SubjectsResponse,
    SubjectWithTopics,
)
from konkur.schemas.question import BookletRead, ExamRead, SubjectRead, TopicRead


def create_app(settings: Settings | None = None, engine: Engine | None = None) -> FastAPI:
    settings = settings or Settings()
    owned_engine = engine is None
    engine = engine or make_engine(settings.database_url)
    factory = session_factory(engine)

    @asynccontextmanager
    async def lifespan(_app):
        yield
        if owned_engine:
            engine.dispose()

    app = FastAPI(
        title="Konkur Question Engine",
        version=__version__,
        lifespan=lifespan,
        description="Phase 1 metadata API. Question publication is not implemented.",
    )

    def get_session():
        with factory() as session:
            yield session

    db = Annotated[Session, Depends(get_session)]
    limit_type = Annotated[int, Query(ge=1, le=100)]
    offset_type = Annotated[int, Query(ge=0)]

    @app.get("/health", response_model=HealthResponse, responses={503: {"model": HealthResponse}})
    def health(session: db):
        try:
            session.execute(text("SELECT 1"))
        except SQLAlchemyError:
            return JSONResponse(
                status_code=503,
                content=HealthResponse(status="unavailable", database="unavailable").model_dump(),
            )
        return HealthResponse(status="ok", database="ok")

    @app.get("/api/v1/exams", response_model=ExamsResponse)
    def exams(session: db, limit: limit_type = 50, offset: offset_type = 0):
        rows = session.scalars(
            select(Exam).order_by(Exam.year.desc(), Exam.id).limit(limit).offset(offset)
        ).all()
        booklets = session.scalars(
            select(ExamBooklet)
            .where(ExamBooklet.exam_id.in_([r.id for r in rows]))
            .order_by(ExamBooklet.code)
        ).all()
        return ExamsResponse(
            items=[
                ExamWithBooklets(
                    **ExamRead.model_validate(row).model_dump(),
                    booklets=[
                        BookletRead.model_validate(b) for b in booklets if b.exam_id == row.id
                    ],
                )
                for row in rows
            ],
            limit=limit,
            offset=offset,
        )

    @app.get("/api/v1/subjects", response_model=SubjectsResponse)
    def subjects(session: db, limit: limit_type = 50, offset: offset_type = 0):
        rows = session.scalars(
            select(Subject).order_by(Subject.code).limit(limit).offset(offset)
        ).all()
        topics = session.scalars(
            select(Topic).where(Topic.subject_id.in_([r.id for r in rows])).order_by(Topic.code)
        ).all()
        return SubjectsResponse(
            items=[
                SubjectWithTopics(
                    **SubjectRead.model_validate(row).model_dump(),
                    topics=[TopicRead.model_validate(t) for t in topics if t.subject_id == row.id],
                )
                for row in rows
            ],
            limit=limit,
            offset=offset,
        )

    return app


app = create_app()
