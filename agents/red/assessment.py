from agents.red.result import SecurityOutcome, RedExecutionResult
from agents.red.observations import LabObservation


def classify_sql_lab(
    baseline_valid: bool,
    fixture_verified: bool,
    observation: str,
) -> SecurityOutcome:

    if not fixture_verified:
        return "not_applicable"

    if not baseline_valid:
        return "inconclusive"

    if observation == "synthetic_unsafe":
        return "finding"

    if observation == "synthetic_safe":
        return "passed"

    return "inconclusive"


def classify_access_control_lab(
    fixture_verified: bool,
    authorization_expected: bool | None,
    baseline_valid: bool,
    observation: str,
) -> SecurityOutcome:

    if not fixture_verified:
        return "not_applicable"

    if authorization_expected is None:
        return "inconclusive"

    if not baseline_valid:
        return "inconclusive"

    if authorization_expected is False:
        return "not_applicable"

    if observation == "synthetic_access_denied":
        return "passed"

    if observation == "synthetic_unauthorized_access":
        return "finding"

    return "inconclusive"

def classify_rate_limit_lab(
    fixture_verified: bool,
    baseline_valid: bool,
    observation: str,
) -> SecurityOutcome:

    if not fixture_verified:
        return "not_applicable"

    if not baseline_valid:
        return "inconclusive"

    if observation == "synthetic_throttling_observed":
        return "passed"

    if observation == "synthetic_policy_violation":
        return "finding"

    return "inconclusive"


def classify_lab_observation(
    assessment_id: str,
    evidence: LabObservation,
) -> SecurityOutcome:

    if assessment_id == "RED-005":
        return classify_sql_lab(
            baseline_valid=evidence.baseline_valid,
            fixture_verified=evidence.fixture_verified,
            observation=evidence.observation,
        )

    if assessment_id == "RED-006":
        return classify_access_control_lab(
            fixture_verified=evidence.fixture_verified,
            authorization_expected=evidence.authorization_expected,
            baseline_valid=evidence.baseline_valid,
            observation=evidence.observation,
        )

    if assessment_id == "RED-007":
        return classify_rate_limit_lab(
            fixture_verified=evidence.fixture_verified,
            baseline_valid=evidence.baseline_valid,
            observation=evidence.observation,
        )

    return "not_applicable"

def build_lab_result(
    step_id: str,
    action: str,
    evidence: LabObservation,
) -> RedExecutionResult:

    outcome = classify_lab_observation(
        step_id,
        evidence,
    )

    return RedExecutionResult(
        step_id=step_id,
        action=action,
        message=f"{step_id}: synthetic lab outcome={outcome}",
        success=True,
        severity="info",
        outcome=outcome,
        finding_type=(
            "synthetic_lab_finding"
            if outcome == "finding"
            else None
        ),
        data={
            "synthetic": True,
            "fixture_verified": evidence.fixture_verified,
            "baseline_valid": evidence.baseline_valid,
            "observation": evidence.observation,
            "authorization_expected": (
                evidence.authorization_expected
            ),
        },
    )