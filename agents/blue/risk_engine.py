"""
Cyber-TWIN Blue Agent - Risk Assessment Engine

Calculates evidence-based risk scores for security alerts
and correlated incidents.
"""

from typing import Any, Dict


class RiskEngine:

    SEVERITY_SCORES = {
        "LOW": 25,
        "MEDIUM": 50,
        "HIGH": 75,
        "CRITICAL": 100,
    }

    def calculate(
        self,
        alert: Dict[str, Any],
        occurrence_count: int = 1,
    ) -> Dict[str, Any]:

        severity = alert.get("severity", "LOW").upper()

        severity_score = self.SEVERITY_SCORES.get(
            severity, 25
        )

        confidence = float(
            alert.get("confidence", 0.5)
        )

        confidence = max(0.0, min(confidence, 1.0))

        confidence_score = confidence * 100

        evidence_score = self._evaluate_evidence(
            alert.get("evidence", {})
        )

        recurrence_score = min(
            max(occurrence_count - 1, 0) * 10,
            100,
        )

        risk_score = round(
            severity_score * 0.50
            + confidence_score * 0.20
            + evidence_score * 0.20
            + recurrence_score * 0.10
        )

        risk_score = max(0, min(risk_score, 100))

        return {
            "risk_score": risk_score,
            "risk_level": self._risk_level(risk_score),
            "breakdown": {
                "severity_score": severity_score,
                "confidence_score": confidence_score,
                "evidence_score": evidence_score,
                "recurrence_score": recurrence_score,
            },
        }

    @staticmethod
    def _evaluate_evidence(evidence):

        score = 0

        failed_attempts = evidence.get(
            "failed_attempts", 0
        )

        unique_endpoints = evidence.get(
            "unique_endpoints", 0
        )

        total_requests = evidence.get(
            "total_requests", 0
        )

        score += min(failed_attempts * 5, 50)

        score += min(unique_endpoints * 5, 30)

        score += min(total_requests * 2, 30)

        if evidence.get("database_error") is True:
            score += 30

        if evidence.get("matched_indicators"):
            score += 20

        if evidence.get("successful_login") is True:
            score += 20

        if evidence.get("policy_allowed") is False:

            score += 20

            if evidence.get("access_granted") is True:
                score += 40

        return min(score, 100)

    @staticmethod
    def _risk_level(score):

        if score >= 85:
            return "CRITICAL"

        if score >= 65:
            return "HIGH"

        if score >= 40:
            return "MEDIUM"

        return "LOW"