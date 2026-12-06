"""
Cyber-TWIN Blue Agent - Incident Manager

Groups related security alerts into incidents
and maintains their supporting evidence.
"""

from copy import deepcopy
from datetime import datetime, timedelta
from typing import Any, Dict, List

from agents.blue.models import SecurityIncident
from agents.blue.responder import ResponseEngine


class IncidentManager:

    SEVERITY_ORDER = {
        "LOW": 1,
        "MEDIUM": 2,
        "HIGH": 3,
        "CRITICAL": 4,
    }

    def __init__(self, correlation_window=300):

        self.correlation_window = timedelta(
            seconds=correlation_window
        )

        self.incidents = {}
        self.active_incidents = {}

        self.responder = ResponseEngine()

    def process_alert(
        self,
        alert: Dict[str, Any],
        event_timestamp: str,
    ) -> Dict[str, Any]:

        key = (
            alert["rule_id"],
            alert["source_ip"],
            alert.get("target", "unknown"),
        )

        incident_id = self.active_incidents.get(key)

        if incident_id is not None:

            incident = self.incidents[incident_id]

            elapsed = (
                datetime.fromisoformat(event_timestamp)
                - datetime.fromisoformat(incident.last_seen)
            )

            if (
                incident.status == "OPEN"
                and timedelta(0) <= elapsed
                <= self.correlation_window
            ):

                return self._update_incident(
                    incident,
                    alert,
                    event_timestamp,
                )

        return self._create_incident(
            key,
            alert,
            event_timestamp,
        )

    def _create_incident(
        self,
        key,
        alert,
        event_timestamp,
    ):

        response = self.responder.respond(alert)

        incident = SecurityIncident(
            incident_id=response["incident_id"],
            alert_id=alert["alert_id"],
            attack_type=alert["attack_type"],
            source_ip=alert["source_ip"],
            severity=alert["severity"],
            risk_score=response["risk_score"],
            recommended_action=response[
                "recommended_action"
            ],
            rule_id=alert["rule_id"],
            target=alert.get("target", "unknown"),
            first_seen=event_timestamp,
            last_seen=event_timestamp,
            related_alert_ids=[alert["alert_id"]],
            related_event_ids=self._get_event_ids(alert),
            evidence=deepcopy(alert.get("evidence", {})),
        )

        self.incidents[incident.incident_id] = incident

        self.active_incidents[key] = incident.incident_id

        return incident.to_dict()

    def _update_incident(
        self,
        incident,
        alert,
        event_timestamp,
    ):

        if alert["alert_id"] in incident.related_alert_ids:
            return incident.to_dict()

        incident.occurrence_count += 1

        incident.last_seen = event_timestamp

        incident.related_alert_ids.append(
            alert["alert_id"]
        )

        for event_id in self._get_event_ids(alert):

            if event_id not in incident.related_event_ids:

                incident.related_event_ids.append(
                    event_id
                )

        incident.evidence.update(
            deepcopy(alert.get("evidence", {}))
        )

        if (
            self.SEVERITY_ORDER.get(alert["severity"], 0)
            > self.SEVERITY_ORDER.get(
                incident.severity, 0
            )
        ):

            response = self.responder.respond(alert)

            incident.severity = alert["severity"]

            incident.risk_score = response["risk_score"]

            incident.attack_type = alert["attack_type"]

            incident.recommended_action = response[
                "recommended_action"
            ]

        return incident.to_dict()

    @staticmethod
    def _get_event_ids(alert):

        event_ids = alert.get(
            "evidence", {}
        ).get("related_event_ids", [])

        result = list(dict.fromkeys(event_ids))

        event_id = alert.get("event_id")

        if event_id and event_id not in result:

            result.append(event_id)

        return result

    def get_incidents(self) -> List[Dict[str, Any]]:

        return [
            incident.to_dict()
            for incident in self.incidents.values()
        ]

    def get_incident(self, incident_id):

        incident = self.incidents.get(incident_id)

        return incident.to_dict() if incident else None

    def close_incident(self, incident_id) -> bool:

        incident = self.incidents.get(incident_id)

        if incident is None:
            return False

        incident.status = "CLOSED"

        return True