"""Small typed public historical facts; no raw source payload or internal keys."""

from datetime import date
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict


class HistoricalModelNumberResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    code: str
    scope: Literal["model_family", "execution"]


class HistoricalPeriodResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    start: date | None
    end: date | None
    precision: str | None
    display_text: str | None


class HistoricalTradeArticleResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    code: str
    scope: Literal["model_family", "execution"]
    period: HistoricalPeriodResponse | None


class MatchedExecutionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    name: str
