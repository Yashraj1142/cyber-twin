from datetime import datetime, timedelta, timezone

from agents.blue.detector import DetectionEngine
from agents.blue.models import SecurityEvent


BASE_TIME = datetime(
    2026, 12, 4, 12, 0, tzinfo=timezone.utc
)


def make_event(
    seconds=0,
    status_code=200,
    source_ip="192.168.1.50",
    path="/api/login",
    rate_limit_expected=True,
):

    return SecurityEvent(
        event_type="http_request",
        source_ip=source_ip,
        target="demo_application",
        action="request",
        timestamp=(
            BASE_TIME + timedelta(seconds=seconds)
        ).isoformat(),
        metadata={
            "request_path": path,
            "status_code": status_code,
            "rate_limit_expected": rate_limit_expected,
        },
    ).to_dict()


def test_normal_request():

    detector = DetectionEngine()

    assert detector.analyze(make_event()) is None


def test_below_threshold():

    detector = DetectionEngine()

    for i in range(9):
        assert detector.analyze(
            make_event(seconds=i)
        ) is None


def test_rate_limit_weakness():

    detector = DetectionEngine()

    for i in range(10):
        alert = detector.analyze(
            make_event(seconds=i)
        )

    assert alert is not None
    assert alert["rule_id"] == "BLUE-RATE-001"
    assert alert["severity"] == "HIGH"
    assert alert["attack_type"] == (
        "potential_rate_limit_weakness"
    )


def test_rate_limit_triggered():

    detector = DetectionEngine()

    for i in range(9):
        detector.analyze(make_event(seconds=i))

    alert = detector.analyze(
        make_event(seconds=9, status_code=429)
    )

    assert alert is not None
    assert alert["severity"] == "MEDIUM"
    assert alert["attack_type"] == "rate_limit_triggered"


def test_expired_requests():

    detector = DetectionEngine()

    for i in range(10):
        assert detector.analyze(
            make_event(seconds=i * 20)
        ) is None


def test_different_sources():

    detector = DetectionEngine()

    for i in range(10):
        assert detector.analyze(
            make_event(
                seconds=i,
                source_ip=f"192.168.1.{i + 1}",
            )
        ) is None


def test_different_endpoints():

    detector = DetectionEngine()

    for i in range(10):
        assert detector.analyze(
            make_event(
                seconds=i,
                path=f"/api/page/{i}",
            )
        ) is None


def test_no_expected_rate_limit():

    detector = DetectionEngine()

    for i in range(10):
        alert = detector.analyze(
            make_event(
                seconds=i,
                rate_limit_expected=False,
            )
        )

    assert alert is not None
    assert alert["severity"] == "MEDIUM"
    assert alert["attack_type"] == "excessive_request_rate"