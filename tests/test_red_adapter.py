import json

from agents.red.integration import build_shared_result
from agents.red.result import RedExecutionResult
from backend.schemas.agent_runs import AgentRunResult


def test_red_shared_result_contract():

    results = [
        RedExecutionResult(
            step_id="RED-001",
            action="http_recon",
            message="Synthetic observation",
            outcome="not_evaluated",
        ),
        RedExecutionResult(
            step_id="RED-005",
            action="sql_injection_check",
            message="Fixture unavailable",
            outcome="not_applicable",
        ),
    ]

    payload = build_shared_result(results)

    AgentRunResult.model_validate(payload)

    assert set(payload) == {
        "schema_version",
        "summary",
        "findings",
        "metrics",
        "data",
    }

    assert payload["schema_version"] == "1.0"
    assert payload["metrics"]["results_recorded"] == 2
    assert payload["metrics"]["not_applicable"] == 1
    assert len(payload["data"]["results"]) == 2

    json.dumps(payload)


def test_empty_red_shared_result():

    payload = build_shared_result([])

    AgentRunResult.model_validate(payload)

    assert payload["findings"] == []
    assert payload["metrics"]["results_recorded"] == 0


def test_synthetic_result_not_confirmed_as_vulnerability():

    result = RedExecutionResult(
        step_id="RED-006",
        action="access_control_check",
        message="Synthetic lab observation",
        outcome="finding",
        data={"synthetic": True},
    )

    payload = build_shared_result([result])

    assert payload["findings"] == []
    assert payload["metrics"]["finding_outcomes"] == 1
    assert payload["data"]["results"][0]["data"]["synthetic"]

def test_red_adapter_registration(monkeypatch):
    from backend.agent_adapters.red import register
    from backend.services import agent_registry

    monkeypatch.setattr(
        agent_registry,
        "_runners",
        {},
    )

    register()

    runner = agent_registry.get_agent_runner("red")

    assert runner is not None
    assert callable(runner.run)

import pytest


@pytest.mark.asyncio
async def test_red_adapter_unavailable_is_explicit():
    from backend.agent_adapters.red import RedAdapter

    with pytest.raises(
        RuntimeError,
        match="target and fixture integration pending",
    ):
        await RedAdapter().run(
            target=None,
            config={},
            emit_event=None,
            context=None,
        )