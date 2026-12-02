"""
Cyber-TWIN Blue Agent

Coordinates telemetry collection, threat detection,
and defensive response.
"""

from typing import Any, Dict

from agents.blue.collector import TelemetryCollector
from agents.blue.detector import DetectionEngine
from agents.blue.responder import ResponseEngine


class BlueAgent:
    """Main controller for the Cyber-TWIN Blue Agent."""

    def __init__(self):
        self.collector = TelemetryCollector()
        self.detector = DetectionEngine()
        self.responder = ResponseEngine()

        self.events_processed = 0
        self.alerts_generated = 0
        self.incidents_created = 0

    def process_event(self, raw_event: Dict[str, Any]) -> Dict[str, Any]:
        """
        Process one telemetry event through the complete
        Blue Agent pipeline.
        """

        event = self.collector.collect(raw_event)
        self.events_processed += 1

        alert = self.detector.analyze(event)

        result = {
            "event": event,
            "alert": alert,
            "incident": None,
        }

        if alert is not None:
            self.alerts_generated += 1

            incident = self.responder.respond(alert)
            self.incidents_created += 1

            result["incident"] = incident

        return result

    def get_status(self) -> Dict[str, Any]:
        """Return the current status of the Blue Agent."""

        return {
            "agent": "blue",
            "status": "RUNNING",
            "events_processed": self.events_processed,
            "alerts_generated": self.alerts_generated,
            "incidents_created": self.incidents_created,
        }