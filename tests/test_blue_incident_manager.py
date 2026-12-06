from datetime import datetime, timedelta, timezone
from uuid import uuid4

from agents.blue.incident_manager import IncidentManager


BASE_TIME = datetime(
    2026, 12, 5, 12, 0, tzinfo=timezone.utc
)


def timestamp(seconds=0):

    return (
        BASE_TIME + timedelta(seconds=seconds)
    ).isoformat()


def make_alert(
    rule_id="BLUE-AUTH-001",
    source_ip="192.168.1.50",
    severity="HIGH",
    target="demo_application",
):

    return {
        "alert_id": str(uuid4()),
        "event_id": str(uuid4()),
        "rule_id": rule_id,
        "attack_type": "brute_force",
        "severity": severity,
        "confidence": 0.95,
        "source_ip": source_ip,
        "target": target,
        "evidence": {},
    }


def test_create_incident():

    manager = IncidentManager()

    incident = manager.process_alert(
        make_alert(), timestamp()
    )

    assert incident["status"] == "OPEN"
    assert incident["risk_score"] == 75
    assert incident["occurrence_count"] == 1


def test_group_related_alerts():

    manager = IncidentManager()

    first = manager.process_alert(
        make_alert(), timestamp()
    )

    second = manager.process_alert(
        make_alert(), timestamp(10)
    )

    assert first["incident_id"] == second["incident_id"]
    assert second["occurrence_count"] == 2
    assert len(manager.get_incidents()) == 1


def test_accumulate_evidence():

    manager = IncidentManager()

    first = make_alert()
    second = make_alert()

    manager.process_alert(first, timestamp())

    incident = manager.process_alert(
        second, timestamp(10)
    )

    assert len(incident["related_event_ids"]) == 2
    assert len(incident["related_alert_ids"]) == 2


def test_different_rules():

    manager = IncidentManager()

    manager.process_alert(
        make_alert(), timestamp()
    )

    manager.process_alert(
        make_alert(rule_id="BLUE-WEB-002"),
        timestamp(10),
    )

    assert len(manager.get_incidents()) == 2


def test_different_sources():

    manager = IncidentManager()

    manager.process_alert(
        make_alert(), timestamp()
    )

    manager.process_alert(
        make_alert(source_ip="192.168.1.51"),
        timestamp(10),
    )

    assert len(manager.get_incidents()) == 2


def test_expired_correlation_window():

    manager = IncidentManager()

    manager.process_alert(
        make_alert(), timestamp()
    )

    manager.process_alert(
        make_alert(), timestamp(301)
    )

    assert len(manager.get_incidents()) == 2


def test_severity_escalation():

    manager = IncidentManager()

    manager.process_alert(
        make_alert(severity="MEDIUM"),
        timestamp(),
    )

    incident = manager.process_alert(
        make_alert(severity="HIGH"),
        timestamp(10),
    )

    assert incident["severity"] == "HIGH"
    assert incident["risk_score"] == 75


def test_close_incident():

    manager = IncidentManager()

    incident = manager.process_alert(
        make_alert(), timestamp()
    )

    incident_id = incident["incident_id"]

    assert manager.close_incident(incident_id)

    assert manager.get_incident(
        incident_id
    )["status"] == "CLOSED"

    manager.process_alert(
        make_alert(), timestamp(10)
    )

    assert len(manager.get_incidents()) == 2


def test_duplicate_alert():

    manager = IncidentManager()

    alert = make_alert()

    manager.process_alert(alert, timestamp())

    incident = manager.process_alert(
        alert, timestamp(10)
    )

    assert incident["occurrence_count"] == 1