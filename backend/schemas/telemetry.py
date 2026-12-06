"""Normalized, assessment-scoped Digital Twin telemetry envelope."""

from datetime import datetime, timezone
from typing import Any

from pydantic import BaseModel, Field, field_validator


class TwinTelemetryEvent(BaseModel):
    telemetry_event_id: str = Field(min_length=1)
    assessment_id: str = Field(min_length=1)
    application_id: str = Field(min_length=12, max_length=12, pattern="^[a-f0-9]{12}$")
    twin_id: str = Field(min_length=1)
    occurred_at: datetime
    event_type: str = Field(min_length=1)
    source: str = Field(min_length=1)
    resource: str | None = None
    attributes: dict[str, Any] = Field(default_factory=dict)

    model_config = {"extra": "forbid"}

    @field_validator("occurred_at")
    @classmethod
    def normalize_utc(cls, value: datetime) -> datetime:
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("occurred_at must include a timezone")
        return value.astimezone(timezone.utc)
