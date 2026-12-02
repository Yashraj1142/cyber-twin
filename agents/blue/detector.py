"""
Blue Agent - Detection Engine

Analyzes normalized telemetry events and detects suspicious
security behaviour.

Current MVP detection:
    Brute-force authentication attempts.
"""

from collections import defaultdict, deque
from datetime import datetime, timezone, timedelta
from typing import Any, Dict, Optional
from uuid import uuid4


class DetectionEngine:
    """Rule-based detection engine for the Blue Agent."""

    def __init__(
        self,
        brute_force_threshold: int = 5,
        brute_force_window: int = 60,
    ):
        self.brute_force_threshold = brute_force_threshold
        self.brute_force_window = timedelta(
            seconds=brute_force_window
        )

        # Stores failed-login timestamps grouped by source IP.
        self.failed_logins = defaultdict(deque)

    def analyze(
        self,
        event: Dict[str, Any],
    ) -> Optional[Dict[str, Any]]:
        """
        Analyze a normalized telemetry event.

        Returns:
            Security alert if malicious behaviour is detected.
            None otherwise.
        """

        if event.get("event_type") == "authentication":
            return self._detect_brute_force(event)

        return None

    def _detect_brute_force(
        self,
        event: Dict[str, Any],
    ) -> Optional[Dict[str, Any]]:
        """Detect repeated failed authentication attempts."""

        if event.get("status") != "failed":
            return None

        source_ip = event.get("source_ip", "unknown")

        event_time = datetime.fromisoformat(
            event["timestamp"]
        )

        attempts = self.failed_logins[source_ip]

        attempts.append(event_time)

        # Remove attempts that are outside our detection window.
        cutoff = event_time - self.brute_force_window

        while attempts and attempts[0] < cutoff:
            attempts.popleft()

        if len(attempts) >= self.brute_force_threshold:

            alert = {
                "alert_id": str(uuid4()),
                "timestamp": datetime.now(
                    timezone.utc
                ).isoformat(),
                "rule_id": "BLUE-AUTH-001",
                "attack_type": "brute_force",
                "severity": "HIGH",
                "confidence": 0.95,
                "source_ip": source_ip,
                "target": event.get("target", "unknown"),
                "event_id": event.get("event_id"),
                "evidence": {
                    "failed_attempts": len(attempts),
                    "window_seconds": int(
                        self.brute_force_window.total_seconds()
                    ),
                },
            }

            return alert

        return None