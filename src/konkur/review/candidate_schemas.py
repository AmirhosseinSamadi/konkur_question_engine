"""Internal editable drafts; deliberately not an import/export contract extension."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from konkur.review.schemas import ExchangeRecord


class ExamMetadata(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    field: Literal["cs", "ce", "it"]
    level: Literal["msc", "phd"]
    year: int = Field(ge=1000, le=9999)
    booklet_type: str = Field(pattern=r"^[A-Z]$")


class CandidateDraft(ExchangeRecord):
    candidate_id: str = Field(min_length=1, max_length=500)
    number: int | None
    options: list[str] = Field(max_length=100)
    option_positions: list[int] = Field(max_length=100)

    @model_validator(mode="after")
    def slots(self):
        if len(self.options) != len(self.option_positions):
            raise ValueError("Each actual option must retain its explicit slot")
        if any(type(n) is not int or n not in range(1, 5) for n in self.option_positions):
            raise ValueError("Option slots must be 1–4; duplicates remain reviewable")
        return self


class SaveCandidate(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    revision: int = Field(ge=0)
    record: CandidateDraft
    status: Literal["draft", "needs_review", "verified"]
    reviewer: str = Field(min_length=1, max_length=100, pattern=r"\S")
    reviewer_notes: str = Field(default="", max_length=20_000)
    acknowledged_flags: bool = False
