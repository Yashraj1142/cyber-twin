"""CYBER-TWIN Blue Agent backend adapter.

Thin integration layer only. The Blue detection/correlation/risk logic remains in
``agents.blue``. This module consumes the assessment-scoped telemetry session,
forwards normalized telemetry to ``BlueAgent``, emits shared progress events,
and returns an AgentRunResult-v1-shaped JSON-serializable dictionary.

The shared integration classes/registry are intentionally not redefined here;
they are owned by the backend integration branch.
"""

from __future__ import annotations

import inspect
from dataclasses import asdict, is_dataclass
from typing import Any, AsyncIterator, Dict, Mapping, Optional

from agents.blue.blue_agent import BlueAgent
from agents.blue.config import DetectionConfig

SCHEMA_VERSION = "1"
AGENT_NAME = "blue"


def _plain(value: Any) -> Any:
    """Convert common contract/model objects to JSON-friendly Python values."""
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    if is_dataclass(value):
        return {k: _plain(v) for k, v in asdict(value).items()}
    if isinstance(value, Mapping):
        return {str(k): _plain(v) for k, v in value.items()}
    if isinstance(value, (list, tuple, set)):
        return [_plain(v) for v in value]
    if hasattr(value, "model_dump"):
        return _plain(value.model_dump())
    if hasattr(value, "dict"):
        return _plain(value.dict())
    if hasattr(value, "__dict__"):
        return {
            k: _plain(v)
            for k, v in vars(value).items()
            if not k.startswith("_")
        }
    return str(value)


def _get(obj: Any, *names: str, default: Any = None) -> Any:
    if isinstance(obj, Mapping):
        for name in names:
            if name in obj:
                return obj[name]
        return default
    for name in names:
        if hasattr(obj, name):
            return getattr(obj, name)
    return default


def _build_config(config: Optional[Mapping[str, Any]]) -> DetectionConfig:
    """Apply only fields owned by DetectionConfig; ignore coordinator metadata."""
    if not config:
        return DetectionConfig()
    allowed = DetectionConfig.__dataclass_fields__.keys()
    values = {name: config[name] for name in allowed if name in config}
    return DetectionConfig(**values)


def _telemetry_to_blue_event(event: Any) -> Dict[str, Any]:
    """Translate a TwinTelemetryEvent-like object to Blue's existing input shape."""
    raw = _plain(event)
    if not isinstance(raw, dict):
        raise ValueError("Twin telemetry event must be object-like.")

    details = raw.get("details")
    metadata = raw.get("metadata")
    if not isinstance(metadata, dict):
        metadata = details if isinstance(details, dict) else {}

    event_id = raw.get("telemetry_event_id") or raw.get("event_id")
    timestamp = raw.get("occurred_at") or raw.get("timestamp")
    target = raw.get("target") or raw.get("resource") or "unknown"

    translated = {
        "event_type": raw.get("event_type"),
        "source_ip": raw.get("source_ip") or raw.get("source") or "unknown",
        "target": target,
        "action": raw.get("action", metadata.get("action", "unknown")),
        "status": raw.get("status", metadata.get("status", "unknown")),
        "metadata": metadata,
    }
    if event_id is not None:
        translated["event_id"] = str(event_id)
    if timestamp is not None:
        translated["timestamp"] = str(timestamp)
    return translated


async def _emit(emit_event: Any, event_type: str, message: str, data: Dict[str, Any]) -> None:
    if emit_event is None:
        return
    result = emit_event(event_type, message, _plain(data))
    if inspect.isawaitable(result):
        await result


def _risk_assessment(incidents: list[Dict[str, Any]]) -> Dict[str, Any]:
    if not incidents:
        return {
            "risk_score": 0,
            "risk_level": "LOW",
            "incident_count": 0,
        }
    highest = max(incidents, key=lambda item: int(item.get("risk_score", 0)))
    return {
        "risk_score": int(highest.get("risk_score", 0)),
        "risk_level": highest.get("risk_level") or highest.get("severity", "LOW"),
        "incident_count": len(incidents),
        "highest_risk_incident_id": highest.get("incident_id"),
    }


def _finding_from_alert(alert: Dict[str, Any]) -> Dict[str, Any]:
    """Map a Blue alert to the minimum shared finding semantics described by v1."""
    return {
        "id": alert.get("alert_id"),
        "type": alert.get("attack_type", "security_alert"),
        "severity": str(alert.get("severity", "LOW")).lower(),
        "outcome": "detected",
        "confidence": alert.get("confidence"),
        "evidence": _plain(alert.get("evidence", {})),
        "data": _plain(alert),
    }


async def run(context: Any, config: Optional[dict] = None, emit_event: Any = None) -> Dict[str, Any]:
    """Run Blue for one assessment-scoped telemetry session.

    Expected v1 context fields are ``target``, ``assessment_id`` and a telemetry
    session (``telemetry_session`` or ``telemetry``). The session must expose
    ``events()`` as an async stream. The coordinator owns session closure.

    ``config`` and ``emit_event`` are optional compatibility parameters so this
    adapter can be exercised before the shared backend classes land in this
    branch. When supplied by context, context-owned values take precedence.
    """
    session = _get(context, "telemetry_session", "telemetry")
    if session is None or not hasattr(session, "events"):
        raise ValueError("Blue requires an assessment-scoped TelemetrySession.")

    context_config = _get(context, "config", default=None)
    effective_config = context_config if isinstance(context_config, Mapping) else config
    callback = _get(context, "emit_event", default=None) or emit_event
    assessment_id = _get(context, "assessment_id", default=None)

    blue = BlueAgent(config=_build_config(effective_config))
    seen_telemetry_ids: set[str] = set()
    invalid_events = 0

    await _emit(
        callback,
        "blue.run.started",
        "Blue telemetry monitoring started.",
        {"assessment_id": assessment_id},
    )

    async for telemetry in session.events():
        telemetry_id = _get(telemetry, "telemetry_event_id", "event_id")
        if telemetry_id is not None:
            telemetry_id = str(telemetry_id)
            if telemetry_id in seen_telemetry_ids:
                continue
            seen_telemetry_ids.add(telemetry_id)

        try:
            result = blue.process_event(_telemetry_to_blue_event(telemetry))
        except ValueError as exc:
            invalid_events += 1
            await _emit(
                callback,
                "blue.telemetry.rejected",
                "Blue rejected an unsupported or invalid telemetry event.",
                {"telemetry_event_id": telemetry_id, "error": str(exc)},
            )
            continue

        if result.get("duplicate"):
            continue

        for alert in result.get("alerts", []):
            await _emit(
                callback,
                "blue.alert.created",
                f"Blue detected {alert.get('attack_type', 'suspicious activity')}.",
                {"alert": alert, "telemetry_event_id": telemetry_id},
            )

        for incident in result.get("incidents", []):
            await _emit(
                callback,
                "blue.incident.updated",
                f"Blue updated incident {incident.get('incident_id', 'unknown')}.",
                {"incident": incident, "telemetry_event_id": telemetry_id},
            )

        for response in result.get("responses", []):
            await _emit(
                callback,
                "blue.response.simulated",
                "Blue generated a simulated defensive response.",
                {"response": response, "telemetry_event_id": telemetry_id},
            )

    alerts = blue.get_alerts()
    incidents = blue.get_incidents()
    responses = blue.get_responses()
    status = blue.get_status()
    risk = _risk_assessment(incidents)

    await _emit(
        callback,
        "blue.run.completed",
        "Blue telemetry monitoring completed.",
        {
            "assessment_id": assessment_id,
            "events_processed": status["events_processed"],
            "alerts_generated": status["alerts_generated"],
            "incidents_created": status["incidents_created"],
        },
    )

    return {
        "schema_version": SCHEMA_VERSION,
        "summary": (
            f"Blue processed {status['events_processed']} telemetry events, "
            f"generated {len(alerts)} published alerts and tracked "
            f"{len(incidents)} incidents."
        ),
        "findings": [_finding_from_alert(alert) for alert in alerts],
        "metrics": {
            **_plain(status),
            "telemetry_ids_seen": len(seen_telemetry_ids),
            "invalid_telemetry_events": invalid_events,
        },
        "data": {
            "alerts": _plain(alerts),
            "incidents": _plain(incidents),
            "risk_assessment": _plain(risk),
            "simulated_responses": _plain(responses),
        },
    }


def register() -> None:
    """Register Blue through the shared backend registry when it is available."""
    try:
        from backend.agent_adapters.registry import register_agent_runner
    except ImportError:
        try:
            from backend.agents.registry import register_agent_runner
        except ImportError as exc:
            raise RuntimeError(
                "Shared agent adapter registry is not present in this branch yet. "
                "Merge the Integration Contract v1 backend infrastructure first."
            ) from exc

    register_agent_runner(AGENT_NAME, run)
