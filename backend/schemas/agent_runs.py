from datetime import datetime, timezone
from enum import Enum
from typing import Any
from uuid import uuid4

from pydantic import BaseModel, Field


class AgentKind(str, Enum):
    RED = "red"
    BLUE = "blue"
    PURPLE = "purple"


class AgentRunStatus(str, Enum):
    QUEUED = "queued"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"


class AgentRunCreate(BaseModel):
    application_id: str = Field(min_length=12, max_length=12, pattern="^[a-f0-9]{12}$")
    agent: AgentKind
    config: dict[str, Any] = Field(default_factory=dict)


class DigitalTwinTarget(BaseModel):
    application_id: str
    twin_id: str
    base_url: str
    network_name: str
    scope: str = "uploaded-docker-twin"


class AgentEvent(BaseModel):
    event_id: str = Field(default_factory=lambda: uuid4().hex)
    run_id: str
    agent: AgentKind
    event_type: str
    occurred_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    message: str
    data: dict[str, Any] = Field(default_factory=dict)


class AgentRun(BaseModel):
    id: str
    application_id: str
    twin_id: str
    agent: AgentKind
    status: AgentRunStatus
    config: dict[str, Any]
    result: dict[str, Any] | None = None
    error: str | None = None
    created_at: datetime
    updated_at: datetime
