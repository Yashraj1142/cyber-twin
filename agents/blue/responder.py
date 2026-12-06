"""
Cyber-TWIN Blue Agent - Response Engine

Generates attack-specific defensive recommendations.
All responses operate in simulation mode.
"""

from datetime import datetime, timezone
from typing import Any, Dict
from uuid import uuid4


class ResponseEngine:

    SEVERITY_RISK = {
        "LOW": 25,
        "MEDIUM": 50,
        "HIGH": 75,
        "CRITICAL": 100,
    }

    ATTACK_RESPONSES = {
        "brute_force": "BLOCK_SOURCE_IP",

        "suspicious_successful_login":
            "INVESTIGATE_SESSION",

        "endpoint_enumeration":
            "MONITOR_AND_RATE_LIMIT",

        "sql_injection_attempt":
            "RESTRICT_SUSPICIOUS_REQUESTS",

        "broken_access_control":
            "RESTRICT_RESOURCE_ACCESS",

        "unauthorized_access_attempt":
            "INVESTIGATE_ACCESS_ATTEMPT",

        "excessive_request_rate":
            "APPLY_RATE_LIMIT",

        "rate_limit_triggered":
            "MONITOR_RATE_LIMIT",

        "potential_rate_limit_weakness":
            "ENFORCE_RATE_LIMIT",
    }

    def respond(
        self,
        alert: Dict[str, Any],
    ) -> Dict[str, Any]:

        if not isinstance(alert, dict):
            raise ValueError(
                "Alert must be a dictionary."
            )

        severity = alert.get(
            "severity", "LOW"
        ).upper()

        attack_type = alert.get(
            "attack_type", "unknown"
        )

        recommended_action = self._select_response(
            attack_type,
            severity,
        )

        return {
            "incident_id": str(uuid4()),

            "timestamp": datetime.now(
                timezone.utc
            ).isoformat(),

            "alert_id": alert.get("alert_id"),

            "attack_type": attack_type,

            "source_ip": alert.get(
                "source_ip", "unknown"
            ),

            "severity": severity,

            "risk_score": self.SEVERITY_RISK.get(
                severity, 25
            ),

            "status": "OPEN",

            "recommended_action":
                recommended_action,

            "response_mode": "SIMULATION",
        }

    def _select_response(
        self,
        attack_type: str,
        severity: str,
    ) -> str:

        if attack_type in self.ATTACK_RESPONSES:

            return self.ATTACK_RESPONSES[
                attack_type
            ]

        if severity == "CRITICAL":
            return "ISOLATE_TARGET"

        if severity == "HIGH":
            return "INVESTIGATE_AND_RESTRICT"

        if severity == "MEDIUM":
            return "INVESTIGATE"

        return "MONITOR"