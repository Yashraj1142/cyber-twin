
def calculate_risk(findings):

    severity_count = {
        "critical": 0,
        "high": 0,
        "medium": 0,
        "low": 0
    }

    for finding in findings:

        severity = finding.get("severity", "low").lower()

        if severity in severity_count:
            severity_count[severity] += 1

    if severity_count["critical"] > 0:
        overall_risk = "critical"

    elif severity_count["high"] > 0:
        overall_risk = "high"

    elif severity_count["medium"] > 0:
        overall_risk = "medium"

    elif severity_count["low"] > 0:
        overall_risk = "low"

    else:
        overall_risk = "no_gaps"

    return {
        "overall_risk": overall_risk,
        "severity_distribution": severity_count
    }
