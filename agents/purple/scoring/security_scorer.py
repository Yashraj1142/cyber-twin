
def calculate_security_score(correlations):

    total = len(correlations)

    if total == 0:
        return None

    detected = sum(
        1 for item in correlations
        if item["detection_status"] == "detected"
    )

    partial = sum(
        1 for item in correlations
        if item["detection_status"] == "partial"
    )

    missed = sum(
        1 for item in correlations
        if item["detection_status"] == "missed"
    )

    detection_coverage = (
        detected / total
    ) * 100

    weighted_coverage = (
        (detected + 0.5 * partial) / total
    ) * 100

    return {
        "total_attack_events": total,
        "detected": detected,
        "partial": partial,
        "missed": missed,

        "detection_coverage": round(
            detection_coverage, 2
        ),

        "weighted_detection_coverage": round(
            weighted_coverage, 2
        ),

        "security_score": round(
            weighted_coverage, 2
        )
    }
