from agents.red.result import SecurityOutcome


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