def generate_recommendations(findings, mitre_coverage=None, correlations=None):

    recommendations = []

    # Reactive recommendations from detection gaps
    for finding in findings or []:
        recommendations.append({
            "finding_id": finding.get("finding_id", "UNKNOWN"),
            "category": "reactive",
            "recommendation": finding.get(
                "recommendations",
                ["Investigate the detection gap and improve the relevant security controls."]
            ),
            "validation": "Repeat the corresponding Red Team test and verify Blue detection.",
            "source": "rule_based"
        })

    # Proactive recommendations based on MITRE ATT&CK coverage
    technique_rules = {
        "T1110": {
            "name": "Brute Force",
            "recommendations": [
                "Implement account lockout or progressive delays after repeated failed login attempts.",
                "Enable rate limiting on authentication endpoints.",
                "Monitor repeated authentication failures by source IP and username.",
                "Implement multi-factor authentication for user accounts.",
                "Alert on unusual authentication patterns and repeated login failures."
            ],
            "validation": "Simulate repeated failed logins and verify rate limiting, alert generation and account protection."
        },
        "T1190": {
            "name": "Exploit Public-Facing Application",
            "recommendations": [
                "Regularly scan public-facing applications for known vulnerabilities.",
                "Apply security patches and maintain dependency updates.",
                "Deploy web application firewall protections.",
                "Monitor suspicious requests and application errors."
            ],
            "validation": "Run a controlled vulnerability assessment and verify that relevant alerts are generated."
        },
        "T1059": {
            "name": "Command and Scripting Interpreter",
            "recommendations": [
                "Monitor suspicious command and script execution.",
                "Apply least-privilege permissions to application processes.",
                "Enable endpoint detection and logging for script execution."
            ],
            "validation": "Run a controlled simulation and verify command execution telemetry and detection."
        },
        "T1046": {
            "name": "Network Service Discovery",
            "recommendations": [
                "Monitor unusual network scanning and connection patterns.",
                "Restrict unnecessary exposed services.",
                "Implement network segmentation and alert on suspicious service discovery."
            ],
            "validation": "Perform an authorized network discovery test and verify detection."
        }
    }

    seen = set()

    for technique in mitre_coverage or []:
        technique_id = technique.get("technique_id")

        if not technique_id or technique_id in seen:
            continue

        seen.add(technique_id)
        rule = technique_rules.get(technique_id)

        if rule:
            recommendations.append({
                "finding_id": None,
                "category": "proactive",
                "technique_id": technique_id,
                "technique_name": rule["name"],
                "recommendation": rule["recommendations"],
                "validation": rule["validation"],
                "source": "mitre_rule_based"
            })

    # General security hardening recommendations
    if not recommendations:
        recommendations.append({
            "finding_id": None,
            "category": "proactive",
            "recommendation": [
                "Enable centralized security logging and monitoring.",
                "Enforce least-privilege access controls.",
                "Keep application dependencies and security patches updated.",
                "Periodically validate security controls through authorized assessments."
            ],
            "validation": "Perform a security baseline assessment and verify logging, access controls and patch status.",
            "source": "baseline_rule_based"
        })

    return recommendations
