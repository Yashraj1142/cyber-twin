from agents.blue.detector import DetectionEngine
from agents.blue.models import SecurityEvent


def make_event(
    user_id="101",
    owner_id="102",
    policy_allowed=False,
    access_granted=True,
):

    return SecurityEvent(
        event_type="http_request",
        source_ip="192.168.1.50",
        target="demo_application",
        action="request",
        metadata={
            "user_id": user_id,
            "resource_id": "resource-102",
            "resource_owner_id": owner_id,
            "policy_allowed": policy_allowed,
            "access_granted": access_granted,
            "request_path": "/api/resources/102",
            "status_code": 200 if access_granted else 403,
        },
    ).to_dict()


def test_authorized_own_resource():

    detector = DetectionEngine()

    assert detector.analyze(
        make_event(
            user_id="102",
            owner_id="102",
            policy_allowed=True,
        )
    ) is None


def test_legitimate_shared_resource():

    detector = DetectionEngine()

    assert detector.analyze(
        make_event(policy_allowed=True)
    ) is None


def test_broken_access_control():

    detector = DetectionEngine()

    alert = detector.analyze(make_event())

    assert alert is not None
    assert alert["rule_id"] == "BLUE-ACCESS-001"
    assert alert["attack_type"] == "broken_access_control"
    assert alert["severity"] == "HIGH"


def test_denied_unauthorized_access():

    detector = DetectionEngine()

    alert = detector.analyze(
        make_event(access_granted=False)
    )

    assert alert is not None
    assert alert["severity"] == "MEDIUM"
    assert alert["attack_type"] == (
        "unauthorized_access_attempt"
    )


def test_missing_identity():

    detector = DetectionEngine()

    assert detector.analyze(
        make_event(user_id=None)
    ) is None


def test_missing_policy_information():

    detector = DetectionEngine()

    assert detector.analyze(
        make_event(policy_allowed=None)
    ) is None


def test_invalid_policy_information():

    detector = DetectionEngine()

    assert detector.analyze(
        make_event(policy_allowed="false")
    ) is None


def test_missing_access_outcome():

    detector = DetectionEngine()

    assert detector.analyze(
        make_event(access_granted=None)
    ) is None