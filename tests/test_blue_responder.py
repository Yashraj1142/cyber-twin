import pytest

from agents.blue.responder import ResponseEngine


@pytest.mark.parametrize(
    "attack_type, expected_action",
    [
        (
            "brute_force",
            "BLOCK_SOURCE_IP",
        ),
        (
            "suspicious_successful_login",
            "INVESTIGATE_SESSION",
        ),
        (
            "endpoint_enumeration",
            "MONITOR_AND_RATE_LIMIT",
        ),
        (
            "sql_injection_attempt",
            "RESTRICT_SUSPICIOUS_REQUESTS",
        ),
        (
            "broken_access_control",
            "RESTRICT_RESOURCE_ACCESS",
        ),
        (
            "unauthorized_access_attempt",
            "INVESTIGATE_ACCESS_ATTEMPT",
        ),
        (
            "excessive_request_rate",
            "APPLY_RATE_LIMIT",
        ),
        (
            "rate_limit_triggered",
            "MONITOR_RATE_LIMIT",
        ),
        (
            "potential_rate_limit_weakness",
            "ENFORCE_RATE_LIMIT",
        ),
    ],
)
def test_attack_specific_response(
    attack_type,
    expected_action,
):

    responder = ResponseEngine()

    result = responder.respond({
        "alert_id": "test-alert",
        "attack_type": attack_type,
        "severity": "HIGH",
        "source_ip": "192.168.1.50",
    })

    assert result["recommended_action"] == (
        expected_action
    )

    assert result["response_mode"] == (
        "SIMULATION"
    )


def test_unknown_attack():

    responder = ResponseEngine()

    result = responder.respond({
        "attack_type": "unknown",
        "severity": "MEDIUM",
    })

    assert result["recommended_action"] == (
        "INVESTIGATE"
    )


def test_invalid_alert():

    responder = ResponseEngine()

    with pytest.raises(ValueError):
        responder.respond(None)