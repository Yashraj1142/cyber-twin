"""
Cyber-TWIN Blue Agent - Alert Correlation

Handles duplicate events and suppresses repeated alerts
within a configurable cooldown period.
"""

from datetime import datetime, timedelta
from typing import Any, Dict

from agents.blue.config import DetectionConfig


class AlertCorrelator:

    def __init__(self, config: DetectionConfig):

        self.config = config

        self.seen_events = set()
        self.last_alerts = {}

        self.duplicate_events = 0
        self.suppressed_alerts = 0

    def is_duplicate_event(self, event_id: str) -> bool:

        if event_id in self.seen_events:

            self.duplicate_events += 1
            return True

        self.seen_events.add(event_id)

        return False

    def should_publish(
        self,
        alert: Dict[str, Any],
        event_timestamp: str,
    ) -> bool:

        key = (
            alert["rule_id"],
            alert["source_ip"],
            alert.get("target", "unknown"),
            alert.get("attack_type"),
            alert.get("severity"),
        )

        event_time = datetime.fromisoformat(
            event_timestamp
        )

        previous_time = self.last_alerts.get(key)

        cooldown = timedelta(
            seconds=self.config.alert_cooldown
        )

        if previous_time is not None:

            if event_time - previous_time < cooldown:

                self.suppressed_alerts += 1
                return False

        self.last_alerts[key] = event_time

        return True

    def get_statistics(self) -> Dict[str, int]:

        return {
            "duplicate_events": self.duplicate_events,
            "suppressed_alerts": self.suppressed_alerts,
        }