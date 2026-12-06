"""Pluggable source for structured events emitted by an isolated Digital Twin."""

from typing import AsyncIterator, Protocol

from backend.schemas.agent_runs import DigitalTwinTarget
from backend.schemas.telemetry import TwinTelemetryEvent


class TelemetrySession(Protocol):
    """Single-consumer stream Blue drains until the coordinator closes it."""

    def events(self) -> AsyncIterator[TwinTelemetryEvent]: ...
    async def close(self) -> None: ...


class TwinTelemetryProvider(Protocol):
    async def start_session(self, target: DigitalTwinTarget, assessment_id: str) -> TelemetrySession: ...


_provider: TwinTelemetryProvider | None = None


def register_telemetry_provider(provider: TwinTelemetryProvider) -> None:
    global _provider
    _provider = provider


def get_telemetry_provider() -> TwinTelemetryProvider | None:
    return _provider


def telemetry_available() -> bool:
    return _provider is not None
