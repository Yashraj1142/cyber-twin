from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient

from backend.agent_adapters.blue import register, run
from backend.main import app
from backend.schemas.agent_runs import AgentKind, AgentRunContext, AgentRunResult, DigitalTwinTarget
from backend.schemas.telemetry import TwinTelemetryEvent
from backend.services.agent_registry import get_agent_runner


BASE = datetime(2026, 12, 6, 12, 0, tzinfo=timezone.utc)
APPLICATION_ID = "a" * 12
TWIN_ID = "twin-demo"
ASSESSMENT_ID = "assessment-1"


def target():
    return DigitalTwinTarget(
        application_id=APPLICATION_ID,
        twin_id=TWIN_ID,
        target_profile="demo",
        base_url="http://127.0.0.1:43123/demo/",
        service_url=f"http://cybertwin-demo-{APPLICATION_ID}:3000",
        application_url="http://127.0.0.1:43123",
        demo_url="http://127.0.0.1:43123/demo/",
        network_name=f"cybertwin-{APPLICATION_ID}",
        scope="uploaded-docker-twin:demo",
    )


class FakeTelemetrySession:
    def __init__(self, events):
        self._events = events
        self.closed = False

    async def events(self):
        for event in self._events:
            yield event

    async def close(self):
        self.closed = True


def auth_event(index: int, event_id: str | None = None):
    return TwinTelemetryEvent(
        telemetry_event_id=event_id or f"telemetry-{index}",
        assessment_id=ASSESSMENT_ID,
        application_id=APPLICATION_ID,
        twin_id=TWIN_ID,
        occurred_at=BASE + timedelta(seconds=index),
        event_type="authentication",
        source="application",
        resource="/api/login",
        attributes={
            "source_ip": "10.0.0.25",
            "target": "admin",
            "action": "login",
            "status": "failed",
            "username": "admin",
        },
    )


def context(session):
    return AgentRunContext(
        run_id="blue-run-1",
        agent=AgentKind.BLUE,
        assessment_id=ASSESSMENT_ID,
        telemetry_session=session,
    )


@pytest.mark.asyncio
async def test_blue_adapter_consumes_v1_stream_and_returns_shared_result():
    emitted = []

    async def emit_event(event_type, message, data):
        emitted.append((event_type, message, data))

    result = await run(
        target(),
        {},
        emit_event,
        context(FakeTelemetrySession([auth_event(i) for i in range(5)])),
    )

    assert result["schema_version"] == "1.0"
    AgentRunResult.model_validate(result)
    assert set(result) == {"schema_version", "summary", "findings", "metrics", "data"}
    assert len(result["data"]["alerts"]) == 1
    assert len(result["data"]["incidents"]) == 1
    assert len(result["data"]["simulated_responses"]) == 1
    assert result["data"]["risk_assessment"]["incident_ids"]
    assert result["findings"][0]["finding_id"] == result["data"]["alerts"][0]["alert_id"]
    assert result["findings"][0]["evidence"][0]["telemetry_event_id"]
    assert any(item[0] == "blue.alert.created" for item in emitted)
    assert any(item[0] == "blue.response.simulated" for item in emitted)
    assert any(item[0] == "blue.risk.assessed" for item in emitted)


@pytest.mark.asyncio
async def test_blue_adapter_deduplicates_telemetry_event_id():
    duplicate = auth_event(0, "same-id")
    result = await run(
        target(),
        {},
        lambda *args: None,
        context(FakeTelemetrySession([duplicate, duplicate])),
    )

    assert result["metrics"]["events_processed"] == 1
    assert result["metrics"]["telemetry_ids_seen"] == 1


@pytest.mark.asyncio
async def test_blue_adapter_rejects_missing_telemetry_session():
    with pytest.raises(ValueError, match="TelemetrySession"):
        await run(
            target(),
            {},
            lambda *args: None,
            AgentRunContext(run_id="blue-run-1", agent=AgentKind.BLUE, assessment_id=ASSESSMENT_ID),
        )


@pytest.mark.asyncio
async def test_blue_adapter_rejects_events_outside_assessment_scope():
    invalid = auth_event(1).model_copy(update={"application_id": "b" * 12})
    emitted = []

    async def emit_event(event_type, message, data):
        emitted.append((event_type, data))

    result = await run(target(), {}, emit_event, context(FakeTelemetrySession([invalid])))

    assert result["metrics"]["invalid_telemetry_events"] == 1
    assert any(event_type == "blue.telemetry.rejected" for event_type, _data in emitted)


def test_blue_adapter_registers_with_shared_registry():
    register()
    assert get_agent_runner("blue") is not None


def test_backend_startup_registers_blue_and_requires_assessments():
    with TestClient(app) as client:
        agents = client.get("/api/v1/agents").json()
        assert "blue" in agents["available"]
        assert "blue" in agents["assessment_only"]
        assert agents["telemetry_available"] is False

        response = client.post(
            "/api/v1/agent-runs",
            json={"application_id": APPLICATION_ID, "agent": "blue"},
        )
        assert response.status_code == 409
