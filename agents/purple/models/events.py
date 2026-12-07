
from typing import Optional, Dict, Any
from pydantic import BaseModel, Field


class SecurityEvent(BaseModel):
    event_id: str
    simulation_id: str

    event_type: Optional[str] = None
    activity: Optional[str] = None

    technique_id: Optional[str] = None

    timestamp: Optional[str] = None

    asset_id: Optional[str] = None
    target: Optional[str] = None

    status: Optional[str] = "executed"

    related_red_event_id: Optional[str] = None
    correlation_id: Optional[str] = None

    severity: Optional[str] = None

    details: Dict[str, Any] = Field(default_factory=dict)

    class Config:
        extra = "allow"


class PurpleAnalysisRequest(BaseModel):
    simulation_id: str

    red_events: list[SecurityEvent] = Field(
        default_factory=list
    )

    blue_events: list[SecurityEvent] = Field(
        default_factory=list
    )

    include_ai_recommendations: bool = True
