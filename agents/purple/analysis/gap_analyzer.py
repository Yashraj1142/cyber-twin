
def analyze_detection_gaps(correlations):

    findings = []

    for index, result in enumerate(correlations, start=1):

        status = result["detection_status"]

        if status == "detected":
            continue

        if status == "missed":

            findings.append({
                "finding_id": f"GAP-{index:03d}",
                "category": "missed_detection",
                "severity": "high",
                "title": "Attack activity was not detected",

                "description": (
                    f"Red event {result['red_event_id']} "
                    "has no corresponding Blue detection."
                ),

                "evidence": result,

                "recommendations": [
                    "Review the relevant security logs.",
                    "Check whether required telemetry is collected.",
                    "Implement or improve detection rules.",
                    "Repeat the simulation to validate detection."
                ]
            })

        elif status == "partial":

            findings.append({
                "finding_id": f"GAP-{index:03d}",
                "category": "partial_detection",
                "severity": "medium",
                "title": "Detection correlation is uncertain",

                "description": (
                    f"Red event {result['red_event_id']} "
                    "was matched heuristically to a Blue alert."
                ),

                "evidence": result,

                "recommendations": [
                    "Verify the matched Blue alert.",
                    "Add explicit event correlation IDs.",
                    "Improve event logging and correlation."
                ]
            })

    return findings
