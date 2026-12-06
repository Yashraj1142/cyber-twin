"""
Cyber-TWIN Blue Agent - Modular Detection Engine

Evaluates all applicable detection rules and supports
multiple alerts from a single security event.
"""

from typing import Any, Dict, List, Optional

from agents.blue.config import DetectionConfig
from agents.blue.models import SecurityEvent

from agents.blue.rules.authentication import AuthenticationRules
from agents.blue.rules.web import WebRules
from agents.blue.rules.access_control import AccessControlRules
from agents.blue.rules.rate_limit import RateLimitRules


class DetectionEngine:

    def __init__(
        self,
        brute_force_threshold: int = 5,
        brute_force_window: int = 60,
        config: Optional[DetectionConfig] = None,
    ):

        self.config = config or DetectionConfig(
            brute_force_threshold=brute_force_threshold,
            brute_force_window=brute_force_window,
        )

        self.authentication_rules = AuthenticationRules(
            self.config
        )

        self.web_rules = WebRules(self.config)

        self.access_control_rules = AccessControlRules(
            self.config
        )

        self.rate_limit_rules = RateLimitRules(
            self.config
        )

        self.rules = [
            self.authentication_rules,
            self.access_control_rules,
            self.web_rules,
            self.rate_limit_rules,
        ]

    def analyze_all(
        self,
        event,
    ) -> List[Dict[str, Any]]:

        if isinstance(event, dict):
            event = SecurityEvent(**event)

        if not isinstance(event, SecurityEvent):
            raise ValueError("Invalid security event.")

        alerts = []

        for rule in self.rules:

            if hasattr(rule, "analyze_all"):

                rule_alerts = rule.analyze_all(event)

                alerts.extend(
                    alert.to_dict()
                    for alert in rule_alerts
                )

            else:

                alert = rule.analyze(event)

                if alert is not None:
                    alerts.append(alert.to_dict())

        return alerts

    def analyze(
        self,
        event,
    ) -> Optional[Dict[str, Any]]:

        alerts = self.analyze_all(event)

        return alerts[0] if alerts else None