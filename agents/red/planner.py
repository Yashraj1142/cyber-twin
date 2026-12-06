from dataclasses import dataclass


@dataclass(frozen=True)
class AttackStep:
    step_id: str
    name: str
    action: str
    target: str
    description: str
    mitre_technique: str | None = None


@dataclass(frozen=True)
class AttackPlan:
    target: str
    steps: list[AttackStep]


class RedPlanner:
    """Creates a fixed, low-impact plan for the isolated demo target."""

    def create_plan(self, target):
        return AttackPlan(
            target=target,
            steps=[
                AttackStep(
                    step_id="RED-001", name="HTTP reconnaissance",
                    action="http_recon", target=target,
                    description="Request the demo landing page and identify its service response.",
                    mitre_technique="T1595",
                ),
                AttackStep(
                    step_id="RED-002", name="Security header review",
                    action="security_header_check", target=target,
                    description="Review common browser security headers on the landing page.",
                ),
                AttackStep(
                    step_id="RED-003", name="Demo credential audit",
                    action="auth_bruteforce", target=target,
                    description="Try only the fixed demo credentials against the local test login.",
                    mitre_technique="T1110",
                ),
                AttackStep(
                    step_id="RED-004", name="Endpoint enumeration",
                    action="endpoint_enumeration", target=target,
                    description="Check a small allowlisted set of routes and record exposed endpoints.",
                    mitre_technique="T1595",
                ),
                AttackStep(
                    step_id="RED-005",
                    name="SQL injection assessment",
                    action="sql_injection_check",
                    target=target,
                    description=(
                        "Run a bounded SQL-injection assessment against the bundled "
                        "demo search endpoint using predefined non-destructive inputs."
                    ),
                    mitre_technique="T1190",
                ),
                AttackStep(
                    step_id="RED-006",
                    name="IDOR / broken access control assessment",
                    action="access_control_check",
                    target=target,
                    description=(
                        "Check seeded demo user resources for missing object-level "
                        "authorization using predefined local object identifiers."
                    ),
                    mitre_technique="T1190",
                ),
                AttackStep(
                    step_id="RED-007",
                    name="Rate limiting assessment",
                    action="rate_limit_check",
                    target=target,
                    description=(
                        "Send a small bounded request burst to the bundled demo endpoint "
                        "and check whether throttling is enforced."
                    ),
                    mitre_technique="T1498",
                ),
            ],
        )
