"""
Cyber-TWIN Blue Agent - Detection Configuration

Centralized settings for rule-based threat detection.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class DetectionConfig:

    # Brute-force detection
    brute_force_threshold: int = 5
    brute_force_window: int = 60

    # Suspicious successful authentication
    suspicious_login_threshold: int = 2
    suspicious_login_window: int = 60

    # Endpoint enumeration
    enumeration_threshold: int = 5
    enumeration_window: int = 60

    # Rate-limit detection
    rate_limit_threshold: int = 10
    rate_limit_window: int = 10

    # Alert suppression
    alert_cooldown: int = 60

    def __post_init__(self):
        for name, value in vars(self).items():
            if type(value) is not int or value <= 0:
                raise ValueError(
                    f"{name} must be a positive integer."
                )