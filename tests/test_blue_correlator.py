from datetime import datetime, timedelta, timezone

from agents.blue.config import DetectionConfig
from agents.blue.correlator import AlertCorrelator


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
):

    return {
        "rule_id": rule_id,
        "source_ip": source_ip,
        "target": "demo_application",
        "severity": severity,
    }


def test_new_event():

    correlator = AlertCorrelator(DetectionConfig())

    assert correlator.is_duplicate_event("event-1") is False


def test_duplicate_event():

    correlator = AlertCorrelator(DetectionConfig())

    correlator.is_duplicate_event("event-1")

    assert correlator.is_duplicate_event("event-1") is True


def test_first_alert():

    correlator = AlertCorrelator(DetectionConfig())

    assert correlator.should_publish(
        make_alert(), timestamp()
    ) is True


def test_suppress_repeated_alert():

    correlator = AlertCorrelator(DetectionConfig())

    correlator.should_publish(
        make_alert(), timestamp()
    )

    assert correlator.should_publish(
        make_alert(), timestamp(10)
    ) is False


def test_alert_after_cooldown():

    correlator = AlertCorrelator(DetectionConfig())

    correlator.should_publish(
        make_alert(), timestamp()
    )

    assert correlator.should_publish(
        make_alert(), timestamp(61)
    ) is True


def test_different_attack_rule():

    correlator = AlertCorrelator(DetectionConfig())

    correlator.should_publish(
        make_alert(), timestamp()
    )

    assert correlator.should_publish(
        make_alert(rule_id="BLUE-WEB-002"),
        timestamp(1),
    ) is True


def test_different_source():

    correlator = AlertCorrelator(DetectionConfig())

    correlator.should_publish(
        make_alert(), timestamp()
    )

    assert correlator.should_publish(
        make_alert(source_ip="192.168.1.51"),
        timestamp(1),
    ) is True


def test_severity_escalation():

    correlator = AlertCorrelator(DetectionConfig())

    correlator.should_publish(
        make_alert(), timestamp()
    )

    assert correlator.should_publish(
        make_alert(severity="CRITICAL"),
        timestamp(1),
    ) is True


def test_statistics():

    correlator = AlertCorrelator(DetectionConfig())

    correlator.is_duplicate_event("event-1")
    correlator.is_duplicate_event("event-1")

    correlator.should_publish(
        make_alert(), timestamp()
    )

    correlator.should_publish(
        make_alert(), timestamp(5)
    )

    stats = correlator.get_statistics()

    assert stats["duplicate_events"] == 1
    assert stats["suppressed_alerts"] == 1