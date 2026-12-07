import asyncio

from fastapi import APIRouter, HTTPException, Query, WebSocket, WebSocketDisconnect

from backend.schemas.agent_runs import AgentRunCreate, AssessmentCreate
from backend.services import agent_run_store
from backend.services.agent_orchestrator import AgentRunOrchestrator
from backend.services.agent_registry import available_agents, get_agent_runner
from backend.services.assessment_orchestrator import AssessmentOrchestrator
from backend.services.telemetry_registry import telemetry_available
from backend.services.target_resolver import resolve_digital_twin

import os
import tempfile

from fastapi import APIRouter, HTTPException, Query, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse
from starlette.background import BackgroundTask

from agents.purple.reporting.pdf_generator import generate_purple_pdf

router = APIRouter()
websocket_router = APIRouter()
_subscribers: dict[str, set[asyncio.Queue]] = {}
_assessment_subscribers: dict[str, set[asyncio.Queue]] = {}


async def _publish_event(event):
    for queue in tuple(_subscribers.get(event["run_id"], ())):
        await queue.put(event)
    assessment_id = event.get("assessment_id")
    if assessment_id:
        for queue in tuple(_assessment_subscribers.get(assessment_id, ())):
            await queue.put(event)


orchestrator = AgentRunOrchestrator(_publish_event)
assessment_orchestrator = AssessmentOrchestrator(_publish_event)


@router.get("/agents")
def list_registered_agents():
    return {
        "available": available_agents(),
        "supported": ["red", "blue", "purple"],
        "assessment_only": ["blue", "purple"],
        "telemetry_available": telemetry_available(),
    }


@router.get("/events")
def list_recent_agent_events(
    application_id: str | None = Query(default=None, min_length=12, max_length=12),
    agent: str | None = Query(default=None, pattern="^(red|blue|purple)$"),
    limit: int = Query(default=200, ge=1, le=1000),
):
    return agent_run_store.list_recent_events(
        application_id=application_id, agent=agent, limit=limit
    )


@router.post("/agent-runs", status_code=202)
async def start_agent_run(request: AgentRunCreate):
    if request.agent.value in {"blue", "purple"}:
        raise HTTPException(
            status_code=409,
            detail=f"The {request.agent.value.title()} Agent requires a correlated assessment; use POST /api/v1/assessments",
        )
    runner = get_agent_runner(request.agent.value)
    if runner is None:
        raise HTTPException(
            status_code=503,
            detail=f"The {request.agent.value} agent adapter is not registered yet",
        )
    target = resolve_digital_twin(request.application_id, request.target_profile)
    run = agent_run_store.create_run(
        application_id=target.application_id,
        twin_id=target.twin_id,
        agent=request.agent.value,
        config=request.config,
        target_profile=target.target_profile.value,
    )
    orchestrator.start(run, target, runner)
    return run


@router.post("/assessments", status_code=202)
async def start_assessment(request: AssessmentCreate):
    missing = [agent.value for agent in request.agents if get_agent_runner(agent.value) is None]
    if missing:
        raise HTTPException(
            status_code=503,
            detail=f"Agent adapters are not registered: {', '.join(missing)}",
        )
    if any(agent.value == "blue" for agent in request.agents) and not telemetry_available():
        raise HTTPException(status_code=503, detail="Twin telemetry provider is not registered")

    target = resolve_digital_twin(request.application_id, request.target_profile)
    configs = {agent.value: request.config.get(agent.value, {}) for agent in request.agents}
    assessment = agent_run_store.create_assessment(
        application_id=target.application_id,
        twin_id=target.twin_id,
        target_profile=target.target_profile.value,
        agents=[agent.value for agent in request.agents],
        configs=configs,
    )
    assessment_orchestrator.start(assessment, target, configs)
    return assessment


@router.get("/assessments")
def list_assessments(
    application_id: str | None = Query(default=None, min_length=12, max_length=12),
    limit: int = Query(default=100, ge=1, le=500),
):
    return agent_run_store.list_assessments(application_id=application_id, limit=limit)


@router.get("/assessments/{assessment_id}")
def get_assessment(assessment_id: str):
    assessment = agent_run_store.get_assessment(assessment_id)
    if assessment is None:
        raise HTTPException(status_code=404, detail="Assessment not found")
    return assessment


@router.get("/assessments/{assessment_id}/events")
def get_assessment_events(assessment_id: str, limit: int = Query(default=5000, ge=1, le=10000)):
    if agent_run_store.get_assessment(assessment_id) is None:
        raise HTTPException(status_code=404, detail="Assessment not found")
    return {"assessment_id": assessment_id, "events": agent_run_store.list_assessment_events(assessment_id, limit=limit)}


@router.get("/agent-runs")
def list_agent_runs(
    application_id: str | None = Query(default=None, min_length=12, max_length=12),
    agent: str | None = Query(default=None, pattern="^(red|blue|purple)$"),
    limit: int = Query(default=100, ge=1, le=500),
):
    return agent_run_store.list_runs(application_id=application_id, agent=agent, limit=limit)


@router.get("/agent-runs/{run_id}")
def get_agent_run(run_id: str):
    run = agent_run_store.get_run(run_id)
    if run is None:
        raise HTTPException(status_code=404, detail="Agent run not found")
    return run

@router.get("/agent-runs/{run_id}/report.pdf")
def download_purple_report(run_id: str):
    run = agent_run_store.get_run(run_id)

    if run is None:
        raise HTTPException(status_code=404, detail="Agent run not found")

    if run.get("agent") != "purple":
        raise HTTPException(status_code=400, detail="PDF reports are only available for Purple Agent runs")

    if run.get("status") != "completed":
        raise HTTPException(status_code=409, detail="Purple Agent run is not completed yet")

    result = run.get("result") or {}
    data = result.get("data") or {}
    report = dict(data.get("report") or {})

    if not report:
        raise HTTPException(status_code=404, detail="Purple report data not found")

    report["risk"] = data.get("risk_assessment", {})

    temp_file = tempfile.NamedTemporaryFile(suffix=".pdf", delete=False)
    pdf_path = temp_file.name
    temp_file.close()

    try:
        generate_purple_pdf(report, pdf_path)
    except Exception as exc:
        if os.path.exists(pdf_path):
            os.remove(pdf_path)
        raise HTTPException(status_code=500, detail=f"PDF generation failed: {exc}")

    return FileResponse(
        pdf_path,
        media_type="application/pdf",
        filename=f"CyberTwin_Purple_Report_{run_id}.pdf",
        background=BackgroundTask(os.remove, pdf_path),
    )

@router.get("/agent-runs/{run_id}/events")
def get_agent_run_events(run_id: str, limit: int = Query(default=1000, ge=1, le=5000)):
    if agent_run_store.get_run(run_id) is None:
        raise HTTPException(status_code=404, detail="Agent run not found")
    return {"run_id": run_id, "events": agent_run_store.list_events(run_id, limit=limit)}


@websocket_router.websocket("/ws/agent-runs/{run_id}")
async def stream_agent_run(websocket: WebSocket, run_id: str):
    run = agent_run_store.get_run(run_id)
    if run is None:
        await websocket.close(code=4404)
        return

    queue: asyncio.Queue = asyncio.Queue()
    _subscribers.setdefault(run_id, set()).add(queue)
    await websocket.accept()
    try:
        for event in agent_run_store.list_events(run_id):
            await websocket.send_json(event)
        run = agent_run_store.get_run(run_id)
        if run["status"] in {"completed", "failed"}:
            return
        while True:
            event = await queue.get()
            await websocket.send_json(event)
            if event["event_type"] in {"run.completed", "run.failed"}:
                break
    except WebSocketDisconnect:
        pass
    finally:
        _subscribers.get(run_id, set()).discard(queue)
        if not _subscribers.get(run_id):
            _subscribers.pop(run_id, None)


@websocket_router.websocket("/ws/assessments/{assessment_id}")
async def stream_assessment(websocket: WebSocket, assessment_id: str):
    assessment = agent_run_store.get_assessment(assessment_id)
    if assessment is None:
        await websocket.close(code=4404)
        return
    queue: asyncio.Queue = asyncio.Queue()
    _assessment_subscribers.setdefault(assessment_id, set()).add(queue)
    await websocket.accept()
    terminal = {"completed", "partial", "failed"}
    try:
        for event in agent_run_store.list_assessment_events(assessment_id):
            await websocket.send_json(event)
        assessment = agent_run_store.get_assessment(assessment_id)
        if assessment["status"] in terminal:
            await websocket.send_json({"event_type": "assessment.completed", "assessment": assessment})
            return
        while True:
            try:
                event = await asyncio.wait_for(queue.get(), timeout=1.0)
                await websocket.send_json(event)
            except asyncio.TimeoutError:
                pass
            assessment = agent_run_store.get_assessment(assessment_id)
            if assessment and assessment["status"] in terminal:
                await websocket.send_json({"event_type": "assessment.completed", "assessment": assessment})
                break
    except WebSocketDisconnect:
        pass
    finally:
        _assessment_subscribers.get(assessment_id, set()).discard(queue)
        if not _assessment_subscribers.get(assessment_id):
            _assessment_subscribers.pop(assessment_id, None)
