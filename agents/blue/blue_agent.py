"""
Cyber-TWIN Blue Agent - Main Controller

Coordinates telemetry collection, threat detection,
alert suppression, incident correlation, risk assessment
and simulated defensive responses.
"""

from typing import Any, Dict, Optional

from agents.blue.config import DetectionConfig
from agents.blue.collector import TelemetryCollector
from agents.blue.detector import DetectionEngine
from agents.blue.responder import ResponseEngine
from agents.blue.correlator import AlertCorrelator
from agents.blue.incident_manager import IncidentManager
from agents.blue.risk_engine import RiskEngine
from agents.blue.models import DefensiveResponse


class BlueAgent:

    def __init__(
        self,
        config: Optional[DetectionConfig] = None,
    ):

        self.config = config or DetectionConfig()

        self.collector = TelemetryCollector()

        self.detector = DetectionEngine(
            config=self.config
        )

        self.responder = ResponseEngine()

        self.correlator = AlertCorrelator(
            self.config
        )

        self.incident_manager = IncidentManager()

        self.risk_engine = RiskEngine()

        self.events_processed = 0
        self.alerts_generated = 0
        self.incidents_created = 0
        self.detections_total = 0

        self.alerts = []
        self.responses = []

    def process_event(
        self,
        raw_event: Dict[str, Any],
    ) -> Dict[str, Any]:

        event = self.collector.normalize(raw_event)

        result = {
            "event": event.to_dict(),
            "duplicate": False,
            "alert": None,
            "incident": None,
            "alerts": [],
            "incidents": [],
            "responses": [],
        }

        # Prevent duplicate event processing.
        if self.correlator.is_duplicate_event(
            event.event_id
        ):

            result["duplicate"] = True

            return result

        self.events_processed += 1

        # Evaluate all applicable detection rules.
        detected_alerts = self.detector.analyze_all(
            event
        )

        self.detections_total += len(detected_alerts)

        for alert in detected_alerts:

            previous_count = len(
                self.incident_manager.incidents
            )

            # Preserve evidence even if the alert
            # is later suppressed.
            incident = (
                self.incident_manager.process_alert(
                    alert,
                    event.timestamp,
                )
            )

            is_new_incident = (
                len(self.incident_manager.incidents)
                > previous_count
            )

            if is_new_incident:
                self.incidents_created += 1

            # Calculate evidence-based risk.
            risk_input = {
                **alert,
                "severity": incident["severity"],
                "evidence": incident["evidence"],
            }

            risk = self.risk_engine.calculate(
                risk_input,
                occurrence_count=incident[
                    "occurrence_count"
                ],
            )

            stored_incident = (
                self.incident_manager.incidents[
                    incident["incident_id"]
                ]
            )

            stored_incident.risk_score = (
                risk["risk_score"]
            )

            stored_incident.risk_level = (
                risk["risk_level"]
            )

            stored_incident.risk_breakdown = (
                risk["breakdown"].copy()
            )

            incident = stored_incident.to_dict()

            result["incidents"].append(incident)

            # Suppress repeated alert publication.
            should_publish = (
                self.correlator.should_publish(
                    alert,
                    event.timestamp,
                )
            )

            if not should_publish:
                continue

            self.alerts_generated += 1

            self.alerts.append(alert)

            result["alerts"].append(alert)

            response = DefensiveResponse(
                alert_id=alert["alert_id"],
                source_ip=alert["source_ip"],
                recommended_action=incident[
                    "recommended_action"
                ],
            ).to_dict()

            self.responses.append(response)

            result["responses"].append(response)

        # Preserve the original single-alert interface.
        if result["alerts"]:
            result["alert"] = result["alerts"][0]

        if result["incidents"]:
            result["incident"] = result["incidents"][0]

        return result

    def get_status(self) -> Dict[str, Any]:

        return {
            "agent": "blue",
            "status": "RUNNING",
            "events_processed": self.events_processed,
            "detections_total": self.detections_total,
            "alerts_generated": self.alerts_generated,
            "incidents_created": self.incidents_created,
            "responses_generated": len(self.responses),
            **self.correlator.get_statistics(),
        }

    def get_alerts(self):

        return self.alerts.copy()

    def get_incidents(self):

        return self.incident_manager.get_incidents()

    def get_responses(self):

        return self.responses.copy()