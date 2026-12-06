from dataclasses import dataclass


@dataclass(frozen=True)
class LabObservation:
    fixture_verified: bool
    baseline_valid: bool
    observation: str
    authorization_expected: bool | None = None