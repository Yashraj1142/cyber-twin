from datetime import datetime, timedelta, timezone

from agents.blue.detector import DetectionEngine
from agents.blue.models import SecurityEvent


BASE_TIME = datetime(
    2026, 12, 4, 12, 0, tzinfo=timezone.utc
)


def make_event(
    path="/",
    status_code=200,
    seconds=0,
    source_ip="192.168.1.50",
    indicators=None,
    database_error=False,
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
            "input_security_indicators":
                indicators or [],
            "database_error": database_error,
        },
    ).to_dict()


def test_normal_http_request():

    detector = DetectionEngine()

    assert detector.analyze(make_event()) is None


def test_endpoint_enumeration():

    detector = DetectionEngine()

    paths = [
        ("/", 200),
        ("/login", 200),
        ("/api", 404),
        ("/admin", 404),
        ("/dashboard", 404),
    ]

    for i, (path, status) in enumerate(paths):

        alert = detector.analyze(
            make_event(
                path=path,
                status_code=status,
                seconds=i,
            )
        )

        if i < 4:
            assert alert is None

    assert alert is not None
    assert alert["rule_id"] == "BLUE-WEB-001"
    assert alert["attack_type"] == "endpoint_enumeration"


def test_normal_browsing():

    detector = DetectionEngine()

    for i in range(10):

        assert detector.analyze(
            make_event(
                path=f"/page/{i}",
                status_code=200,
                seconds=i,
            )
        ) is None


def test_repeated_same_endpoint():

    detector = DetectionEngine()

    for i in range(10):

        alert = detector.analyze(
            make_event(
                path="/login",
                status_code=404,
                seconds=i,
            )
        )

        if i < 9:
            assert alert is None

    assert alert is not None

    assert alert["rule_id"] == "BLUE-RATE-001"

    assert alert["attack_type"] == (
        "excessive_request_rate"
    )


def test_expired_enumeration_history():

    detector = DetectionEngine()

    for i in range(5):

        assert detector.analyze(
            make_event(
                path=f"/page/{i}",
                status_code=404,
                seconds=i * 120,
            )
        ) is None


def test_sql_injection_indicator():

    detector = DetectionEngine()

    alert = detector.analyze(
        make_event(
            path="/search",
            indicators=["sql_syntax_anomaly"],
        )
    )

    assert alert is not None
    assert alert["rule_id"] == "BLUE-WEB-002"
    assert alert["severity"] == "MEDIUM"


def test_sql_injection_with_database_error():

    detector = DetectionEngine()

    alert = detector.analyze(
        make_event(
            path="/search",
            indicators=["unexpected_sql_operator"],
            database_error=True,
        )
    )

    assert alert is not None
    assert alert["severity"] == "HIGH"


def test_database_error_alone():

    detector = DetectionEngine()

    assert detector.analyze(
        make_event(database_error=True)
    ) is None