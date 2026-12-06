from agents.blue.risk_engine import RiskEngine


def make_alert(
    severity="HIGH",
    confidence=0.95,
    evidence=None,
):

    return {
        "severity": severity,
        "confidence": confidence,
        "evidence": evidence or {},
    }


def test_risk_score_range():

    engine = RiskEngine()

    result = engine.calculate(make_alert())

    assert 0 <= result["risk_score"] <= 100


def test_higher_severity():

    engine = RiskEngine()

    low = engine.calculate(
        make_alert(severity="LOW")
    )

    high = engine.calculate(
        make_alert(severity="HIGH")
    )

    assert high["risk_score"] > low["risk_score"]


def test_higher_confidence():

    engine = RiskEngine()

    low = engine.calculate(
        make_alert(confidence=0.3)
    )

    high = engine.calculate(
        make_alert(confidence=0.95)
    )

    assert high["risk_score"] > low["risk_score"]


def test_brute_force_evidence():

    engine = RiskEngine()

    first = engine.calculate(
        make_alert(
            evidence={"failed_attempts": 5}
        )
    )

    second = engine.calculate(
        make_alert(
            evidence={"failed_attempts": 10}
        )
    )

    assert second["risk_score"] > first["risk_score"]


def test_sql_injection_evidence():

    engine = RiskEngine()

    first = engine.calculate(
        make_alert(
            evidence={
                "matched_indicators": ["sql_anomaly"]
            }
        )
    )

    second = engine.calculate(
        make_alert(
            evidence={
                "matched_indicators": ["sql_anomaly"],
                "database_error": True,
            }
        )
    )

    assert second["risk_score"] > first["risk_score"]


def test_broken_access_control():

    engine = RiskEngine()

    denied = engine.calculate(
        make_alert(
            evidence={
                "policy_allowed": False,
                "access_granted": False,
            }
        )
    )

    granted = engine.calculate(
        make_alert(
            evidence={
                "policy_allowed": False,
                "access_granted": True,
            }
        )
    )

    assert granted["risk_score"] > denied["risk_score"]


def test_repeated_incidents():

    engine = RiskEngine()

    first = engine.calculate(
        make_alert(),
        occurrence_count=1,
    )

    repeated = engine.calculate(
        make_alert(),
        occurrence_count=10,
    )

    assert repeated["risk_score"] > first["risk_score"]


def test_maximum_risk():

    engine = RiskEngine()

    result = engine.calculate(
        make_alert(
            severity="CRITICAL",
            confidence=1.0,
            evidence={
                "failed_attempts": 100,
                "database_error": True,
                "policy_allowed": False,
                "access_granted": True,
            },
        ),
        occurrence_count=100,
    )

    assert result["risk_score"] == 100
    assert result["risk_level"] == "CRITICAL"


def test_risk_breakdown():

    engine = RiskEngine()

    result = engine.calculate(make_alert())

    assert "severity_score" in result["breakdown"]
    assert "confidence_score" in result["breakdown"]
    assert "evidence_score" in result["breakdown"]
    assert "recurrence_score" in result["breakdown"]