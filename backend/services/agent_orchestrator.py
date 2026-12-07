"""Shared lifecycle coordinator for pluggable Red, Blue, and Purple runners."""

import asyncio

from backend.schemas.agent_runs import AgentEvent, AgentRunContext, AgentRunResult
from backend.services import agent_run_store
from backend.services.agent_registry import get_agent_execution_mode
from backend.services.docker_agent_runtime import DockerAgentRuntime


class AgentRunOrchestrator:
    def __init__(self, publish_event):
        self.publish_event = publish_event
        self._tasks: dict[str, asyncio.Task] = {}
        self._docker_runtime = DockerAgentRuntime()

    def start(self, run, target, runner):
        task = asyncio.create_task(self.execute(run, target, runner))
        self._tasks[run["id"]] = task
        task.add_done_callback(lambda _task: self._tasks.pop(run["id"], None))

    async def execute(
        self,
        run,
        target,
        runner,
        *,
        context=None,
        telemetry_session=None,
        prior_results=None,
    ):
        run_id = run["id"]
        agent = run["agent"]
        agent_run_store.update_run(run_id, status="running")
        assessment_id = run.get("assessment_id")
        await self._emit(run, assessment_id, agent, "run.started", f"{agent.title()} Agent run started.", {
            "application_id": run["application_id"], "twin_id": run["twin_id"],
        })

        async def emit_agent_event(event_type, message, data=None):
            await self._emit(run, assessment_id, agent, event_type, message, data or {})

        try:
            context = context or AgentRunContext(
                run_id=run_id,
                assessment_id=assessment_id,
                agent=agent,
                telemetry_session=telemetry_session,
                prior_results=prior_results or {},
            )
            local_demo = getattr(target, "scope", None) == "local-demo"
            execution_mode = get_agent_execution_mode(agent)

            if execution_mode == "docker" and not local_demo:
                if context.telemetry_session is not None:
                    raise RuntimeError(
                        "Docker-mode agents cannot receive an in-process telemetry session; "
                        "use process mode until a telemetry bridge is configured."
                    )
                result = await self._docker_runtime.run(
                    agent=agent,
                    target=target,
                    config=run["config"],
                    context=context,
                    emit_event=emit_agent_event,
                )
            elif local_demo and agent != "red" and execution_mode == "docker":
                raise RuntimeError("Only the Red Agent can use the local-demo execution override.")
            else:
                result = await runner.run(target, run["config"], emit_agent_event, context)
            if not isinstance(result, dict):
                result = {"summary": str(result or "")}
            result = AgentRunResult.model_validate(result).model_dump(mode="json")
            agent_run_store.update_run(run_id, status="completed", result=result)
            await self._emit(run, assessment_id, agent, "run.completed", f"{agent.title()} Agent run completed.", result)
            return {"status": "completed", "result": result}
        except Exception as exc:
            error = str(exc)[:2000]
            agent_run_store.update_run(run_id, status="failed", error=error)
            await self._emit(run, assessment_id, agent, "run.failed", f"{agent.title()} Agent run failed.", {"error": error})
            return {"status": "failed", "error": error}

    async def fail(self, run, error):
        run_id = run["id"]
        agent = run["agent"]
        message = str(error)[:2000]
        agent_run_store.update_run(run_id, status="failed", error=message)
        await self._emit(
            run,
            run.get("assessment_id"),
            agent,
            "run.failed",
            f"{agent.title()} Agent run failed.",
            {"error": message},
        )
        return {"status": "failed", "error": message}

    async def _emit(self, run, assessment_id, agent, event_type, message, data):
        event = AgentEvent(
            run_id=run["id"],
            assessment_id=assessment_id,
            application_id=run["application_id"],
            twin_id=run["twin_id"],
            agent=agent,
            event_type=event_type,
            message=message,
            data=data,
        )
        payload = agent_run_store.append_event(event)
        await self.publish_event(payload)
