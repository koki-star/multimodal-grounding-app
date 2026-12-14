from typing import Literal

from pydantic import BaseModel, Field


class GroundedBox(BaseModel):
    label: str
    # [ymin, xmin, ymax, xmax] on a 0 to 1000 scale
    box_2d: list[int] = Field(min_length=4, max_length=4)
    severity: Literal["LOW", "MEDIUM", "HIGH"] = "MEDIUM"


class StreamEvent(BaseModel):
    event: Literal["transcript", "text", "box", "metrics", "error", "done"]
    data: dict
