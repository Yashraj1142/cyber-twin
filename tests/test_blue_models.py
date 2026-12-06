from agents.blue.models import (
    SecurityEvent,
    SecurityAlert,
    SecurityIncident,
    DefensiveResponse,
    BlueAgentState,
)


def test_security_event():
    event = SecurityEvent(
        event_type="authentication",
        source_ip="192.168.1.50",
        action="login",
        status="failed",
    )

    assert event.event_id
    assert event.timestamp
    assert event.to_dict()["status"] == "failed"


def test_security_alert():
    alert = SecurityAlert(
        rule_id="BLUE-AUTH-001",
        attack_type="brute_force",
        severity="HIGH",
        confidence=0.95,
        source_ip="192.168.1.50",
        mitre_technique="T1110",
    )

    assert alert.alert_id
    assert alert.severity == "HIGH"
    assert alert.mitre_technique == "T1110"


def test_security_incident():
    incident = SecurityIncident(
        alert_id="test-alert",
        attack_type="brute_force",
        source_ip="192.168.1.50",
        severity="HIGH",
        risk_score=75,
        recommended_action="BLOCK_SOURCE_IP",
    )

    assert incident.risk_score == 75
    assert incident.status == "OPEN"


def test_defensive_response():
    response = DefensiveResponse(
        alert_id="test-alert",
        recommended_action="BLOCK_SOURCE_IP",
        source_ip="192.168.1.50",
    )

    assert response.response_mode == "SIMULATION"
    assert response.status == "RECOMMENDED"


def test_blue_agent_state():
    state = BlueAgentState()

    assert state.agent == "blue"
    assert state.status == "IDLE"
    assert state.events_processed == 0
    assert state.alerts == []


def test_independent_state():
    first = BlueAgentState()
    second = BlueAgentState()

    first.events_processed += 1

    assert second.events_processed == 0
    assert first.alerts is not second.alerts