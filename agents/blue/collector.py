"""
Blue Agent - Telemetry Collector

Receives security telemetry from the Digital Twin and converts
incoming events into a standard format for the detection engine.
"""

from datetime import datetime, timezone
from typing import Any, Dict
from uuid import uuid4


class TelemetryCollector:
    """Collects and normalizes telemetry for the Blue Agent."""

    SUPPORTED_EVENT_TYPES = {
        "authentication",
        "http_request",
        "network",
        "process",
    }

    def collect(self, raw_event: Dict[str, Any]) -> Dict[str, Any]:
        """
        Validate and normalize a raw telemetry event.

        Args:
            raw_event: Event received from the Digital Twin.

        Returns:
            A normalized security event.

        Raises:
            ValueError: If the event is invalid.
        """

        if not isinstance(raw_event, dict):
            raise ValueError("Telemetry event must be a dictionary.")

        event_type = raw_event.get("event_type")

        if not event_type:
            raise ValueError("Telemetry event is missing 'event_type'.")

        if event_type not in self.SUPPORTED_EVENT_TYPES:
            raise ValueError(
                f"Unsupported event type: {event_type}"
            )

        normalized_event = {
            "event_id": raw_event.get(
                "event_id",
                str(uuid4())
            ),
            "timestamp": raw_event.get(
                "timestamp",
                datetime.now(timezone.utc).isoformat()
            ),
            "event_type": event_type,
            "source_ip": raw_event.get("source_ip", "unknown"),
            "target": raw_event.get("target", "unknown"),
            "action": raw_event.get("action", "unknown"),
            "status": raw_event.get("status", "unknown"),
            "metadata": raw_event.get("metadata", {}),
        }

        return normalized_event


if __name__ == "__main__":
    collector = TelemetryCollector()

    # Simulated telemetry from the Digital Twin.
    sample_event = {
        "event_type": "authentication",
        "source_ip": "192.168.1.50",
        "target": "admin",
        "action": "login",
        "status": "failed",
        "metadata": {
            "username": "admin"
        },
    }

    event = collector.collect(sample_event)

    print("Normalized Blue Agent Event")
    print("-" * 40)

    for key, value in event.items():
        print(f"{key}: {value}")