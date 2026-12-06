"""
Cyber-TWIN Blue Agent - Web Detection Rules

Detects suspicious endpoint enumeration and
SQL injection indicators in application telemetry.
"""

from collections import defaultdict, deque
from datetime import datetime, timedelta
from typing import Optional

from agents.blue.config import DetectionConfig
from agents.blue.models import SecurityEvent, SecurityAlert


class WebRules:

    def __init__(self, config: DetectionConfig):

        self.config = config
        self.request_history = defaultdict(deque)

    def analyze_all(self, event: SecurityEvent) -> list:
        if event.event_type != "http_request":
            return []

        if not isinstance(event.source_ip, str):
            return []

        if event.source_ip in {"unknown", ""}:
            return []

        alerts = []

        sql_alert = self._detect_sql_injection(event)

        if sql_alert is not None:
            alerts.append(sql_alert)

        enumeration_alert = self._detect_enumeration(event)

        if enumeration_alert is not None:
            alerts.append(enumeration_alert)

        return alerts

    def analyze(
        self,
        event: SecurityEvent,
    ) -> Optional[SecurityAlert]:

        alerts = self.analyze_all(event)

        return alerts[0] if alerts else None

    def _detect_enumeration(
        self,
        event: SecurityEvent,
    ) -> Optional[SecurityAlert]:

        path = event.metadata.get("request_path")
        status_code = event.metadata.get("status_code")

        if not isinstance(path, str) or not path:
            return None

        path = path.split("?", 1)[0]

        event_time = datetime.fromisoformat(
            event.timestamp
        )

        history = self.request_history[event.source_ip]

        history.append(
            (event_time, path, status_code, event.event_id)
        )

        cutoff = event_time - timedelta(
            seconds=self.config.enumeration_window
        )

        while history and history[0][0] < cutoff:
            history.popleft()

        unique_paths = {item[1] for item in history}

        missing_paths = {
            item[1]
            for item in history
            if item[2] == 404
        }

        if (
            len(unique_paths) <
            self.config.enumeration_threshold
        ):
            return None

        if len(missing_paths) < 2:
            return None

        return SecurityAlert(
            rule_id="BLUE-WEB-001",
            attack_type="endpoint_enumeration",
            severity="MEDIUM",
            confidence=0.75,
            source_ip=event.source_ip,
            target=event.target,
            event_id=event.event_id,
            mitre_technique="T1595",
            evidence={
                "unique_endpoints": len(unique_paths),
                "missing_endpoints": len(missing_paths),
                "request_paths": sorted(unique_paths),
                "window_seconds":
                    self.config.enumeration_window,
                "related_event_ids": [
                    item[3] for item in history
                ],
            },
        )

    def _detect_sql_injection(
        self,
        event: SecurityEvent,
    ) -> Optional[SecurityAlert]:

        indicators = event.metadata.get(
            "input_security_indicators", []
        )

        if not isinstance(indicators, list):
            return None

        known_indicators = {
            "sql_syntax_anomaly",
            "sql_comment_indicator",
            "unexpected_sql_operator",
            "unexpected_sql_keyword",
        }

        matched = sorted({
            item for item in indicators
            if isinstance(item, str)
            and item in known_indicators
        })

        if not matched:
            return None

        database_error = (
            event.metadata.get("database_error") is True
        )

        return SecurityAlert(
            rule_id="BLUE-WEB-002",
            attack_type="sql_injection_attempt",
            severity="HIGH" if database_error else "MEDIUM",
            confidence=0.85 if database_error else 0.65,
            source_ip=event.source_ip,
            target=event.target,
            event_id=event.event_id,
            mitre_technique="T1190",
            evidence={
                "matched_indicators": matched,
                "database_error": database_error,
                "request_path": event.metadata.get(
                    "request_path", "unknown"
                ),
                "related_event_ids": [event.event_id],
            },
        )