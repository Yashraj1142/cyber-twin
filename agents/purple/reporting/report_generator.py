
import json
from datetime import datetime, timezone


def generate_report(
    simulation_id,
    correlations,
    findings,
    recommendations,
    risk,
    score,
    mitre_coverage
):

    report = {

        "project": "CYBER-TWIN",

        "agent": "Purple Agent",

        "simulation_id": simulation_id,

        "generated_at": datetime.now(
            timezone.utc
        ).isoformat(),

        "summary": {

            "overall_risk": risk["overall_risk"],

            "total_findings": len(findings),

            "security_score": score.get(
                "security_score"
            )

        },

        "metrics": score,

        "correlations": correlations,

        "findings": findings,

        "security_findings": risk.get("security_findings", []),

        "risk_assessment": risk,

        "recommendations": recommendations,

        "mitre_coverage": mitre_coverage

    }

    return report


def export_json_report(report, filename):

    with open(filename, "w", encoding="utf-8") as file:

        json.dump(
            report,
            file,
            indent=4
        )

    return filename
