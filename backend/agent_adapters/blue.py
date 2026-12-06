"""Adapter from the Blue module to Integration Contract v1."""

from __future__ import annotations

import inspect
from dataclasses import asdict, is_dataclass
from ipaddress import ip_address
from typing import Any, Mapping

from agents.blue.blue_agent import BlueAgent
from agents.blue.config import DetectionConfig
from backend.schemas.agent_runs import AgentRunContext, DigitalTwinTarget


def _plain(value: Any) -> Any:
    """Convert Blue model values to JSON-friendly Python values."""
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    if is_dataclass(value):
        return {key: _plain(item) for key, item in asdict(value).items()}
    if isinstance(value, Mapping):
        return {str(key): _plain(item) for key, item in value.items()}
    if isinstance(value, (list, tuple, set)):
        return [_plain(item) for item in value]
    if hasattr(value, "model_dump"):
        return _plain(value.model_dump(mode="json"))
    if hasattr(value, "dict"):
        return _plain(value.dict())
    if hasattr(value, "__dict__"):
        return {key: _plain(item) for key, item in vars(value).items() if not key.startswith("_")}
    return str(value)


def _blue_event_type(event_type: Any) -> str:
    """Map provider event names to the event categories Blue currently handles."""
    if not isinstance(event_type, str):
        raise ValueError("Telemetry event_type must be a string")
    value = event_type.strip().lower().replace(".", "_").replace("-", "_")
    if value.startswith(("authentication", "auth", "login")):
        return "authentication"
    if value.startswith(("http", "web", "request")):
        return "http_request"
    if value.startswith(("network", "connection", "flow")):
        return "network"
    if value.startswith(("process", "execution")):
        return "process"
    if value in {"authentication", "http_request", "network", "process"}:
        return value
    raise ValueError(f"Blue does not support telemetry event type: {event_type}")


def _telemetry_to_blue_event(event: Any) -> dict[str, Any]:
    """Translate the shared TwinTelemetryEvent envelope into Blue's input model."""
    raw = _plain(event)
    if not isinstance(raw, dict):
        raise ValueError("Twin telemetry event must be object-like")

    attributes = raw.get("attributes")
    if not isinstance(attributes, dict):
        attributes = {}

    # Keep support for legacy fixture names while the provider migrates to v1.
    legacy_details = raw.get("details")
    if isinstance(legacy_details, dict):
        attributes = {**legacy_details, **attributes}
    legacy_metadata = raw.get("metadata")
    if isinstance(legacy_metadata, dict):
        attributes = {**legacy_metadata, **attributes}

    source_ip = attributes.get("source_ip") or attributes.get("client_ip") or raw.get("source_ip")
    if source_ip is None:
        legacy_source = raw.get("source")
        if isinstance(legacy_source, str):
            try:
                ip_address(legacy_source)
                source_ip = legacy_source
            except ValueError:
                source_ip = "unknown"

    return {
        "event_type": _blue_event_type(raw.get("event_type")),
        "source_ip": str(source_ip or "unknown"),
        "target": str(attributes.get("target") or raw.get("target") or raw.get("resource") or "unknown"),
        "action": str(attributes.get("action") or raw.get("action") or "unknown").strip().lower(),
        "status": str(attributes.get("status") or raw.get("status") or "unknown").strip().lower(),
        "event_id": str(raw.get("telemetry_event_id") or raw.get("event_id") or ""),
        "timestamp": str(raw.get("occurred_at") or raw.get("timestamp") or ""),
        "metadata": attributes,
    }


async def _emit(emit_event, event_type: str, message: str, data: dict[str, Any]) -> None:
    if emit_event is None:
        return
    result = emit_event(event_type, message, _plain(data))
    if inspect.isawaitable(result):
        await result


def _severity(value: Any) -> str:
    normalized = str(value or "unknown").strip().lower()
    return normalized if normalized in {"info", "low", "medium", "high", "critical", "unknown"} else "unknown"


def _normalize_alert(alert: Mapping[str, Any]) -> dict[str, Any]:
    alert = _plain(alert)
    return {
        **alert,
        "alert_id": str(alert.get("alert_id") or ""),
        "title": str(alert.get("title") or alert.get("attack_type") or alert.get("rule_id") or "Blue alert"),
        "description": str(alert.get("description") or alert.get("attack_type") or "Blue detected suspicious activity"),
        "severity": _severity(alert.get("severity")),
        "status": str(alert.get("status") or "open").lower(),
        "telemetry_event_ids": list(dict.fromkeys(
            [str(item) for item in alert.get("related_event_ids", [])]
            + ([str(alert["event_id"])] if alert.get("event_id") else [])
        )),
    }


def _normalize_incident(incident: Mapping[str, Any]) -> dict[str, Any]:
    incident = _plain(incident)
    alert_ids = incident.get("related_alert_ids") or ([incident["alert_id"]] if incident.get("alert_id") else [])
    return {
        **incident,
        "incident_id": str(incident.get("incident_id") or ""),
        "title": str(incident.get("title") or incident.get("attack_type") or "Blue incident"),
        "severity": _severity(incident.get("severity")),
        "status": str(incident.get("status") or "open").lower(),
        "alert_ids": list(dict.fromkeys(str(item) for item in alert_ids)),
    }


def _finding_from_alert(alert: Mapping[str, Any]) -> dict[str, Any]:
    alert = _normalize_alert(alert)
    evidence = alert.get("evidence")
    evidence_records = []
    for telemetry_id in alert["telemetry_event_ids"]:
        evidence_records.append({"telemetry_event_id": telemetry_id, "details": evidence or {}})
    if not evidence_records and evidence:
        evidence_records.append({"details": _plain(evidence)})
    return {
        "finding_id": alert["alert_id"],
        "kind": str(alert.get("attack_type") or "security_alert"),
        "title": alert["title"],
        "description": alert["description"],
        "severity": alert["severity"],
        "status": "observed",
        "confidence": alert.get("confidence"),
        "evidence": evidence_records,
        "metadata": {key: _plain(value) for key, value in alert.items() if key not in {"evidence"}},
    }


def _risk_assessment(incidents: list[dict[str, Any]]) -> dict[str, Any]:
    if not incidents:
        return {
            "score": 0,
            "level": "low",
            "rationale": "Blue did not create any incidents during this capture window.",
            "alert_ids": [],
            "incident_ids": [],
        }
    highest = max(incidents, key=lambda item: int(item.get("risk_score", 0)))
    incident_ids = [str(item["incident_id"]) for item in incidents if item.get("incident_id")]
    alert_ids = list(dict.fromkeys(
        str(alert_id)
        for incident in incidents
        for alert_id in incident.get("alert_ids", [])
    ))
    score = max(0, min(100, int(highest.get("risk_score", 0))))
    level = _severity(highest.get("risk_level") or highest.get("severity"))
    return {
        "score": score,
        "level": level,
        "rationale": f"Highest correlated incident risk is {score}/100 across {len(incidents)} incident(s).",
        "alert_ids": alert_ids,
        "incident_ids": incident_ids,
    }


def _normalize_response(response: Mapping[str, Any], incident_by_alert: dict[str, str]) -> dict[str, Any]:
    response = _plain(response)
    alert_id = str(response.get("alert_id") or "")
    status = str(response.get("status") or "RECOMMENDED").lower()
    if status in {"recommended", "recommendation"}:
        status = "proposed"
    elif status not in {"proposed", "simulated", "blocked", "failed"}:
        status = "proposed"
    incident_id = incident_by_alert.get(alert_id)
    return {
        **response,
        "response_id": str(response.get("response_id") or ""),
        "action": str(response.get("recommended_action") or response.get("action") or "monitor"),
        "status": status,
        "rationale": "Blue recorded a simulated response recommendation; no defensive action was applied to the Twin.",
        "incident_ids": [incident_id] if incident_id else [],
    }


def _build_config(config: Mapping[str, Any] | None) -> DetectionConfig:
    if not config:
        return DetectionConfig()
    allowed = DetectionConfig.__dataclass_fields__.keys()
    return DetectionConfig(**{name: config[name] for name in allowed if name in config})


def _validate_scope(event: Any, target: DigitalTwinTarget, context: AgentRunContext) -> None:
    event_assessment = getattr(event, "assessment_id", None)
    event_application = getattr(event, "application_id", None)
    event_twin = getattr(event, "twin_id", None)
    if isinstance(event, Mapping):
        event_assessment = event.get("assessment_id", event_assessment)
        event_application = event.get("application_id", event_application)
        event_twin = event.get("twin_id", event_twin)
    for actual, expected, label in (
        (event_assessment, context.assessment_id, "assessment_id"),
        (event_application, target.application_id, "application_id"),
        (event_twin, target.twin_id, "twin_id"),
    ):
        if actual is not None and actual != expected:
            raise ValueError(f"Twin telemetry {label} does not match this Blue run")


async def run(
    target: DigitalTwinTarget,
    config: dict[str, Any],
    emit_event,
    context: AgentRunContext,
) -> dict[str, Any]:
    """Consume the assessment telemetry stream and return AgentRunResult v1."""
    session = context.telemetry_session
    if session is None or not hasattr(session, "events"):
        raise ValueError("Blue requires an assessment-scoped TelemetrySession")

    blue = BlueAgent(config=_build_config(config))
    seen_telemetry_ids: set[str] = set()
    invalid_events = 0

    await _emit(emit_event, "blue.monitoring.started", "Blue telemetry monitoring started.", {})

    async for telemetry in session.events():
        try:
            _validate_scope(telemetry, target, context)
            normalized = _telemetry_to_blue_event(telemetry)
            telemetry_id = normalized["event_id"]
            if telemetry_id:
                if telemetry_id in seen_telemetry_ids:
                    continue
                seen_telemetry_ids.add(telemetry_id)
            result = blue.process_event(normalized)
        except ValueError as exc:
            invalid_events += 1
            event_id = getattr(telemetry, "telemetry_event_id", None)
            if isinstance(telemetry, Mapping):
                event_id = telemetry.get("telemetry_event_id", event_id)
            await _emit(
                emit_event,
                "blue.telemetry.rejected",
                "Blue rejected unsupported, invalid, or out-of-scope telemetry.",
                {"telemetry_event_id": event_id, "error": str(exc)},
            )
            continue

        if result.get("duplicate"):
            continue

        for raw_alert in result.get("alerts", []):
            alert = _normalize_alert(raw_alert)
            await _emit(emit_event, "blue.alert.created", f"Blue detected {alert['title']}.", {"alert": alert})

        event_incidents = [_normalize_incident(item) for item in result.get("incidents", [])]
        event_incident_by_alert = {
            alert_id: incident["incident_id"]
            for incident in event_incidents
            for alert_id in incident["alert_ids"]
        }
        for incident in event_incidents:
            await _emit(
                emit_event,
                "blue.incident.updated",
                f"Blue updated incident {incident['incident_id']}.",
                {"incident": incident},
            )

        for response in result.get("responses", []):
            await _emit(
                emit_event,
                "blue.response.simulated",
                "Blue generated a simulated defensive response recommendation.",
                {"response": _normalize_response(response, event_incident_by_alert)},
            )

    alerts = [_normalize_alert(alert) for alert in blue.get_alerts()]
    incidents = [_normalize_incident(incident) for incident in blue.get_incidents()]
    incident_by_alert = {
        alert_id: incident["incident_id"]
        for incident in incidents
        for alert_id in incident["alert_ids"]
    }
    responses = [_normalize_response(response, incident_by_alert) for response in blue.get_responses()]
    risk = _risk_assessment(incidents)
    status = blue.get_status()

    await _emit(emit_event, "blue.risk.assessed", "Blue completed the assessment risk summary.", risk)
    await _emit(
        emit_event,
        "blue.monitoring.completed",
        "Blue telemetry monitoring completed.",
        {
            "events_processed": status["events_processed"],
            "alerts_generated": status["alerts_generated"],
            "incidents_created": status["incidents_created"],
        },
    )

    return {
        "schema_version": "1.0",
        "summary": (
            f"Blue processed {status['events_processed']} telemetry events, "
            f"generated {len(alerts)} published alerts and tracked {len(incidents)} incidents."
        ),
        "findings": [_finding_from_alert(alert) for alert in alerts],
        "metrics": {
            **{
                key: value
                for key, value in _plain(status).items()
                if isinstance(value, (int, float, bool))
            },
            "telemetry_ids_seen": len(seen_telemetry_ids),
            "invalid_telemetry_events": invalid_events,
        },
        "data": {
            "alerts": alerts,
            "incidents": incidents,
            "risk_assessment": risk,
            "simulated_responses": responses,
        },
    }


def register() -> None:
    """Register Blue through the shared backend runner registry."""
    from backend.services.agent_registry import register_agent_runner

    register_agent_runner("blue", _RegisteredBlueAdapter())


class _RegisteredBlueAdapter:
    async def run(self, target, config, emit_event, context):
        return await run(target, config, emit_event, context)
