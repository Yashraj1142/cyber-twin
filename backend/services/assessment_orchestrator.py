"""LangGraph coordinator for one correlated Red/Blue/Purple assessment."""

import asyncio
from typing import Any, TypedDict

from langgraph.graph import END, START, StateGraph

from backend.schemas.agent_runs import AgentRunContext, DigitalTwinTarget
from backend.services import agent_run_store
from backend.services.agent_orchestrator import AgentRunOrchestrator
from backend.services.agent_registry import get_agent_runner
from backend.services.telemetry_registry import get_telemetry_provider


class AssessmentState(TypedDict, total=False):
    assessment: dict[str, Any]
    target: DigitalTwinTarget
    configs: dict[str, dict[str, Any]]
    telemetry_session: Any
    telemetry_error: str | None
    results: dict[str, dict[str, Any]]
    errors: list[str]


class AssessmentOrchestrator:
    """Coordinates agent adapters while leaving their internal logic independent."""

    def __init__(self, publish_event):
        self.agent_runs = AgentRunOrchestrator(publish_event)
        self._tasks: dict[str, asyncio.Task] = {}

        graph = StateGraph(AssessmentState)
        graph.add_node("start_telemetry", self._start_telemetry)
        graph.add_node("run_red_and_blue", self._run_red_and_blue)
        graph.add_node("run_purple", self._run_purple)
        graph.add_node("finalize", self._finalize)
        graph.add_edge(START, "start_telemetry")
        graph.add_edge("start_telemetry", "run_red_and_blue")
        graph.add_conditional_edges(
            "run_red_and_blue",
            self._after_red_blue,
            {"run_purple": "run_purple", "finalize": "finalize"},
        )
        graph.add_edge("run_purple", "finalize")
        graph.add_edge("finalize", END)
        self._graph = graph.compile()

    def start(self, assessment, target, configs):
        state: AssessmentState = {
            "assessment": assessment,
            "target": target,
            "configs": configs,
            "results": {},
            "errors": [],
        }
        task = asyncio.create_task(self._run_graph(state))
        self._tasks[assessment["id"]] = task
        task.add_done_callback(lambda _task: self._tasks.pop(assessment["id"], None))

    async def _run_graph(self, state: AssessmentState):
        try:
            return await self._graph.ainvoke(state)
        except Exception as exc:
            assessment_id = state["assessment"]["id"]
            error = f"Assessment orchestration failed: {str(exc)[:1000]}"
            agent_run_store.update_assessment(assessment_id, status="failed", error=error)
            for run_id in state["assessment"]["agent_run_ids"].values():
                run = agent_run_store.get_run(run_id)
                if run and run["status"] in {"queued", "running"}:
                    await self.agent_runs.fail(run, error)
            return {"error": error}

    async def _start_telemetry(self, state: AssessmentState):
        agent_run_store.update_assessment(state["assessment"]["id"], status="running")
        assessment_id = state["assessment"]["id"]
        provider = get_telemetry_provider()
        if "blue" not in state["assessment"]["agent_run_ids"]:
            return {"telemetry_session": None, "telemetry_error": None}
        if provider is None:
            return {
                "telemetry_session": None,
                "telemetry_error": "Blue telemetry provider is not registered",
                "errors": ["Blue telemetry provider is not registered"],
            }
        try:
            session = await provider.start_session(state["target"], assessment_id)
            return {"telemetry_session": session, "telemetry_error": None}
        except Exception as exc:
            error = f"Could not start Twin telemetry: {str(exc)[:1000]}"
            return {"telemetry_session": None, "telemetry_error": error, "errors": [error]}

    async def _run_red_and_blue(self, state: AssessmentState):
        assessment = state["assessment"]
        run_ids = assessment["agent_run_ids"]
        results = dict(state.get("results", {}))
        errors = list(state.get("errors", []))

        async def run_agent(agent):
            run_id = run_ids.get(agent)
            if not run_id:
                return None
            runner = get_agent_runner(agent)
            run = agent_run_store.get_run(run_id)
            if run is None:
                return {"status": "failed", "error": f"{agent} run record is unavailable"}
            if runner is None:
                return await self.agent_runs.fail(run, f"{agent} runner is unavailable")
            if agent == "blue" and state.get("telemetry_error"):
                return await self.agent_runs.fail(
                    run,
                    state["telemetry_error"],
                )
            context = AgentRunContext(
                run_id=run_id,
                assessment_id=assessment["id"],
                agent=agent,
                telemetry_session=state.get("telemetry_session") if agent == "blue" else None,
                prior_results={},
            )
            return await self.agent_runs.execute(
                run,
                state["target"],
                runner,
                context=context,
                prior_results={},
            )

        selected = [agent for agent in ("red", "blue") if agent in run_ids]
        tasks = {agent: asyncio.create_task(run_agent(agent)) for agent in selected}
        outputs = {}
        if "red" in tasks:
            try:
                outputs["red"] = await tasks["red"]
            except Exception as exc:
                outputs["red"] = {"status": "failed", "error": str(exc)[:1000]}

        session = state.get("telemetry_session")
        if session is not None:
            try:
                # Closing after Red completes tells Blue its observation window ended.
                await session.close()
            except Exception as exc:
                errors.append(f"Telemetry session close failed: {str(exc)[:500]}")

        if "blue" in tasks:
            try:
                outputs["blue"] = await tasks["blue"]
            except Exception as exc:
                outputs["blue"] = {"status": "failed", "error": str(exc)[:1000]}

        for agent in selected:
            value = outputs.get(agent) or {"status": "failed", "error": "No result returned"}
            results[agent] = value
            if value.get("status") != "completed":
                errors.append(f"{agent}: {value.get('error', 'run failed')}")
        return {"results": results, "errors": errors, "telemetry_session": None}

    @staticmethod
    def _after_red_blue(state: AssessmentState):
        return "run_purple" if "purple" in state["assessment"]["agent_run_ids"] else "finalize"

    async def _run_purple(self, state: AssessmentState):
        assessment = state["assessment"]
        run_id = assessment["agent_run_ids"].get("purple")
        runner = get_agent_runner("purple")
        run = agent_run_store.get_run(run_id) if run_id else None
        if run is None:
            output = {"status": "failed", "error": "Purple runner is unavailable"}
        elif runner is None:
            output = await self.agent_runs.fail(run, "Purple runner is unavailable")
        elif any(state.get("results", {}).get(agent, {}).get("status") != "completed" for agent in ("red", "blue")):
            output = await self.agent_runs.fail(
                run,
                "Purple analysis requires completed Red and Blue results from this assessment",
            )
        else:
            context = AgentRunContext(
                run_id=run_id,
                assessment_id=assessment["id"],
                agent="purple",
                telemetry_session=None,
                prior_results=state.get("results", {}),
            )
            output = await self.agent_runs.execute(
                run,
                state["target"],
                runner,
                context=context,
                prior_results=state.get("results", {}),
            )
        results = dict(state.get("results", {}))
        results["purple"] = output
        errors = list(state.get("errors", []))
        if output.get("status") != "completed":
            errors.append(f"purple: {output.get('error', 'run failed')}")
        return {"results": results, "errors": errors}

    @staticmethod
    def _finalize(state: AssessmentState):
        assessment_id = state["assessment"]["id"]
        results = state.get("results", {})
        selected_agents = state["assessment"]["agent_run_ids"]
        completed = sum(results.get(agent, {}).get("status") == "completed" for agent in selected_agents)
        if completed == len(selected_agents):
            status = "completed"
        elif completed:
            status = "partial"
        else:
            status = "failed"
        error = "; ".join(state.get("errors", [])) or None
        agent_run_store.update_assessment(
            assessment_id,
            status=status,
            results=results,
            error=error,
        )
        return {"results": results, "errors": state.get("errors", [])}
