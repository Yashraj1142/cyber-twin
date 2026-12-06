"""Shared lifecycle coordinator for pluggable Red, Blue, and Purple runners."""

import asyncio

from backend.schemas.agent_runs import AgentEvent
from backend.services import agent_run_store


class AgentRunOrchestrator:
    def __init__(self, publish_event):
        self.publish_event = publish_event
        self._tasks: dict[str, asyncio.Task] = {}

    def start(self, run, target, runner):
        task = asyncio.create_task(self._execute(run, target, runner))
        self._tasks[run["id"]] = task
        task.add_done_callback(lambda _task: self._tasks.pop(run["id"], None))

    async def _execute(self, run, target, runner):
        run_id = run["id"]
        agent = run["agent"]
        agent_run_store.update_run(run_id, status="running")
        await self._emit(run_id, agent, "run.started", f"{agent.title()} Agent run started.", {
            "application_id": run["application_id"], "twin_id": run["twin_id"],
        })

        async def emit_agent_event(event_type, message, data=None):
            await self._emit(run_id, agent, event_type, message, data or {})

        try:
            result = await runner.run(target, run["config"], emit_agent_event)
            result = result if isinstance(result, dict) else {"summary": str(result or "")}
            agent_run_store.update_run(run_id, status="completed", result=result)
            await self._emit(run_id, agent, "run.completed", f"{agent.title()} Agent run completed.", result)
        except Exception as exc:
            error = str(exc)[:2000]
            agent_run_store.update_run(run_id, status="failed", error=error)
            await self._emit(run_id, agent, "run.failed", f"{agent.title()} Agent run failed.", {"error": error})

    async def _emit(self, run_id, agent, event_type, message, data):
        event = AgentEvent(
            run_id=run_id,
            agent=agent,
            event_type=event_type,
            message=message,
            data=data,
        )
        payload = agent_run_store.append_event(event)
        await self.publish_event(payload)
