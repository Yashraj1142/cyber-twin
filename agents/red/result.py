from dataclasses import dataclass, field
from typing import Any, Literal
from dataclasses import asdict

SecurityOutcome = Literal[
    "passed",
    "finding",
    "inconclusive",
    "not_applicable",
    "error",
    "not_evaluated",
]


@dataclass(frozen=True)
class RedExecutionResult:
    step_id: str
    action: str
    message: str
    success: bool = True
    severity: str = "info"
    finding_type: str | None = None
    data: dict[str, Any] = field(default_factory=dict)
    outcome: SecurityOutcome = "not_evaluated"
    
    def __post_init__(self):
        valid_outcomes = {
            "passed",
            "finding",
            "inconclusive",
            "not_applicable",
            "error",
            "not_evaluated",
        }

        valid_severities = {
            "info",
            "low",
            "medium",
            "high",
            "critical",
        }

        if self.outcome not in valid_outcomes:
            raise ValueError("Invalid security outcome")

        if self.severity not in valid_severities:
            raise ValueError("Invalid severity")

        if not isinstance(self.data, dict):
            raise TypeError("Result data must be a dictionary")


    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

def build_error_result(
    step_id: str,
    action: str,
    reason: str,
) -> RedExecutionResult:

    return RedExecutionResult(
        step_id=step_id,
        action=action,
        message=f"{step_id}: assessment could not complete",
        success=False,
        severity="info",
        outcome="error",
        data={
            "reason": reason,
            "assessment_completed": False,
        },
    )