# Agent Integration Contract

This document defines the integration boundary between the CYBER-TWIN backend/UI and independently developed Red, Blue, and Purple modules. Agent algorithms and their internal planners, policies, and tools remain owned by their feature branches. The backend owns target resolution, lifecycle, assessment correlation, persistence, and UI event delivery.

## Runner adapter

Each merged agent branch contributes `backend/agent_adapters/{red,blue,purple}.py` with a `register()` function. The backend startup loader imports each present module and calls that function; `register()` adds the adapter through `register_agent_runner(agent_name, adapter)`. Adapters default to `execution_mode="process"`; Red opts into `execution_mode="docker"` so it runs in a one-shot worker on the selected Twin's private network. The Twin infrastructure integration contributes `backend/agent_adapters/twin_telemetry.py` and registers its provider through `register_telemetry_provider(provider)`. Missing modules are reported as not yet merged, and import/registration failures are logged without hiding them.

Each thin runner adapter translates its branch-specific interface into this shared contract:

```python
async def run(
    target: DigitalTwinTarget,
    config: dict,
    emit_event,
    context: AgentRunContext,
) -> dict:
    ...
```

`target` is backend-resolved and includes `application_id`, `twin_id`, `target_profile`, `base_url`, `service_url`, optional `proxy_service_url`, `application_url`, optional `demo_url`, `network_name`, and `scope`. `base_url` is the loopback reverse-proxy address reachable from the backend host. `service_url` is the Docker DNS address for the selected app/demo service. For the demo profile, `proxy_service_url` is the Twin-internal `/demo/` proxy route used by Red so the same HTTP requests produce the proxy telemetry consumed by Blue. Containerized adapters can reach these addresses only when attached to the resolved `network_name`. The request body must never override a URL, port, container name, or network.

`context` carries `run_id`, optional `assessment_id`, `agent`, optional `telemetry_session`, and `prior_results`. Red and Blue may execute concurrently. Blue consumes Twin telemetry through the registered telemetry session; it must not depend on Red-specific internal event labels. Purple receives the completed Red and Blue result objects through `prior_results` and runs only after both succeeded.

Adapters call `emit_event(event_type, message, data)` with JSON-serializable data. The backend adds event/run/assessment IDs, agent, and UTC time, persists the event, and broadcasts it. Use namespaced types such as `red.step.completed`, `blue.alert.created`, and `purple.gap.identified`. Keep UI-readable text in `message` and structured evidence in `data`.

Every adapter returns the common v1 result envelope:

```json
{
  "schema_version": "1.0",
  "summary": "Short execution summary",
  "findings": [
    {
      "finding_id": "stable-agent-local-id",
      "kind": "alert",
      "title": "Suspicious login burst",
      "description": "...",
      "severity": "info|low|medium|high|critical|unknown",
      "status": "observed|confirmed|mitigated|false_positive|informational",
      "confidence": 0.0,
      "evidence": [{"telemetry_event_id": "...", "...": "..."}],
      "metadata": {"...": "..."}
    }
  ],
  "metrics": {"events_observed": 0},
  "data": {}
}
```

`findings` and `metrics` default to empty collections; `summary` is required. Severity is an observation assessment, not execution status. A completed run can have zero findings. Keep agent-specific details under `data`; do not add top-level fields. For Blue, `data` v1 uses `alerts`, `incidents`, `risk_assessment`, and `simulated_responses`:

```json
{
  "alerts": [{"alert_id": "...", "title": "...", "description": "...", "severity": "high", "confidence": 0.9, "status": "open", "telemetry_event_ids": ["..."]}],
  "incidents": [{"incident_id": "...", "title": "...", "severity": "high", "status": "open", "alert_ids": ["..."]}],
  "risk_assessment": {"score": 75, "level": "high", "rationale": "...", "alert_ids": ["..."], "incident_ids": ["..."]},
  "simulated_responses": [{"response_id": "...", "action": "...", "status": "simulated", "rationale": "...", "incident_ids": ["..."]}]
}
```

Every alert that represents a security finding also appears in the common `findings` array with corresponding evidence. Incidents group alert IDs; the risk object summarizes the assessment. Response status is `proposed`, `simulated`, `blocked`, or `failed`. Responses are records of simulation only; they must not perform destructive changes to the Twin. Suggested event types are `blue.alert.created`, `blue.incident.created`, `blue.incident.updated`, `blue.risk.assessed`, and `blue.response.simulated`.

For Blue's `data` v1 extension, alert status is `open`, `resolved`, `suppressed`, or `false_positive`; incident status is `open`, `investigating`, `contained`, `resolved`, or `closed`; risk level is `info`, `low`, `medium`, `high`, `critical`, or `unknown`. Adapters map internal Blue enums to these values.

## Agent event envelope

The backend persists and broadcasts this shape (IDs and timestamp are backend-assigned):

```json
{
  "event_id": "...",
  "assessment_id": "... or null for a standalone run",
  "run_id": "...",
  "application_id": "...",
  "twin_id": "...",
  "agent": "red|blue|purple",
  "event_type": "blue.alert.created",
  "occurred_at": "UTC ISO-8601 timestamp",
  "message": "A login burst was detected",
  "data": {"alert_id": "...", "severity": "high"}
}
```

Agents provide only `event_type`, `message`, and JSON-serializable `data` to `emit_event`. Agent event types are namespaced and stable IDs for findings/alerts/incidents belong in `data`. System lifecycle types are `run.started`, `run.completed`, and `run.failed`. Event streams can contain intermediate records; the final result envelope is authoritative for the run summary.

## Twin telemetry provider

The Digital Twin infrastructure registers a provider implementing:

```python
async def start_session(target: DigitalTwinTarget, assessment_id: str) -> TelemetrySession:
    ...

class TelemetrySession(Protocol):
    def events(self) -> AsyncIterator[TwinTelemetryEvent]: ...
    async def close(self) -> None: ...
```

`TwinTelemetryEvent` has this v1 shape:

```json
{
  "telemetry_event_id": "provider-stable-id",
  "assessment_id": "parent-assessment-id",
  "application_id": "12 lowercase hex characters",
  "twin_id": "backend Twin ID",
  "occurred_at": "UTC ISO-8601 timestamp",
  "event_type": "http.request",
  "source": "proxy|application|container|network|...",
  "resource": "optional service/path/resource identifier",
  "attributes": {"method": "POST", "status_code": 401}
}
```

The provider scopes every event to the requested assessment/application/Twin and supplies a unique ID and timezone-aware timestamp. Delivery order is best-effort; consumers deduplicate by `telemetry_event_id` and use `occurred_at` for event time. No replay or lossless backfill guarantee is made by v1. `events()` is a single-consumer async stream. `close()` must cause iteration to end promptly. The session is passed only to Blue. The current local provider reads the selected Twin Nginx proxy's access log, supports the standard combined format and the new JSON format, and admits records marked with `X-Cybertwin-Agent: red-agent` or `CyberTwin-Red-Agent/1.0`; these are actual proxied requests, not generated attack events. Newly created/rebuilt proxy images emit structured JSON. `/api/v1/events` is not the telemetry source. The coordinator starts the session before Red and Blue, awaits Red completion, closes the session to signal the end of the capture window, then awaits Blue draining the stream.

## Assessment lifecycle

`POST /api/v1/assessments` accepts `application_id`, `target_profile` (`application` or `demo`), selected `agents`, and per-agent `config`. Blue requires Red in the same assessment so the observation window has a defined end; Purple requires both Red and Blue. The backend verifies requested adapters and, when Blue is selected, a telemetry provider are registered before creating an assessment.

The LangGraph coordinator performs:

1. Start Twin telemetry when Blue is selected.
2. Run Red and Blue concurrently.
3. When Red finishes, close the telemetry session; Blue drains the ended stream and returns.
4. Run Purple with the completed Red and Blue results, or mark Purple failed when either prerequisite failed.
5. Persist `completed`, `partial`, or `failed` assessment state and each child run result.

Each assessment owns child agent runs. `assessment_id` ties run records and event envelopes together while `run_id` remains the stable key for an individual run. Existing per-agent `/agent-runs` APIs remain supported for isolated agent execution.

`assessment_id` is created by the backend before child runs are queued. The backend assigns the same value to every child run, event, and telemetry session in that workflow. Adapters must propagate the supplied value when referring to assessment-scoped records but must never create or replace it. Standalone `POST /api/v1/agent-runs` executions have `assessment_id: null`, no telemetry session, and empty `prior_results`; only agents that support standalone execution may use this route. Blue and Purple are assessment-only and return HTTP 409 from the standalone route. `prior_results` is keyed by agent name and contains `{ "status": "completed", "result": <AgentRunResult v1> }` for successful runs. Purple receives Red and Blue entries only after both completed. The assessment's final `results` is keyed by selected agent and contains each child's `{status, result}` or `{status, error}` outcome.

## Backend API

- `GET /api/v1/agents` reports registered adapters, `assessment_only` agent kinds, and whether Twin telemetry is available.
- `POST /api/v1/agent-runs` starts a standalone-capable agent run; `target_profile` is optional and defaults to `application`. Blue/Purple require assessments and return 409 here.
- `GET /api/v1/agent-runs` lists persisted runs, optionally filtered by application and agent.
- `GET /api/v1/agent-runs/{run_id}` returns status and final result.
- `GET /api/v1/agent-runs/{run_id}/events` returns persisted run events.
- `WS /ws/agent-runs/{run_id}` streams one run's event envelopes.
- `POST /api/v1/assessments` starts a correlated multi-agent workflow (202 Accepted).
- `GET /api/v1/assessments` and `GET /api/v1/assessments/{assessment_id}` return assessment records.
- `GET /api/v1/assessments/{assessment_id}/events` returns merged child-run events.
- `WS /ws/assessments/{assessment_id}` streams merged child-run events and terminal assessment state.
- `GET /api/v1/events` returns recent persisted events, optionally filtered by application and agent.

Application upload and lifecycle routes remain under `/api/v1/applications`. Runs refer to application records by ID; the API owns target resolution.

## Target profiles and execution placement

`application` resolves to the uploaded app. `demo` resolves to the optional demo service. The backend supplies a host proxy URL, an internal app/demo `service_url`, and an internal `proxy_service_url` for the demo. Docker-mode adapters run in ephemeral workers attached only to the selected Twin's labeled `internal=true` network. Workers have no published ports, drop all Linux capabilities, run non-root with a read-only root filesystem and resource limits, and emit JSONL progress/result records on stdout; the backend persists and broadcasts events through the existing run APIs. Red uses the demo profile and the backend-resolved internal proxy URL, so user configuration cannot change the target. Blue stays in process mode because it consumes the backend's telemetry session. Worker input is ephemeral Docker environment data; do not put reusable secrets in agent config.

## Frontend behavior

The UI launches assessments through the assessment API, subscribes to the assessment WebSocket, and displays only persisted API events/results. It must not synthesize attack progress, findings, telemetry, incident counts, or success metrics. A missing adapter or telemetry provider is reported as unavailable by the backend.

## Current integration status

The shared assessment schema, SQLite persistence, target resolver, LangGraph assessment coordinator, assessment HTTP/WebSocket APIs, frontend entry point, Red and Blue adapters, Docker worker dispatch, and a Docker-proxy telemetry provider are integrated in this checkout. The linked Red expansion branch is not a safe whole-branch merge target because it deletes shared Blue/backend/frontend files; only Red-specific modules should be integrated. Current Red execution performs RED-001–004 against the bundled demo. RED-005–007 remain explicitly not applicable until matching deterministic demo fixtures and executable checks are provided. Blue reports only telemetry observed in its capture window. Existing proxies can use the supported standard access-log format; newly built proxies use structured JSON logs. Purple, snapshots/rollback, broader health checks, and external/local source onboarding remain separate work.
