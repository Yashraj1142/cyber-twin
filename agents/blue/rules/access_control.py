"""
Cyber-TWIN Blue Agent - Access Control Detection

Detects unauthorized resource access attempts
and potential broken access control incidents.
"""

from typing import Optional

from agents.blue.config import DetectionConfig
from agents.blue.models import SecurityEvent, SecurityAlert


class AccessControlRules:

    def __init__(self, config: DetectionConfig):

        self.config = config

    def analyze(
        self,
        event: SecurityEvent,
    ) -> Optional[SecurityAlert]:

        if event.event_type != "http_request":
            return None

        metadata = event.metadata

        user_id = metadata.get("user_id")
        resource_id = metadata.get("resource_id")
        owner_id = metadata.get("resource_owner_id")

        policy_allowed = metadata.get("policy_allowed")
        access_granted = metadata.get("access_granted")

        if any(
            value is None or value == ""
            for value in (
                user_id,
                resource_id,
                owner_id,
            )
        ):
            return None

        # Require explicit authorization evidence.
        if type(policy_allowed) is not bool:
            return None

        if type(access_granted) is not bool:
            return None

        # Legitimate access, including shared resources.
        if policy_allowed:
            return None

        # Access violates the expected security policy.
        severity = "HIGH" if access_granted else "MEDIUM"

        attack_type = (
            "broken_access_control"
            if access_granted
            else "unauthorized_access_attempt"
        )

        return SecurityAlert(
            rule_id="BLUE-ACCESS-001",
            attack_type=attack_type,
            severity=severity,
            confidence=0.90 if access_granted else 0.75,
            source_ip=event.source_ip,
            target=event.target,
            event_id=event.event_id,
            evidence={
                "user_id": user_id,
                "resource_id": resource_id,
                "resource_owner_id": owner_id,
                "cross_user_access": user_id != owner_id,
                "policy_allowed": policy_allowed,
                "access_granted": access_granted,
                "request_path": metadata.get(
                    "request_path", "unknown"
                ),
                "status_code": metadata.get("status_code"),
                "related_event_ids": [event.event_id],
            },
        )