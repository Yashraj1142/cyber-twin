from dataclasses import dataclass, field
from typing import Any, Literal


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