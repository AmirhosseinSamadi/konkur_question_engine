"""Future Question API v1 contract. No question endpoint is exposed in Phase 1."""

from typing import Annotated, Literal
from uuid import UUID

from pydantic import AwareDatetime, Field, model_validator

from konkur.schemas.common import BoundingBox, Calendar, Checksum, ContractModel, Position


class ExamRead(ContractModel):
    id: UUID
    year: int = Field(gt=0)
    calendar: Calendar
    field: str
    level: str
    organizer: str
    title: str


class BookletRead(ContractModel):
    id: UUID
    code: str
    title: str


class TopicRead(ContractModel):
    id: UUID
    code: str
    name_fa: str


class SubjectRead(ContractModel):
    id: UUID
    code: str
    name_fa: str
    name_en: str | None = None


class PageReference(ContractModel):
    extraction_page_id: UUID
    page_number: int = Field(ge=1)
    bbox: BoundingBox | None = None


class SourceReference(ContractModel):
    source_document_id: UUID
    extraction_run_id: UUID
    sha256: Checksum
    pages: list[PageReference] = Field(min_length=1)
    coordinate_system: Literal["pymupdf_unrotated_points_top_left"] = (
        "pymupdf_unrotated_points_top_left"
    )

    @model_validator(mode="after")
    def page_order(self):
        numbers = [page.page_number for page in self.pages]
        if numbers != sorted(set(numbers)):
            raise ValueError("source pages must be unique and in document order")
        if len({page.extraction_page_id for page in self.pages}) != len(self.pages):
            raise ValueError("extraction page references must be unique")
        return self


class OptionRead(ContractModel):
    position: Position
    original_label: str = Field(min_length=1)
    content_markdown: str = Field(min_length=1)


class MediaAsset(ContractModel):
    id: UUID
    kind: Literal["image", "formula", "diagram"]
    uri: str = Field(min_length=1)
    media_type: str = Field(min_length=1)
    sha256: Checksum
    alt_text: str | None = None
    option_position: Position | None = None
    source_page: PageReference


class OfficialAnswer(ContractModel):
    status: Literal["unmatched", "official", "disputed", "withdrawn"]
    option_position: Position | None = None
    source_reference: SourceReference | None = None
    verified_by: str | None = Field(default=None, min_length=1)
    verified_at: AwareDatetime | None = None

    @model_validator(mode="after")
    def evidence(self):
        if self.status == "official" and any(
            value is None
            for value in (
                self.option_position,
                self.source_reference,
                self.verified_by,
                self.verified_at,
            )
        ):
            raise ValueError(
                "official answers require an option, provenance, and human verification"
            )
        if self.status == "unmatched" and self.option_position is not None:
            raise ValueError("unmatched answers cannot assert an option")
        return self


class ReviewStatus(ContractModel):
    status: Literal["pending", "approved", "rejected"]
    reviewer: str | None = Field(default=None, min_length=1)
    reviewed_at: AwareDatetime | None = None
    notes: str | None = None

    @model_validator(mode="after")
    def approval(self):
        if self.status == "approved" and (self.reviewer is None or self.reviewed_at is None):
            raise ValueError("approval requires a reviewer and timestamp")
        return self


class QuestionV1(ContractModel):
    schema_version: Literal["1.0"] = "1.0"
    id: UUID
    exam: ExamRead
    booklet: BookletRead
    question_number: int = Field(gt=0)
    original_number: str = Field(min_length=1)
    subject: SubjectRead
    topics: list[TopicRead] = Field(default_factory=list)
    content_markdown: str = Field(min_length=1)
    options: Annotated[list[OptionRead], Field(min_length=4, max_length=4)]
    media_assets: list[MediaAsset] = Field(default_factory=list)
    official_answer: OfficialAnswer
    source_reference: SourceReference
    review: ReviewStatus
    created_at: AwareDatetime

    @model_validator(mode="after")
    def option_order(self):
        if [option.position for option in self.options] != [1, 2, 3, 4]:
            raise ValueError("options must be ordered with positions exactly 1, 2, 3, 4")
        return self
