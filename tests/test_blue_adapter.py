from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

import pytest

from backend.agent_adapters.blue import run


BASE = datetime(2026, 12, 6, 12, 0, tzinfo=timezone.utc)


@dataclass
class FakeTelemetryEvent:
    telemetry_event_id: str
    event_type: str
    occurred_at: str
    source: str
    target: str
    details: dict


class FakeTelemetrySession:
    def __init__(self, events):
        self._events = events

    async def events(self):
        for event in self._events:
            yield event


@dataclass
class FakeContext:
    assessment_id: str
    telemetry_session: FakeTelemetrySession
    config: dict
    emit_event: object
    target: object = None


def auth_event(index: int, event_id: str | None = None):
    return FakeTelemetryEvent(
        telemetry_event_id=event_id or f"telemetry-{index}",
        event_type="authentication",
        occurred_at=(BASE + timedelta(seconds=index)).isoformat(),
        source="10.0.0.25",
        target="admin",
        details={"action": "login", "status": "failed", "username": "admin"},
    )


@pytest.mark.asyncio
async def test_blue_adapter_consumes_stream_and_returns_v1_shape():
    emitted = []

    async def emit_event(event_type, message, data):
        emitted.append((event_type, message, data))

    context = FakeContext(
        assessment_id="assessment-1",
        telemetry_session=FakeTelemetrySession([auth_event(i) for i in range(5)]),
        config={},
        emit_event=emit_event,
    )

    result = await run(context)

    assert result["schema_version"] == "1"
    assert set(result) == {"schema_version", "summary", "findings", "metrics", "data"}
    assert len(result["data"]["alerts"]) == 1
    assert len(result["data"]["incidents"]) == 1
    assert len(result["data"]["simulated_responses"]) == 1
    assert result["data"]["risk_assessment"]["incident_count"] == 1
    assert any(item[0] == "blue.alert.created" for item in emitted)
    assert any(item[0] == "blue.response.simulated" for item in emitted)


@pytest.mark.asyncio
async def test_blue_adapter_deduplicates_telemetry_event_id():
    duplicate = auth_event(0, "same-id")
    context = FakeContext(
        assessment_id="assessment-2",
        telemetry_session=FakeTelemetrySession([duplicate, duplicate]),
        config={},
        emit_event=lambda *args: None,
    )

    result = await run(context)

    assert result["metrics"]["events_processed"] == 1
    assert result["metrics"]["telemetry_ids_seen"] == 1


@pytest.mark.asyncio
async def test_blue_adapter_rejects_missing_telemetry_session():
    class NoTelemetry:
        assessment_id = "assessment-3"

    with pytest.raises(ValueError, match="TelemetrySession"):
        await run(NoTelemetry())
