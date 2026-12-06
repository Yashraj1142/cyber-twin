"""Plugin registry for agent adapters supplied by the Red/Blue/Purple branches."""

from typing import Any, Protocol


class AgentRunner(Protocol):
    async def run(self, target: Any, config: dict, emit_event): ...


_runners: dict[str, AgentRunner] = {}


def register_agent_runner(agent: str, runner: AgentRunner):
    if agent not in {"red", "blue", "purple"}:
        raise ValueError(f"Unsupported agent type: {agent}")
    _runners[agent] = runner


def get_agent_runner(agent: str):
    return _runners.get(agent)


def available_agents():
    return sorted(_runners)
