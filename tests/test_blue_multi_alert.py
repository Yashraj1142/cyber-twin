from datetime import datetime, timedelta, timezone

from agents.blue.detector import DetectionEngine
from agents.blue.models import SecurityEvent


BASE_TIME = datetime(
    2026, 12, 5, 12, 0, tzinfo=timezone.utc
)


def make_event(seconds=0, indicators=None):

    return SecurityEvent(
        event_type="http_request",
        source_ip="192.168.1.50",
        target="demo_application",
        action="request",
        timestamp=(
            BASE_TIME + timedelta(seconds=seconds)
        ).isoformat(),
        metadata={
            "request_path": "/search",
            "status_code": 200,
            "rate_limit_expected": True,
            "input_security_indicators":
                indicators or [],
        },
    ).to_dict()


def test_no_alerts():

    detector = DetectionEngine()

    assert detector.analyze_all(make_event()) == []


def test_single_alert():

    detector = DetectionEngine()

    alerts = detector.analyze_all(
        make_event(
            indicators=["sql_syntax_anomaly"]
        )
    )

    assert len(alerts) == 1

    assert alerts[0]["rule_id"] == "BLUE-WEB-002"


def test_multiple_alerts():

    detector = DetectionEngine()

    for i in range(9):

        assert detector.analyze_all(
            make_event(seconds=i)
        ) == []

    alerts = detector.analyze_all(
        make_event(
            seconds=9,
            indicators=["sql_syntax_anomaly"],
        )
    )

    rule_ids = {
        alert["rule_id"]
        for alert in alerts
    }

    assert len(alerts) == 2

    assert "BLUE-WEB-002" in rule_ids
    assert "BLUE-RATE-001" in rule_ids


def test_backward_compatibility():

    detector = DetectionEngine()

    alert = detector.analyze(
        make_event(
            indicators=["sql_syntax_anomaly"]
        )
    )

    assert isinstance(alert, dict)

    assert alert["rule_id"] == "BLUE-WEB-002"