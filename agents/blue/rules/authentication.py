"""
Cyber-TWIN Blue Agent - Authentication Detection Rules

Detects:
1. Brute-force authentication attempts.
2. Suspicious successful login after repeated failures.
"""

from collections import defaultdict, deque
from datetime import datetime, timedelta
from typing import Optional

from agents.blue.config import DetectionConfig
from agents.blue.models import SecurityEvent, SecurityAlert


class AuthenticationRules:

    def __init__(self, config: DetectionConfig):

        self.config = config

        self.failed_logins = defaultdict(deque)
        self.account_failures = defaultdict(deque)

    def analyze(
        self,
        event: SecurityEvent,
    ) -> Optional[SecurityAlert]:

        if event.event_type != "authentication":
            return None

        if event.action != "login":
            return None

        if not isinstance(event.source_ip, str):
            return None

        if event.source_ip in {"unknown", ""}:
            return None

        event_time = datetime.fromisoformat(event.timestamp)

        source = event.source_ip

        account = event.metadata.get(
            "username", event.target
        )

        if not isinstance(account, str):
            account = "unknown"

        account_key = (source, account)

        if event.status == "failed":

            self.failed_logins[source].append(
                (event_time, event.event_id)
            )

            self.account_failures[account_key].append(
                (event_time, event.event_id)
            )

            self._prune(
                self.failed_logins[source],
                event_time,
                self.config.brute_force_window,
            )

            self._prune(
                self.account_failures[account_key],
                event_time,
                self.config.suspicious_login_window,
            )

            return self._detect_brute_force(event)

        if event.status in {"success", "successful"}:

            self._prune(
                self.account_failures[account_key],
                event_time,
                self.config.suspicious_login_window,
            )

            alert = self._detect_suspicious_login(
                event, account_key
            )

            self.account_failures.pop(account_key, None)

            return alert

        return None

    @staticmethod
    def _prune(history, event_time, window):

        cutoff = event_time - timedelta(seconds=window)

        while history and history[0][0] < cutoff:
            history.popleft()

    def _detect_brute_force(
        self,
        event: SecurityEvent,
    ) -> Optional[SecurityAlert]:

        attempts = self.failed_logins[event.source_ip]

        if len(attempts) < self.config.brute_force_threshold:
            return None

        return SecurityAlert(
            rule_id="BLUE-AUTH-001",
            attack_type="brute_force",
            severity="HIGH",
            confidence=0.95,
            source_ip=event.source_ip,
            target=event.target,
            event_id=event.event_id,
            mitre_technique="T1110",
            evidence={
                "failed_attempts": len(attempts),
                "window_seconds":
                    self.config.brute_force_window,
                "related_event_ids": [
                    item[1] for item in attempts
                ],
            },
        )

    def _detect_suspicious_login(
        self,
        event: SecurityEvent,
        account_key,
    ) -> Optional[SecurityAlert]:

        if account_key[1] in {"unknown", ""}:
            return None

        attempts = self.account_failures[account_key]

        if len(attempts) < self.config.suspicious_login_threshold:
            return None

        return SecurityAlert(
            rule_id="BLUE-AUTH-002",
            attack_type="suspicious_successful_login",
            severity="MEDIUM",
            confidence=0.70,
            source_ip=event.source_ip,
            target=event.target,
            event_id=event.event_id,
            mitre_technique="T1110",
            evidence={
                "failed_attempts": len(attempts),
                "successful_login": True,
                "username": account_key[1],
                "window_seconds":
                    self.config.suspicious_login_window,
                "related_event_ids": [
                    item[1] for item in attempts
                ] + [event.event_id],
            },
        )