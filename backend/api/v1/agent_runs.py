import asyncio

from fastapi import APIRouter, HTTPException, Query, WebSocket, WebSocketDisconnect

from backend.schemas.agent_runs import AgentRunCreate
from backend.services import agent_run_store
from backend.services.agent_orchestrator import AgentRunOrchestrator
from backend.services.agent_registry import available_agents, get_agent_runner
from backend.services.target_resolver import resolve_digital_twin

router = APIRouter()
websocket_router = APIRouter()
_subscribers: dict[str, set[asyncio.Queue]] = {}


async def _publish_event(event):
    for queue in tuple(_subscribers.get(event["run_id"], ())):
        await queue.put(event)


orchestrator = AgentRunOrchestrator(_publish_event)


@router.get("/agents")
def list_registered_agents():
    return {"available": available_agents(), "supported": ["red", "blue", "purple"]}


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
    runner = get_agent_runner(request.agent.value)
    if runner is None:
        raise HTTPException(
            status_code=503,
            detail=f"The {request.agent.value} agent adapter is not registered yet",
        )
    target = resolve_digital_twin(request.application_id)
    run = agent_run_store.create_run(
        application_id=target.application_id,
        twin_id=target.twin_id,
        agent=request.agent.value,
        config=request.config,
    )
    orchestrator.start(run, target, runner)
    return run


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
