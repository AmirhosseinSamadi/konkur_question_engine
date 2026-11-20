from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class ContentEdit(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    revision: int = Field(ge=0)
    reviewer: str = Field(min_length=1, max_length=100, pattern=r"\S")


class CropRequest(ContentEdit):
    source: str
    x: int = Field(ge=0)
    y: int = Field(ge=0)
    width: int = Field(ge=1)
    height: int = Field(ge=1)
    alt: str = Field(default="", max_length=500)
    purpose: Literal["figure"] = "figure"


class ContentMetadata(ContentEdit):
    course: str | None = Field(default=None, pattern=r"^[a-z0-9_-]+$")
    lang: Literal["english"] | None = None


class AltRequest(ContentEdit):
    alt: str = Field(max_length=500)


class PassageRequest(ContentEdit):
    text: str | None = Field(max_length=200_000)
    status: Literal["draft", "verified"] = "draft"
    notes: str = Field(default="", max_length=20_000)


class PackageRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    mode: Literal["draft", "reviewed", "complete"] = "draft"
