from backend.schemas.agent_runs import (
    AgentRunContext,
    DigitalTwinTarget,
)


class RedAdapter:
    async def run(
        self,
        target: DigitalTwinTarget,
        config: dict,
        emit_event,
        context: AgentRunContext,
    ) -> dict:
        raise RuntimeError(
            "Red execution unavailable: "
            "target and fixture integration pending"
        )


def register() -> None:
    from backend.services.agent_registry import (
        register_agent_runner,
    )

    register_agent_runner("red", RedAdapter())