"""
Cyber-TWIN Blue Agent - Data Models

Defines standardized data structures for telemetry,
security alerts, incidents, responses and agent state.
"""

from dataclasses import dataclass, field, asdict
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
from uuid import uuid4


def generate_id() -> str:
    return str(uuid4())


def utc_timestamp() -> str:
    return datetime.now(timezone.utc).isoformat()


@dataclass
class SecurityEvent:
    """Normalized telemetry received by the Blue Agent."""

    event_type: str
    source_ip: str = "unknown"
    target: str = "unknown"
    action: str = "unknown"
    status: str = "unknown"

    event_id: str = field(default_factory=generate_id)
    timestamp: str = field(default_factory=utc_timestamp)
    metadata: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class SecurityAlert:
    """Alert generated when suspicious activity is detected."""

    rule_id: str
    attack_type: str
    severity: str
    confidence: float
    source_ip: str

    target: str = "unknown"
    event_id: Optional[str] = None
    mitre_technique: Optional[str] = None

    alert_id: str = field(default_factory=generate_id)
    timestamp: str = field(default_factory=utc_timestamp)
    evidence: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class DefensiveResponse:
    """Controlled defensive response recommendation."""

    alert_id: str
    recommended_action: str
    source_ip: str

    response_id: str = field(default_factory=generate_id)
    timestamp: str = field(default_factory=utc_timestamp)

    response_mode: str = "SIMULATION"
    status: str = "RECOMMENDED"

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class SecurityIncident:
    """Security incident created from a detected threat."""

    alert_id: str
    attack_type: str
    source_ip: str
    severity: str
    risk_score: int
    recommended_action: str

    incident_id: str = field(default_factory=generate_id)
    timestamp: str = field(default_factory=utc_timestamp)

    status: str = "OPEN"
    response_mode: str = "SIMULATION"

    related_event_ids: List[str] = field(default_factory=list)
    
    related_alert_ids: List[str] = field(default_factory=list)

    occurrence_count: int = 1

    first_seen: str = field(default_factory=utc_timestamp)

    last_seen: str = field(default_factory=utc_timestamp)

    rule_id: str = "unknown"

    target: str = "unknown"

    evidence: Dict[str, Any] = field(default_factory=dict)

    risk_level: str = "LOW"

    risk_breakdown: Dict[str, Any] = field(
        default_factory=dict
    )

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class BlueAgentState:
    """Maintains the operational state of the Blue Agent."""

    agent: str = "blue"
    status: str = "IDLE"

    events_processed: int = 0
    alerts_generated: int = 0
    incidents_created: int = 0

    current_event: Optional[SecurityEvent] = None

    alerts: List[SecurityAlert] = field(default_factory=list)
    incidents: List[SecurityIncident] = field(default_factory=list)
    responses: List[DefensiveResponse] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)