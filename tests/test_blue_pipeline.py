from datetime import datetime, timedelta, timezone

from agents.blue.blue_agent import BlueAgent


BASE_TIME = datetime(
    2026, 12, 5, 12, 0, tzinfo=timezone.utc
)


def make_event(seconds=0, event_id=None):

    event = {
        "event_type": "authentication",
        "source_ip": "192.168.1.50",
        "target": "admin",
        "action": "login",
        "status": "failed",
        "timestamp": (
            BASE_TIME + timedelta(seconds=seconds)
        ).isoformat(),
        "metadata": {
            "username": "admin"
        },
    }

    if event_id is not None:
        event["event_id"] = event_id

    return event


def test_normal_event():

    blue = BlueAgent()

    result = blue.process_event(make_event())

    assert result["alerts"] == []
    assert result["incidents"] == []
    assert result["duplicate"] is False


def test_complete_detection_pipeline():

    blue = BlueAgent()

    for i in range(5):

        result = blue.process_event(
            make_event(seconds=i)
        )

    assert len(result["alerts"]) == 1
    assert len(result["incidents"]) == 1
    assert len(result["responses"]) == 1

    assert result["alert"]["attack_type"] == (
        "brute_force"
    )


def test_duplicate_event_handling():

    blue = BlueAgent()

    event = make_event(event_id="event-001")

    blue.process_event(event)

    result = blue.process_event(event)

    assert result["duplicate"] is True

    status = blue.get_status()

    assert status["events_processed"] == 1
    assert status["duplicate_events"] == 1


def test_alert_suppression():

    blue = BlueAgent()

    for i in range(10):

        blue.process_event(
            make_event(seconds=i)
        )

    status = blue.get_status()

    assert status["events_processed"] == 10
    assert status["detections_total"] == 6
    assert status["alerts_generated"] == 1
    assert status["suppressed_alerts"] == 5


def test_incident_correlation():

    blue = BlueAgent()

    for i in range(10):

        blue.process_event(
            make_event(seconds=i)
        )

    incidents = blue.get_incidents()

    assert len(incidents) == 1

    assert incidents[0]["occurrence_count"] == 6

    assert len(
        incidents[0]["related_event_ids"]
    ) == 10


def test_advanced_risk_scoring():

    blue = BlueAgent()

    for i in range(5):

        result = blue.process_event(
            make_event(seconds=i)
        )

    incident = result["incident"]

    assert 0 <= incident["risk_score"] <= 100

    assert "risk_level" in incident
    assert "risk_breakdown" in incident


def test_risk_increases_with_evidence():

    blue = BlueAgent()

    for i in range(5):

        result = blue.process_event(
            make_event(seconds=i)
        )

    initial_risk = result["incident"]["risk_score"]

    for i in range(5, 10):

        result = blue.process_event(
            make_event(seconds=i)
        )

    final_risk = result["incident"]["risk_score"]

    assert final_risk > initial_risk


def test_response_recommendation():

    blue = BlueAgent()

    for i in range(5):

        blue.process_event(
            make_event(seconds=i)
        )

    responses = blue.get_responses()

    assert len(responses) == 1

    assert responses[0]["recommended_action"] == (
        "BLOCK_SOURCE_IP"
    )

    assert responses[0]["response_mode"] == (
        "SIMULATION"
    )


def test_backward_compatibility():

    blue = BlueAgent()

    for i in range(5):

        result = blue.process_event(
            make_event(seconds=i)
        )

    assert result["alert"] is not None
    assert result["incident"] is not None

def test_risk_persistence():

    blue = BlueAgent()

    for i in range(5):
        result = blue.process_event(
            make_event(seconds=i)
        )

    stored = blue.get_incidents()[0]

    assert stored["risk_score"] == result["incident"]["risk_score"]

    assert stored["risk_level"] == result["incident"]["risk_level"]

    assert stored["risk_breakdown"] == result["incident"]["risk_breakdown"]