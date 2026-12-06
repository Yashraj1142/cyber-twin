from collections import Counter

from agents.red.result import RedExecutionResult


def build_shared_result(
    results: list[RedExecutionResult],
) -> dict:

    outcomes = Counter(
        result.outcome for result in results
    )

    return {
        "schema_version": "1.0",
        "summary": (
            f"Red recorded {len(results)} assessment results. "
            f"{outcomes['error']} errors, "
            f"{outcomes['inconclusive']} inconclusive, "
            f"{outcomes['not_applicable']} not applicable."
        ),
        "findings": [],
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