"""Owner-selected percentages for presenting a private photo without altering its bytes."""

from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import SmallInteger
from sqlalchemy.orm import Mapped, mapped_column


class PhotoFrame(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, frozen=True)

    x: int = Field(ge=0, le=100)
    y: int = Field(ge=0, le=100)


FRAME_CONSTRAINT = (
    "(frame_x IS NULL AND frame_y IS NULL) OR "
    "(frame_x IS NOT NULL AND frame_y IS NOT NULL "
    "AND frame_x BETWEEN 0 AND 100 AND frame_y BETWEEN 0 AND 100)"
)


class PhotoFrameMixin:
    frame_x: Mapped[int | None] = mapped_column(SmallInteger)
    frame_y: Mapped[int | None] = mapped_column(SmallInteger)

    @property
    def frame(self) -> PhotoFrame | None:
        if self.frame_x is None or self.frame_y is None:
            return None
        return PhotoFrame(x=self.frame_x, y=self.frame_y)

    @frame.setter
    def frame(self, value: PhotoFrame | None) -> None:
        self.frame_x = value.x if value is not None else None
        self.frame_y = value.y if value is not None else None
