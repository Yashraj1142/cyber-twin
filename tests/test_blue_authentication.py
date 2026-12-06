from datetime import datetime, timedelta, timezone

from agents.blue.detector import DetectionEngine
from agents.blue.models import SecurityEvent


BASE_TIME = datetime(
    2026, 12, 4, 12, 0, tzinfo=timezone.utc
)


def make_event(
    status="failed",
    source_ip="192.168.1.50",
    username="admin",
    seconds=0,
):

    return SecurityEvent(
        event_type="authentication",
        source_ip=source_ip,
        target=username,
        action="login",
        status=status,
        timestamp=(
            BASE_TIME + timedelta(seconds=seconds)
        ).isoformat(),
        metadata={"username": username},
    ).to_dict()


def test_normal_failed_login():

    detector = DetectionEngine()

    assert detector.analyze(make_event()) is None


def test_brute_force():

    detector = DetectionEngine()

    for i in range(4):
        assert detector.analyze(
            make_event(seconds=i)
        ) is None

    alert = detector.analyze(
        make_event(seconds=4)
    )

    assert alert is not None
    assert alert["attack_type"] == "brute_force"
    assert alert["severity"] == "HIGH"
    assert alert["mitre_technique"] == "T1110"


def test_suspicious_successful_login():

    detector = DetectionEngine()

    detector.analyze(make_event(seconds=0))
    detector.analyze(make_event(seconds=1))

    alert = detector.analyze(
        make_event(status="success", seconds=2)
    )

    assert alert is not None
    assert alert["rule_id"] == "BLUE-AUTH-002"
    assert alert["severity"] == "MEDIUM"


def test_normal_successful_login():

    detector = DetectionEngine()

    assert detector.analyze(
        make_event(status="success")
    ) is None


def test_expired_failures():

    detector = DetectionEngine()

    for i in range(4):
        detector.analyze(make_event(seconds=i))

    assert detector.analyze(
        make_event(seconds=120)
    ) is None


def test_different_source_ips():

    detector = DetectionEngine()

    for i in range(5):
        assert detector.analyze(
            make_event(
                source_ip=f"192.168.1.{i + 1}",
                seconds=i,
            )
        ) is None


def test_different_accounts():

    detector = DetectionEngine()

    detector.analyze(
        make_event(username="user_a", seconds=0)
    )

    detector.analyze(
        make_event(username="user_a", seconds=1)
    )

    assert detector.analyze(
        make_event(
            username="user_b",
            status="success",
            seconds=2,
        )
    ) is None


def test_unknown_source():

    detector = DetectionEngine()

    for i in range(5):
        assert detector.analyze(
            make_event(source_ip="unknown", seconds=i)
        ) is None