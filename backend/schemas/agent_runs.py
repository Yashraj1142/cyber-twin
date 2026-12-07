from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Literal
from uuid import uuid4

from pydantic import BaseModel, Field, model_validator


class AgentKind(str, Enum):
    RED = "red"
    BLUE = "blue"
    PURPLE = "purple"


class AgentRunStatus(str, Enum):
    QUEUED = "queued"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"


class FindingSeverity(str, Enum):
    UNKNOWN = "unknown"
    INFO = "info"
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class FindingStatus(str, Enum):
    OBSERVED = "observed"
    CONFIRMED = "confirmed"
    MITIGATED = "mitigated"
    FALSE_POSITIVE = "false_positive"
    INFORMATIONAL = "informational"


class AgentFinding(BaseModel):
    finding_id: str = Field(min_length=1)
    kind: str = Field(min_length=1)
    title: str = Field(min_length=1)
    description: str = ""
    severity: FindingSeverity = FindingSeverity.UNKNOWN
    status: FindingStatus = FindingStatus.OBSERVED
    confidence: float | None = Field(default=None, ge=0, le=1)
    evidence: list[dict[str, Any]] = Field(default_factory=list)
    metadata: dict[str, Any] = Field(default_factory=dict)

    model_config = {"extra": "forbid"}


class AgentRunResult(BaseModel):
    schema_version: Literal["1.0"] = "1.0"
    summary: str
    findings: list[AgentFinding] = Field(default_factory=list)
    metrics: dict[str, int | float | str | bool] = Field(default_factory=dict)
    data: dict[str, Any] = Field(default_factory=dict)

    model_config = {"extra": "forbid"}


class TargetProfile(str, Enum):
    APPLICATION = "application"
    DEMO = "demo"


class AgentRunCreate(BaseModel):
    application_id: str = Field(min_length=12, max_length=12, pattern="^[a-f0-9]{12}$")
    agent: AgentKind
    target_profile: TargetProfile = TargetProfile.APPLICATION
    config: dict[str, Any] = Field(default_factory=dict)


class DigitalTwinTarget(BaseModel):
    application_id: str
    twin_id: str
    target_profile: TargetProfile = TargetProfile.APPLICATION
    # Loopback reverse-proxy URL reachable from the backend host/UI environment.
    base_url: str
    # Docker DNS URL reachable only by a trusted worker attached to network_name.
    service_url: str
    # Internal proxy address used by workers when request telemetry is needed.
    proxy_service_url: str | None = None
    application_url: str
    demo_url: str | None = None
    network_name: str | None = None
    scope: str = "uploaded-docker-twin"


@dataclass
class AgentRunContext:
    """Assessment-scoped metadata and capabilities supplied by the coordinator."""

    run_id: str
    agent: AgentKind
    assessment_id: str | None = None
    telemetry_session: Any = None
    prior_results: dict[str, Any] = field(default_factory=dict)


class AssessmentStatus(str, Enum):
    QUEUED = "queued"
    RUNNING = "running"
    COMPLETED = "completed"
    PARTIAL = "partial"
    FAILED = "failed"


class AssessmentCreate(BaseModel):
    application_id: str = Field(min_length=12, max_length=12, pattern="^[a-f0-9]{12}$")
    target_profile: TargetProfile = TargetProfile.DEMO
    agents: list[AgentKind] = Field(default_factory=lambda: [AgentKind.RED, AgentKind.BLUE, AgentKind.PURPLE], min_length=1)
    config: dict[str, dict[str, Any]] = Field(default_factory=dict)

    @model_validator(mode="after")
    def validate_agents_unique(self):
        if len(set(self.agents)) != len(self.agents):
            raise ValueError("Each agent may appear only once in an assessment")
        if AgentKind.BLUE in self.agents and AgentKind.RED not in self.agents:
            raise ValueError("Blue telemetry collection in an assessment requires a Red run to define its capture window")
        if AgentKind.PURPLE in self.agents and not {AgentKind.RED, AgentKind.BLUE}.issubset(self.agents):
            raise ValueError("Purple analysis requires both Red and Blue in the assessment")
        return self


class AgentEvent(BaseModel):
    event_id: str = Field(default_factory=lambda: uuid4().hex)
    run_id: str
    assessment_id: str | None = None
    application_id: str
    twin_id: str
    agent: AgentKind
    event_type: str
    occurred_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    message: str
    data: dict[str, Any] = Field(default_factory=dict)


class AgentRun(BaseModel):
    id: str
    application_id: str
    twin_id: str
    assessment_id: str | None = None
    target_profile: TargetProfile = TargetProfile.APPLICATION
    agent: AgentKind
    status: AgentRunStatus
    config: dict[str, Any]
    result: dict[str, Any] | None = None
    error: str | None = None
    created_at: datetime
    updated_at: datetime


class Assessment(BaseModel):
    id: str
    application_id: str
    twin_id: str
    target_profile: TargetProfile
    status: AssessmentStatus
    agent_run_ids: dict[str, str]
    results: dict[str, Any] = Field(default_factory=dict)
    error: str | None = None
    created_at: datetime
    updated_at: datetime
