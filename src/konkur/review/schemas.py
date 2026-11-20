from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class ExchangeRecord(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    field: str
    level: str
    year: int
    number: int
    chapter: str | None
    text: str = Field(max_length=200_000)
    code: str | None = Field(default=None, max_length=100_000)
    options: list[str] = Field(min_length=4, max_length=4)
    answer: int | list[int] | None
    key_status: Literal["official", "independent", "conflict", "unresolved"]
    explanation: str | None = Field(default=None, max_length=200_000)
    note: str | None = Field(default=None, max_length=100_000)
    ctx: str | None = Field(default=None, max_length=200_000)
    images: list[str]


class SaveReview(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    revision: int = Field(ge=0)
    record: ExchangeRecord
    status: Literal["draft", "verified", "needs_review"]
    reviewer: str = Field(min_length=1, max_length=100, pattern=r"\S")
    reviewer_notes: str = Field(default="", max_length=20_000)
    acknowledged_flags: bool = False


class ExportRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    mode: Literal["reviewed", "complete"] = "reviewed"
