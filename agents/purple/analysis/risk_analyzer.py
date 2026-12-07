def calculate_risk(findings, red_events=None):
    severity_count = {
        "critical": 0,
        "high": 0,
        "medium": 0,
        "low": 0
    }

    for finding in findings or []:
        severity = str(finding.get("severity", "low")).lower()
        if severity in severity_count:
            severity_count[severity] += 1

    security_findings = []

    for event in red_events or []:
        details = getattr(event, "details", {}) or {}
        metadata = getattr(event, "metadata", {}) or {}
        metadata = {**details, **metadata}

        if metadata.get("assessment_outcome") != "finding":
            continue

        severity = str(getattr(event, "severity", "low") or "low").lower()

        security_findings.append({
            "finding_id": getattr(event, "finding_id", getattr(event, "event_id", "UNKNOWN")),
            "category": getattr(event, "event_type", "security_finding"),
            "severity": severity,
            "title": getattr(event, "title", "Security finding"),
            "description": getattr(event, "description", "Security weakness identified"),
            "source": "red_agent"
        })

        if severity in severity_count:
            severity_count[severity] += 1

    overall_risk = next(
        (level for level in ["critical", "high", "medium", "low"] if severity_count[level] > 0),
        "no_gaps"
    )

    return {
        "overall_risk": overall_risk,
        "severity_distribution": severity_count,
        "detection_gap_count": len(findings or []),
        "security_finding_count": len(security_findings),
        "security_findings": security_findings
    }