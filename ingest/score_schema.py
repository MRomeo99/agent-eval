"""Pydantic models for Langfuse score records ingested into DuckDB."""

from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, Field, field_validator


class ScoreRecord(BaseModel):
    score_id: str
    trace_id: str
    observation_id: str | None = None
    score_name: str
    score_value: Annotated[float, Field(ge=0.0, le=1.0)]
    score_type: str = "NUMERIC"
    client_id: str
    industry: str
    question_category: str
    model_name: str | None = None
    source_types: list[str] = Field(default_factory=list)
    created_at: datetime

    @field_validator("score_value")
    @classmethod
    def validate_score_range(cls, v: float) -> float:
        if not (0.0 <= v <= 1.0):
            raise ValueError(f"score_value must be in [0, 1], got {v}")
        return v
