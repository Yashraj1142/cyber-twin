"""Runner adapter for the bounded Red demo assessments."""

from __future__ import annotations

import asyncio
import inspect
from typing import Any

from agents.red.integration import build_shared_result
from agents.red.result import RedExecutionResult, build_error_result
from agents.red.executor import RedToolExecutor
from agents.red.planner import RedPlanner
from agents.red.selector import RedToolSelector
from backend.schemas.agent_runs import AgentRunContext, DigitalTwinTarget, TargetProfile


def _result_dict(result: Any) -> dict[str, Any]:
    if isinstance(result, RedExecutionResult):
        return result.to_dict()
    return {"message": str(result), "outcome": "not_evaluated"}


async def _emit(emit_event, event_type: str, message: str, data: dict[str, Any]) -> None:
    outcome = emit_event(event_type, message, data)
    if inspect.isawaitable(outcome):
        await outcome


class RedAdapter:
    """Run the Red allowlisted plan against the backend-resolved demo URL."""

    def __init__(self):
        self.planner = RedPlanner()
        self.selector = RedToolSelector()
        self.executor = RedToolExecutor()

    async def run(
        self,
        target: DigitalTwinTarget,
        config: dict,
        emit_event,
        context: AgentRunContext,
    ) -> dict:
        del config  # URLs, ports, and scope are always backend resolved.
        if target.target_profile != TargetProfile.DEMO:
            raise ValueError("Red currently supports the isolated demo target profile only")
        if not target.demo_url:
            raise ValueError("The selected Twin does not have a demo target")

        # Route through the Twin's internal proxy so its access log is the real
        # telemetry source Blue observes during this assessment.
        plan_target = target.proxy_service_url or target.service_url
        plan = self.planner.create_plan(plan_target)
        await _emit(emit_event, "red.plan.created", "Red created its bounded demo assessment plan.", {
            "assessment_id": context.assessment_id,
            "steps": [{"step_id": step.step_id, "action": step.action, "name": step.name} for step in plan.steps],
            "target_profile": target.target_profile.value,
        })
        await _emit(emit_event, "red.recon.started", "Red began its scoped HTTP assessment.", {
            "target_profile": target.target_profile.value,
        })

        results: list[RedExecutionResult] = []
        loop = asyncio.get_running_loop()

        for step in plan.steps:
            tool = self.selector.select(step)
            await _emit(emit_event, "red.step.started", f"{step.step_id}: {step.name} started.", {
                "step_id": step.step_id,
                "action": step.action,
                "description": step.description,
            })

            def on_executor_event(payload):
                if not isinstance(payload, dict):
                    return
                event_type = payload.get("type", "red.progress")
                step_id = payload.get("step_id", step.step_id)
                message = f"{step_id}: bounded credential check attempt {payload.get('attempt', '')}".strip()
                data = {key: value for key, value in payload.items() if key != "type"}
                future = asyncio.run_coroutine_threadsafe(_emit(emit_event, event_type, message, data), loop)
                future.result(timeout=10)

            try:
                result = await asyncio.to_thread(self.executor.execute, step, tool, on_executor_event)
                if not isinstance(result, RedExecutionResult):
                    result = RedExecutionResult(
                        step_id=step.step_id,
                        action=step.action,
                        message=str(result),
                        outcome="not_evaluated",
                    )
            except Exception as exc:
                result = build_error_result(step.step_id, step.action, str(exc)[:500])

            results.append(result)
            result_data = _result_dict(result)
            await _emit(
                emit_event,
                "red.step.completed",
                result.message,
                result_data,
            )

        shared_result = build_shared_result(results)
        await _emit(emit_event, "red.assessment.completed", shared_result["summary"], {
            "metrics": shared_result["metrics"],
            "result_count": len(results),
        })
        return shared_result


def register() -> None:
    from backend.services.agent_registry import register_agent_runner

    register_agent_runner("red", RedAdapter(), execution_mode="docker")
