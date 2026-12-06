"""Plugin registry for agent adapters supplied by the Red/Blue/Purple branches."""

from typing import Literal, Protocol

from backend.schemas.agent_runs import AgentRunContext, DigitalTwinTarget


AgentExecutionMode = Literal["process", "docker"]


class AgentRunner(Protocol):
    async def run(
        self,
        target: DigitalTwinTarget,
        config: dict,
        emit_event,
        context: AgentRunContext,
    ) -> dict: ...


_runners: dict[str, AgentRunner] = {}
_execution_modes: dict[str, AgentExecutionMode] = {}


def register_agent_runner(
    agent: str,
    runner: AgentRunner,
    *,
    execution_mode: AgentExecutionMode = "process",
):
    if agent not in {"red", "blue", "purple"}:
        raise ValueError(f"Unsupported agent type: {agent}")
    if execution_mode not in {"process", "docker"}:
        raise ValueError(f"Unsupported agent execution mode: {execution_mode}")
    _runners[agent] = runner
    _execution_modes[agent] = execution_mode


def get_agent_runner(agent: str):
    return _runners.get(agent)


def get_agent_execution_mode(agent: str) -> AgentExecutionMode:
    return _execution_modes.get(agent, "process")


def available_agents():
    return sorted(_runners)
