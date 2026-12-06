# Agent Integration Contract

This document defines the API boundary between the CYBER-TWIN backend/UI and the independently developed Red, Blue, and Purple agent modules. Agent algorithms remain owned by their feature branches.

## Runner adapter

Each merged agent branch should provide a small backend adapter implementing:

```python
async def run(target: DigitalTwinTarget, config: dict, emit_event) -> dict:
    ...
```

Register the adapter during backend startup:

```python
register_agent_runner("red", red_adapter)
register_agent_runner("blue", blue_adapter)
register_agent_runner("purple", purple_adapter)
```

The adapter translates its branch-specific interface into this contract. It must use the supplied target and emit serializable event data; it must not accept a browser-provided URL.

## Target scope

`POST /api/v1/agent-runs` accepts an `application_id`, agent name, and optional agent-specific configuration. The backend resolves the application record and creates `DigitalTwinTarget` with the stored Twin ID, target URL, and private Docker network name. Runs are rejected unless the uploaded application is built and running. Do not add a request field that overrides the resolved host, port, or network.

## Event envelope

Adapters call `emit_event(event_type, message, data)` with JSON-serializable `data`. The backend adds the run ID, agent, event ID, and UTC timestamp, stores the event in SQLite, and broadcasts it. Keep `event_type` namespaced, for example `red.step.completed`, `blue.alert.created`, `blue.incident.created`, or `purple.gap.identified`. Put evidence and identifiers in `data`; keep `message` suitable for a UI timeline.

## Backend API

- `GET /api/v1/agents` lists supported and registered agents.
- `POST /api/v1/agent-runs` starts a run for a running uploaded application.
- `GET /api/v1/agent-runs` lists persisted runs, optionally filtered by application and agent.
- `GET /api/v1/agent-runs/{run_id}` returns status and final result.
- `GET /api/v1/agent-runs/{run_id}/events` returns persisted event history.
- `GET /api/v1/events` returns recent persisted events, optionally filtered by application and agent.
- `WS /ws/agent-runs/{run_id}` streams the same typed event envelopes for live UI updates.

Application upload and lifecycle routes remain under `/api/v1/applications`. Agent runs refer to these records by ID; the API owns target resolution.

## Frontend behavior

The UI should display only API-returned runs, events, and findings. An unregistered adapter is shown as unavailable; an empty result is shown as empty. The frontend must not synthesize attack progress, findings, incident counts, or success metrics.

## Current integration status

The schemas, SQLite run/event store, target resolver, adapter registry, run coordinator, and API routes are in place. No agent adapters are registered on current `develop`; `/api/v1/agents` therefore reports an empty available list until feature branches are merged and wired during backend startup. Container health probes, snapshots/rollback, and external/local connector integration are separate Digital Twin infrastructure work.
