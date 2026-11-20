from typing import Literal

from pydantic import Field

from konkur.schemas.common import ContractModel
from konkur.schemas.question import BookletRead, ExamRead, SubjectRead, TopicRead


class ExamWithBooklets(ExamRead):
    booklets: list[BookletRead]


class SubjectWithTopics(SubjectRead):
    topics: list[TopicRead]


class ExamsResponse(ContractModel):
    schema_version: Literal["1.0"] = "1.0"
    items: list[ExamWithBooklets]
    limit: int = Field(ge=1, le=100)
    offset: int = Field(ge=0)


class SubjectsResponse(ContractModel):
    schema_version: Literal["1.0"] = "1.0"
    items: list[SubjectWithTopics]
    limit: int = Field(ge=1, le=100)
    offset: int = Field(ge=0)


class HealthResponse(ContractModel):
    schema_version: Literal["1.0"] = "1.0"
    status: Literal["ok", "unavailable"]
    database: Literal["ok", "unavailable"]
