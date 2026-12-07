
from typing import Optional, List, Dict, Any
from pydantic import BaseModel, Field


class SecurityFinding(BaseModel):
    finding_id: str

    category: str
    severity: str

    title: str
    description: str

    technique_id: Optional[str] = None
    technique_name: Optional[str] = None

    red_event_ids: List[str] = Field(
        default_factory=list
    )

    evidence: Dict[str, Any] = Field(
        default_factory=dict
    )

    recommendations: List[str] = Field(
        default_factory=list
    )
