from collections import Counter

from agents.red.result import RedExecutionResult


def build_shared_result(
    results: list[RedExecutionResult],
) -> dict:

    outcomes = Counter(
        result.outcome for result in results
    )

    findings = [
        {
            "finding_id": result.step_id,
            "kind": result.finding_type or result.action,
            "title": result.finding_type or result.action.replace("_", " ").title(),
            "description": result.message,
            "severity": result.severity,
            "status": "observed",
            "evidence": [{"step_id": result.step_id, **result.data}],
            "metadata": {"action": result.action, "assessment_outcome": result.outcome},
        }
        for result in results
        if result.outcome == "finding" and not result.data.get("synthetic", False)
    ]

    return {
        "schema_version": "1.0",
        "summary": (
            f"Red recorded {len(results)} assessment results. "
            f"{outcomes['error']} errors, "
            f"{outcomes['inconclusive']} inconclusive, "
            f"{outcomes['not_applicable']} not applicable."
        ),
        "findings": findings,
        "metrics": {
            "results_recorded": len(results),
            "passed": outcomes["passed"],
            "errors": outcomes["error"],
            "inconclusive": outcomes["inconclusive"],
            "not_applicable": outcomes["not_applicable"],
            "not_evaluated": outcomes["not_evaluated"],
            "finding_outcomes": outcomes["finding"],
        },
        "data": {
            "results": [
                result.to_dict()
                for result in results
            ],
        },
    }
