from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

Position = Annotated[int, Field(ge=1, le=4)]
Checksum = Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]
Calendar = Literal["solar_hijri", "gregorian"]


class ContractModel(BaseModel):
    model_config = ConfigDict(extra="forbid", from_attributes=True, allow_inf_nan=False)


class BoundingBox(ContractModel):
    """Unrotated PyMuPDF points, top-left origin, x right and y down."""

    x0: float
    y0: float
    x1: float
    y1: float

    @model_validator(mode="after")
    def ordered(self):
        if self.x1 < self.x0 or self.y1 < self.y0:
            raise ValueError("bounding box coordinates must be ordered")
        return self
