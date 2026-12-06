"""
Cyber-TWIN Blue Agent - Rate Limit Detection

Detects excessive request frequency and potential
rate-limiting weaknesses.
"""

from collections import defaultdict, deque
from datetime import datetime, timedelta
from typing import Optional

from agents.blue.config import DetectionConfig
from agents.blue.models import SecurityEvent, SecurityAlert


class RateLimitRules:

    def __init__(self, config: DetectionConfig):

        self.config = config
        self.request_history = defaultdict(deque)

    def analyze(
        self,
        event: SecurityEvent,
    ) -> Optional[SecurityAlert]:

        if event.event_type != "http_request":
            return None

        if not isinstance(event.source_ip, str):
            return None

        if event.source_ip in {"unknown", ""}:
            return None

        metadata = event.metadata

        path = metadata.get("request_path")
        status_code = metadata.get("status_code")

        if not isinstance(path, str) or not path:
            return None

        if type(status_code) is not int:
            return None

        path = path.split("?", 1)[0]

        event_time = datetime.fromisoformat(
            event.timestamp
        )

        key = (event.source_ip, path)

        history = self.request_history[key]

        history.append(
            (event_time, status_code, event.event_id)
        )

        cutoff = event_time - timedelta(
            seconds=self.config.rate_limit_window
        )

        while history and history[0][0] < cutoff:
            history.popleft()

        if len(history) < self.config.rate_limit_threshold:
            return None

        blocked_requests = sum(
            1 for item in history
            if item[1] == 429
        )

        successful_requests = sum(
            1 for item in history
            if 200 <= item[1] < 300
        )

        severity = "MEDIUM"
        attack_type = "excessive_request_rate"

        if blocked_requests:
            attack_type = "rate_limit_triggered"

        elif (
            successful_requests
            >= self.config.rate_limit_threshold
            and metadata.get("rate_limit_expected") is True
        ):
            severity = "HIGH"
            attack_type = "potential_rate_limit_weakness"

        return SecurityAlert(
            rule_id="BLUE-RATE-001",
            attack_type=attack_type,
            severity=severity,
            confidence=0.80,
            source_ip=event.source_ip,
            target=event.target,
            event_id=event.event_id,
            evidence={
                "request_path": path,
                "total_requests": len(history),
                "blocked_requests": blocked_requests,
                "successful_requests": successful_requests,
                "window_seconds":
                    self.config.rate_limit_window,
                "rate_limit_observed":
                    blocked_requests > 0,
                "related_event_ids": [
                    item[2] for item in history
                ],
            },
        )