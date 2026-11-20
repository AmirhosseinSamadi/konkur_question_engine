"""Sparse transcription, not an import/export contract or correctness certificate."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class Region(StrictModel):
    # Model-reported localization, never independently verified source boundaries.
    bbox: list[float] = Field(min_length=4, max_length=4)
    text: str | None
    uncertainty: list[str]

    @model_validator(mode="after")
    def coordinates(self):
        x0, y0, x1, y1 = self.bbox
        if not (0 <= x0 < x1 <= 1000 and 0 <= y0 < y1 <= 1000):
            raise ValueError("bbox must be ordered xyxy in normalized image coordinates 0..1000")
        return self


class Option(Region):
    slot: int | None = Field(ge=1, le=4)
    printed_marker: str | None


class Visual(Region):
    kind: Literal["formula", "table", "figure", "unreadable"]
    latex: str | None
    # Ragged rows and null cells are allowed; do not fill missing information.
    rows: list[list[str | None]] | None
    associated_option: int | None = Field(ge=1, le=4)


class Transcription(StrictModel):
    visible_question_number: str | None
    statement: Region | None
    options: list[Option]
    regions: list[Visual]
    adjacent_question_regions: list[Region]
    warnings: list[str]

    @model_validator(mode="after")
    def no_duplicate_slots(self):
        slots = [o.slot for o in self.options if o.slot is not None]
        if len(slots) != len(set(slots)):
            raise ValueError("duplicate option slots: ambiguous response requires review")
        return self
