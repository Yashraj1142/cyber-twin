"""
Cyber-TWIN Blue Agent - Telemetry Collector

Validates and normalizes incoming security telemetry
using structured SecurityEvent models.
"""

from datetime import datetime, timezone
from typing import Any, Dict

from agents.blue.models import SecurityEvent


class TelemetryCollector:

    SUPPORTED_EVENT_TYPES = {
        "authentication",
        "http_request",
        "network",
        "process",
    }

    def normalize(self, raw_event: Dict[str, Any]) -> SecurityEvent:
        """Validate telemetry and create a structured event."""

        if not isinstance(raw_event, dict):
            raise ValueError("Telemetry must be a dictionary.")

        event_type = raw_event.get("event_type")

        if not isinstance(event_type, str):
            raise ValueError("Missing or invalid event_type.")

        event_type = event_type.strip().lower()

        if event_type not in self.SUPPORTED_EVENT_TYPES:
            raise ValueError(
                f"Unsupported event type: {event_type}"
            )

        metadata = raw_event.get("metadata", {})

        if not isinstance(metadata, dict):
            raise ValueError("Metadata must be a dictionary.")

        event = SecurityEvent(
            event_type=event_type,
            source_ip=raw_event.get("source_ip", "unknown"),
            target=raw_event.get("target", "unknown"),
            action=str(
                raw_event.get("action", "unknown")
            ).strip().lower(),
            status=str(
                raw_event.get("status", "unknown")
            ).strip().lower(),
            metadata=metadata.copy(),
        )

        if "event_id" in raw_event:
            event_id = raw_event["event_id"]

            if not isinstance(event_id, str) or not event_id.strip():
                raise ValueError("Invalid event ID.")

            event.event_id = event_id

        if "timestamp" in raw_event:
            event.timestamp = self._normalize_timestamp(
                raw_event["timestamp"]
            )

        return event

    def collect(self, raw_event: Dict[str, Any]) -> Dict[str, Any]:
        """Maintain compatibility with the existing pipeline."""

        return self.normalize(raw_event).to_dict()

    @staticmethod
    def _normalize_timestamp(timestamp: str) -> str:
        """Validate timestamps and convert them to UTC."""

        if not isinstance(timestamp, str):
            raise ValueError("Timestamp must be a string.")

        try:
            parsed = datetime.fromisoformat(
                timestamp.replace("Z", "+00:00")
            )

            if parsed.tzinfo is None:
                raise ValueError("Timestamp must include timezone.")

            return parsed.astimezone(timezone.utc).isoformat()

        except ValueError as exc:
            raise ValueError(
                "Invalid timezone-aware ISO timestamp."
            ) from exc