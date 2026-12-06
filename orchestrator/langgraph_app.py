from dataclasses import asdict

from agents.core.state_machine import AgentState, AgentStateMachine
from agents.red.executor import RedToolExecutor
from agents.red.planner import RedPlanner
from agents.red.selector import RedToolSelector
from orchestrator.communication import AgentEvent, store


def run_red_simulation(simulation_id: str):
    simulation = store.get(simulation_id)
    if not simulation:
        raise ValueError("Simulation not found")

    sm = AgentStateMachine()
    planner = RedPlanner()
    selector = RedToolSelector()
    executor = RedToolExecutor()

    try:
        simulation["status"] = "running"
        sm.transition(AgentState.RECONNAISSANCE)
        store.emit(AgentEvent("red.state", "red", "Reconnaissance started", simulation_id))

        sm.transition(AgentState.PLANNING)
        plan = planner.create_plan(simulation["target"])
        store.emit(AgentEvent("red.plan", "red", f"Created {len(plan.steps)}-step bounded plan", simulation_id))

        for step in plan.steps:
            sm.transition(AgentState.SELECTING)
            tool = selector.select(step)
            store.emit(AgentEvent("red.step.started", "red", step.name, simulation_id, step.step_id, data={"action": step.action, "mitre": step.mitre_technique}))

            sm.transition(AgentState.EXECUTING)
            result = executor.execute(
                step, tool,
                on_event=lambda payload: store.emit(AgentEvent(
                    "red.telemetry", "red", str(payload), simulation_id, step.step_id, data={"raw": payload}
                )),
            )
            simulation["red_results"].append(asdict(result))

            sm.transition(AgentState.ANALYZING)
            store.emit(AgentEvent(
            "red.step.completed",
            "red",
            result.message,
            simulation_id,
            step.step_id,
            severity=result.severity,
            data=result.data | {
                "finding_type": result.finding_type,
                "action": result.action,
                "success": result.success,
                "outcome": result.outcome,
            },
        ))

        sm.transition(AgentState.COMPLETED)
        simulation["status"] = "red_complete"
        store.emit(AgentEvent("red.completed", "red", "Red Agent completed2", simulation_id))
    except Exception as exc:
        simulation["status"] = "failed"
        store.emit(AgentEvent("simulation.failed", "system", f"Simulation failed: {exc}", simulation_id, severity="high"))
        raise
