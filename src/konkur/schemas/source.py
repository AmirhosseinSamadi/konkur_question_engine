from typing import Annotated, Literal

from pydantic import AwareDatetime, Field, HttpUrl

from konkur.schemas.common import Calendar, ContractModel

NonBlank = Annotated[str, Field(min_length=1, max_length=300, pattern=r"\S")]


class ExamInput(ContractModel):
    year: int = Field(gt=0)
    calendar: Calendar
    field: Annotated[str, Field(min_length=1, max_length=160, pattern=r"\S")]
    level: Annotated[str, Field(min_length=1, max_length=80, pattern=r"\S")]
    organizer: Annotated[str, Field(min_length=1, max_length=160, pattern=r"\S")]
    title: NonBlank


class BookletInput(ContractModel):
    code: Annotated[str, Field(min_length=1, max_length=80, pattern=r"\S")]
    title: NonBlank


class SourceMetadata(ContractModel):
    schema_version: Literal["1.0"] = "1.0"
    exam: ExamInput
    booklet: BookletInput
    document_type: Literal["question_booklet", "answer_key", "other"]
    title: NonBlank
    publisher: NonBlank
    source_url: HttpUrl | None = None
    acquired_at: AwareDatetime
