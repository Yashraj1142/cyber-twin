
from __future__ import annotations

import inspect
from datetime import date, datetime
from enum import Enum
from typing import Any, Mapping

from agents.purple.models.events import SecurityEvent
from agents.purple.correlation.event_correlator import correlate_events
from agents.purple.analysis.gap_analyzer import analyze_detection_gaps
from agents.purple.analysis.mitre_mapper import map_red_events
from agents.purple.analysis.risk_analyzer import calculate_risk
from agents.purple.recommendations.ai_recommender import generate_recommendations
from agents.purple.scoring.security_scorer import calculate_security_score
from agents.purple.reporting.report_generator import generate_report


def _plain(value: Any) -> Any:
    """Convert model objects into JSON-friendly Python values."""
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    if isinstance(value, Enum):
        return value.value
    if isinstance(value, (datetime, date)):
        return value.isoformat()
    if hasattr(value, "model_dump"):
        return _plain(value.model_dump(mode="json"))
    if hasattr(value, "dict"):
        return _plain(value.dict())
    if isinstance(value, Mapping):
        return {str(key): _plain(item) for key, item in value.items()}
    if isinstance(value, (list, tuple, set)):
        return [_plain(item) for item in value]
    if hasattr(value, "__dict__"):
        return {
            key: _plain(item)
            for key, item in vars(value).items()
            if not key.startswith("_")
        }
    return str(value)


def _dict(value: Any) -> dict[str, Any]:
    result = _plain(value)
    return result if isinstance(result, dict) else {}


def _first(*values: Any, default: Any = None) -> Any:
    for value in values:
        if value is not None and value != "":
            return value
    return default


def _red_events(result: dict[str, Any], simulation_id: str) -> list[SecurityEvent]:
    data = result.get("data") or {}
    records = data.get("results") or []

    # Fallback for older Red result formats.
    if not records:
        records = result.get("findings") or []

    events = []
    for index, raw in enumerate(records):
        item = _dict(raw)
        details = _dict(item.get("data") or item.get("details"))
        metadata = _dict(item.get("metadata"))

        action = _first(
            item.get("action"),
            metadata.get("action"),
            details.get("action"),
        )

        outcome = str(
            item.get("outcome") or item.get("status") or "executed"
        ).lower()

        if outcome in {
            "planned", "skipped", "blocked", "cancelled",
            "not_applicable", "not_evaluated",
        }:
            continue

        event_id = str(_first(
            item.get("event_id"),
            item.get("step_id"),
            item.get("finding_id"),
            default=f"red-{index + 1}",
        ))

        events.append(SecurityEvent(
            event_id=event_id,
            simulation_id=simulation_id,
            event_type=str(_first(
                item.get("finding_type"),
                item.get("kind"),
                item.get("action"),
                default="red_activity",
            )),
            activity=str(_first(item.get("action"), item.get("title"), default="assessment")),
            technique_id=_first(
                item.get("technique_id"),
                details.get("technique_id"),
                details.get("mitre_technique"),
                metadata.get("technique_id"),
                metadata.get("mitre_technique"),
                "T1110" if str(action).lower() == "auth_bruteforce" else None,
            ),
            timestamp=_first(item.get("timestamp"), item.get("occurred_at")),
            asset_id=_first(item.get("asset_id"), details.get("asset_id")),
            target=_first(
                item.get("target"),
                details.get("target"),
                metadata.get("target"),
                "/api/login" if str(action).lower() == "auth_bruteforce" else None,
            ),
            status=outcome,
            details={**details, **{
                key: value for key, value in item.items()
                if key not in {"data", "details"}
            }},
        ))

    return events


def _blue_events(result: dict[str, Any], simulation_id: str) -> list[SecurityEvent]:
    data = result.get("data") or {}
    alerts = data.get("alerts") or []

    # Fallback for older Blue result formats.
    if not alerts:
        alerts = result.get("findings") or []

    events = []
    for index, raw in enumerate(alerts):
        item = _dict(raw)
        metadata = _dict(item.get("metadata"))
        metadata = {**item, **metadata}
        evidence = item.get("evidence") or []

        event_id = str(_first(
            item.get("alert_id"),
            item.get("finding_id"),
            item.get("event_id"),
            default=f"blue-{index + 1}",
        ))

        telemetry_ids = item.get("telemetry_event_ids") or item.get("related_event_ids") or []

        events.append(SecurityEvent(
            event_id=event_id,
            simulation_id=simulation_id,
            event_type=str(_first(
                item.get("attack_type"),
                item.get("kind"),
                item.get("rule_id"),
                default="security_alert",
            )),
            activity=str(_first(item.get("title"), item.get("description"), default="Blue alert")),
            technique_id=_first(
                item.get("technique_id"),
                metadata.get("technique_id"),
                metadata.get("mitre_technique"),
            ),
            timestamp=_first(item.get("timestamp"), item.get("created_at")),
            asset_id=_first(item.get("asset_id"), metadata.get("asset_id")),
            target=_first(item.get("target"), metadata.get("target")),
            status=str(item.get("status") or "detected"),
            related_red_event_id=item.get("related_red_event_id"),
            correlation_id=_first(item.get("correlation_id"), metadata.get("correlation_id")),
            severity=item.get("severity"),
            details={
                **metadata,
                "description": item.get("description"),
                "evidence": _plain(evidence),
                "telemetry_event_ids": _plain(telemetry_ids),
                "incident_id": item.get("incident_id"),
            },
        ))

    return events


def _normalize_finding(raw: Any, index: int) -> dict[str, Any]:
    item = _dict(raw)

    severity = str(item.get("severity") or "unknown").lower()
    if severity == "moderate":
        severity = "medium"
    if severity not in {"unknown", "info", "low", "medium", "high", "critical"}:
        severity = "unknown"

    status = str(item.get("status") or "observed").lower()
    if status not in {"observed", "confirmed", "mitigated", "false_positive", "informational"}:
        status = "observed"

    evidence = item.get("evidence") or []
    if isinstance(evidence, Mapping):
        evidence = [dict(evidence)]
    elif not isinstance(evidence, list):
        evidence = [{"details": str(evidence)}]

    return {
        "finding_id": str(_first(
            item.get("finding_id"), item.get("id"), default=f"purple-{index + 1}"
        )),
        "kind": str(_first(item.get("kind"), item.get("type"), default="detection_gap")),
        "title": str(_first(item.get("title"), item.get("name"), default="Purple finding")),
        "description": str(item.get("description") or item.get("recommendation") or ""),
        "severity": severity,
        "status": status,
        "confidence": item.get("confidence"),
        "evidence": [_dict(entry) for entry in evidence],
        "metadata": _dict(item.get("metadata")),
    }


async def _emit(emit_event, event_type: str, message: str, data: dict[str, Any]) -> None:
    if emit_event is None:
        return
    outcome = emit_event(event_type, message, _plain(data))
    if inspect.isawaitable(outcome):
        await outcome


class PurpleAdapter:
    """Analyze the completed Red and Blue results for one assessment."""

    async def run(self, target, config, emit_event, context) -> dict[str, Any]:
        del config

        prior = context.prior_results or {}
        red_result = _dict(prior.get("red"))
        blue_result = _dict(prior.get("blue"))

        # Assessment orchestrator wraps each result with status/result.
        if isinstance(red_result.get("result"), Mapping):
            red_result = _dict(red_result["result"])
        if isinstance(blue_result.get("result"), Mapping):
            blue_result = _dict(blue_result["result"])

        if not red_result or not blue_result:
            raise ValueError("Purple requires completed Red and Blue results.")

        simulation_id = str(context.assessment_id or context.run_id)

        red_events = _red_events(red_result, simulation_id)
        blue_events = _blue_events(blue_result, simulation_id)

        if not red_events:
            raise ValueError("Purple received no usable Red execution events.")
        await _emit(
            emit_event,
            "purple.analysis.started",
            "Purple started correlating Red activity with Blue detections.",
            {"red_events": len(red_events), "blue_events": len(blue_events)},
        )

        print("\n========== PURPLE RED EVENTS ==========")
        for event in red_events:
            print({
                "event_id": event.event_id,
                "technique_id": event.technique_id,
                "target": event.target,
                "asset_id": event.asset_id,
                "timestamp": event.timestamp,
                "correlation_id": event.correlation_id,
            })

        print("\n========== PURPLE BLUE EVENTS ==========")
        for event in blue_events:
            print({
                "event_id": event.event_id,
                "technique_id": event.technique_id,
                "target": event.target,
                "asset_id": event.asset_id,
                "timestamp": event.timestamp,
                "related_red_event_id": event.related_red_event_id,
                "correlation_id": event.correlation_id,
            })

        # Reuse the same analysis pipeline as the standalone Purple endpoint.
        correlations = correlate_events(red_events, blue_events)
        gap_findings = analyze_detection_gaps(correlations)
        mitre_coverage = map_red_events(red_events)
        risk = calculate_risk(gap_findings)
        score = calculate_security_score(correlations) or {}
        recommendations = generate_recommendations(gap_findings)

        report = generate_report(
            simulation_id=simulation_id,
            correlations=correlations,
            findings=gap_findings,
            recommendations=recommendations,
            risk=risk,
            score=score,
            mitre_coverage=mitre_coverage,
        )

        report_data = _dict(report)
        normalized_findings = [
            _normalize_finding(item, index)
            for index, item in enumerate(gap_findings)
        ]

        risk_data = _dict(risk)
        score_data = _dict(score)

        metrics = {
            "red_events_analyzed": len(red_events),
            "blue_alerts_analyzed": len(blue_events),
            "correlations": len(correlations) if hasattr(correlations, "__len__") else 0,
            "detection_gaps": len(normalized_findings),
        }

        for key in ("score", "security_score", "overall_score"):
            value = score_data.get(key)
            if isinstance(value, (int, float, bool)):
                metrics["security_score"] = value
                break

        risk_score = risk_data.get("score")
        if isinstance(risk_score, (int, float, bool)):
            metrics["risk_score"] = risk_score

        summary = _first(
            report_data.get("summary"),
            report_data.get("message"),
            default=f"Purple analyzed {len(red_events)} Red events and {len(blue_events)} Blue alerts, identifying {len(normalized_findings)} detection gaps.",
        )
        if not isinstance(summary, str):
            summary = str(summary)

        output_data = {
            "report": report_data,
            "correlations": _plain(correlations),
            "mitre_coverage": _plain(mitre_coverage),
            "risk_assessment": risk_data,
            "security_score": score_data,
            "recommendations": _plain(recommendations),
        }

        await _emit(
            emit_event,
            "purple.analysis.completed",
            summary,
            {"metrics": metrics, "finding_count": len(normalized_findings)},
        )

        return {
            "schema_version": "1.0",
            "summary": summary,
            "findings": normalized_findings,
            "metrics": metrics,
            "data": output_data,
        }


def register() -> None:
    from backend.services.agent_registry import register_agent_runner
    register_agent_runner("purple", PurpleAdapter())