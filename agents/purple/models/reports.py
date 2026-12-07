
from typing import Dict, Any, List
from pydantic import BaseModel, Field


class PurpleReport(BaseModel):
    analysis_id: str
    simulation_id: str

    overall_risk: str

    security_score: float

    metrics: Dict[str, Any] = Field(
        default_factory=dict
    )

    findings: List[Dict[str, Any]] = Field(
        default_factory=list
    )

    recommendations: List[Dict[str, Any]] = Field(
        default_factory=list
    )

    mitre_coverage: List[Dict[str, Any]] = Field(
        default_factory=list
    )
