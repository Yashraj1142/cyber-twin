import pytest

from agents.core.state_machine import (
    AgentState,
    AgentStateMachine,
)

from agents.red.planner import (
    AttackStep,
    RedPlanner,
)

from agents.red.selector import (
    RedToolSelector,
    ToolNotAllowedError,
)


# ============================================================
# TEST 1: ATTACK PLANNER
# ============================================================

def test_red_planner_creates_expected_attack_plan():

    planner = RedPlanner()

    plan = planner.create_plan(
        "http://localhost:3000"
    )

    assert len(plan.steps) == 7

    assert plan.steps[0].step_id == "RED-001"
    assert plan.steps[0].action == "http_recon"
    assert plan.steps[0].mitre_technique == "T1595"

    assert plan.steps[1].step_id == "RED-002"
    assert plan.steps[1].action == "security_header_check"

    assert plan.steps[2].step_id == "RED-003"
    assert plan.steps[2].action == "auth_bruteforce"
    assert plan.steps[2].mitre_technique == "T1110"

    assert plan.steps[3].step_id == "RED-004"
    assert plan.steps[3].action == "endpoint_enumeration"
    assert plan.steps[3].mitre_technique == "T1595"

    assert plan.steps[4].step_id == "RED-005"
    assert plan.steps[4].action == "sql_injection_check"

    assert plan.steps[5].step_id == "RED-006"
    assert plan.steps[5].action == "access_control_check"

    assert plan.steps[6].step_id == "RED-007"
    assert plan.steps[6].action == "rate_limit_check"



# ============================================================
# TEST 2: SELECTOR ALLOWS APPROVED TOOLS
# ============================================================

def test_selector_allows_approved_actions():

    planner = RedPlanner()
    selector = RedToolSelector()

    plan = planner.create_plan(
        "http://localhost:3000"
    )

    for step in plan.steps:

        tool = selector.select(step)

        assert tool.action == step.action


# ============================================================
# TEST 3: SELECTOR BLOCKS UNKNOWN ACTION
# ============================================================

def test_selector_rejects_unapproved_action():

    selector = RedToolSelector()

    unsafe_step = AttackStep(
        step_id="TEST-001",
        name="Unapproved Action",
        action="arbitrary_shell",
        target="http://localhost:3000",
        description="Test policy rejection",
    )

    with pytest.raises(ToolNotAllowedError):

        selector.select(
            unsafe_step
        )


# ============================================================
# TEST 4: STATE MACHINE SUPPORTS MULTI-STEP LOOP
# ============================================================

def test_state_machine_supports_attack_loop():

    sm = AgentStateMachine()

    sm.transition(
        AgentState.RECONNAISSANCE
    )

    sm.transition(
        AgentState.PLANNING
    )

    # RED-001

    sm.transition(
        AgentState.SELECTING
    )

    sm.transition(
        AgentState.EXECUTING
    )

    sm.transition(
        AgentState.ANALYZING
    )

    # RED-002

    sm.transition(
        AgentState.SELECTING
    )

    sm.transition(
        AgentState.EXECUTING
    )

    sm.transition(
        AgentState.ANALYZING
    )

    # RED-003

    sm.transition(
        AgentState.SELECTING
    )

    sm.transition(
        AgentState.EXECUTING
    )

    sm.transition(
        AgentState.ANALYZING
    )

    sm.transition(
        AgentState.COMPLETED
    )

    assert sm.get_state() == "completed"


# ============================================================
# TEST 5: INVALID STATE TRANSITION IS BLOCKED
# ============================================================

def test_state_machine_rejects_invalid_transition():

    sm = AgentStateMachine()

    with pytest.raises(ValueError):

        sm.transition(
            AgentState.EXECUTING
        )

# ============================================================
# TEST 6: LANGGRAPH ORCHESTRATES COMPLETE RED PLAN
# ============================================================
def test_langgraph_orchestrates_complete_red_plan(monkeypatch):
    import orchestrator.langgraph_app as controller
    from orchestrator.communication import SimulationStore
    from agents.red.result import RedExecutionResult

    test_store = SimulationStore()

    monkeypatch.setattr(controller, "store", test_store)

    simulation = test_store.create(
        application_id="test-application",
        target="http://localhost:3000",
    )

    executed_steps = []

    def fake_execute(self, step, tool, on_event=None):
        executed_steps.append(step.step_id)

        if on_event:
            on_event({
                "type": "test.observation",
                "step_id": step.step_id,
                "synthetic": True,
            })

        return RedExecutionResult(
            step_id=step.step_id,
            action=step.action,
            message=f"{step.step_id} synthetic result",
            success=True,
            severity="info",
            data={"synthetic": True},
        )

    monkeypatch.setattr(
        controller.RedToolExecutor,
        "execute",
        fake_execute,
    )

    controller.run_red_simulation(simulation["id"])

    record = test_store.get(simulation["id"])

    expected_steps = [
        f"RED-{i:03d}" for i in range(1, 8)
    ]

    assert record["status"] == "red_complete"
    assert executed_steps == expected_steps

    assert len(record["red_results"]) == 7

    assert [
        result["step_id"]
        for result in record["red_results"]
    ] == expected_steps

    events = record["events"]

    assert any(
        event["type"] == "red.plan"
        for event in events
    )

    assert any(
        event["type"] == "red.completed"
        for event in events
    )

    completed_steps = [
        event["step_id"]
        for event in events
        if event["type"] == "red.step.completed"
    ]

    assert completed_steps == expected_steps

    assert not any(
        event["type"] == "simulation.failed"
        for event in events
    )

    for event in events:
        if event["type"] == "red.step.completed":
            assert "outcome" in event["data"]
            assert "success" in event["data"]
            assert "finding_type" in event["data"]
            assert "action" in event["data"]



# ============================================================
# TEST 7: ENDPOINT ENUMERATION STAYS BOUNDED
# ============================================================

def test_endpoint_enumeration_is_bounded(monkeypatch):

    from agents.red.executor import RedToolExecutor

    planner = RedPlanner()
    selector = RedToolSelector()
    executor = RedToolExecutor()

    # Generate the current Red attack plan
    plan = planner.create_plan(
        "http://localhost:3000"
    )

    # RED-004 = Endpoint Enumeration
    step = plan.steps[3]

    # Selector must explicitly allow RED-004
    tool = selector.select(step)

    requested_urls = []

    # Fake HTTP requests so this unit test does not
    # require the Flask demo target to be running.
    def fake_request(
        url,
        method,
        body=None,
        agent_request=False,
    ):
        requested_urls.append(url)

        # Simulate an existing endpoint
        if url.endswith("/health"):
            return 200, {}, b"OK"

        # 405 still means the route exists,
        # but GET is not an allowed method.
        if url.endswith("/api/login"):
            return 405, {}, b""

        # Everything else appears absent
        return 404, {}, b""

    # Replace the real HTTP request function
    # with our controlled fake implementation.
    monkeypatch.setattr(
        executor,
        "_request",
        fake_request,
    )

    result = executor.execute(
        step,
        tool,
    )
    
    assert result.step_id == "RED-004"
    assert result.action == "endpoint_enumeration"
    assert result.success is True

    assert "RED-004 ENDPOINTS:" in result.message

    discovered_routes = [
        item["route"]
        for item in result.data["discovered_endpoints"]
    ]

    assert "/health" in discovered_routes
    assert "/api/login" in discovered_routes

    # Verify Red checked exactly the predefined
    # bounded demo route list.
    assert len(requested_urls) == len(
        executor._demo_routes
    )

    # Verify Red did not request anything outside
    # the configured local-demo routes.
    assert requested_urls == [
        f"http://localhost:3000{route}"
        for route in executor._demo_routes
    ]



# ============================================================
# TEST 8: RESULT SERIALIZATION
# ============================================================

def test_red_result_is_json_serializable():
    import json
    from dataclasses import asdict
    from agents.red.result import RedExecutionResult

    result = RedExecutionResult(
        step_id="TEST-001",
        action="synthetic_assessment",
        message="Synthetic assessment completed",
        success=True,
        severity="info",
        outcome="passed",
        data={"synthetic": True},
    )

    payload = json.loads(json.dumps(asdict(result)))

    assert payload["success"] is True
    assert payload["outcome"] == "passed"
    assert payload["data"]["synthetic"] is True


# ============================================================
# TEST 9: EXECUTION AND SECURITY OUTCOME ARE SEPARATE
# ============================================================

def test_red_result_separates_execution_and_outcome():
    from agents.red.result import RedExecutionResult

    result = RedExecutionResult(
        step_id="TEST-002",
        action="synthetic_assessment",
        message="Assessment completed with a finding",
        success=True,
        severity="medium",
        finding_type="synthetic_finding",
        outcome="finding",
    )

    assert result.success is True
    assert result.outcome == "finding"


# ============================================================
# TEST 10: DEFAULT OUTCOME DOES NOT CLAIM SECURITY
# ============================================================

def test_red_result_default_outcome():
    from agents.red.result import RedExecutionResult

    result = RedExecutionResult(
        step_id="TEST-003",
        action="synthetic_assessment",
        message="Assessment result",
    )

    assert result.outcome == "not_evaluated"



# ============================================================
# TEST 11: UNSAFE TARGETS ARE REJECTED
# ============================================================

@pytest.mark.parametrize("target", [
    "http://example.com:3000",
    "http://localhost:8080",
    "http://127.0.0.1:5000",
    "http://user:password@localhost:3000",
    "http://localhost:3000?q=test",
    "http://localhost:3000#section",
    "http://localhost:3000/api/login",
    "https://localhost:3000",
    "file:///test.txt",
    "http://localhost",
])
def test_unsafe_targets_are_rejected(target):
    from agents.red.executor import (
        RedToolExecutor,
        UnsafeTargetError,
    )

    with pytest.raises(UnsafeTargetError):
        RedToolExecutor._validate_target(target)

# ============================================================
# TEST 12: MALFORMED TARGETS ARE REJECTED
# ============================================================

@pytest.mark.parametrize("target", [
    "",
    "not-a-url",
    "http://",
])
def test_malformed_targets_are_rejected(target):
    from agents.red.executor import (
        RedToolExecutor,
        UnsafeTargetError,
    )

    with pytest.raises(UnsafeTargetError):
        RedToolExecutor._validate_target(target)


@pytest.mark.parametrize("status, expected_outcome", [
    (200, "not_evaluated"),
    (404, "inconclusive"),
    (500, "inconclusive"),
    (503, "inconclusive"),
])
def test_security_header_response_handling(
    monkeypatch, status, expected_outcome
):
    from agents.red.executor import RedToolExecutor

    executor = RedToolExecutor()
    planner = RedPlanner()
    selector = RedToolSelector()

    step = planner.create_plan(
        "http://localhost:3000"
    ).steps[1]

    monkeypatch.setattr(
        executor,
        "_request",
        lambda *args, **kwargs: (status, {}, b""),
    )

    result = executor.execute(
        step,
        selector.select(step),
    )

    assert result.outcome == expected_outcome
    assert result.data["status"] == status
    assert result.finding_type is None

def test_recon_result_is_not_a_security_finding():
    from agents.red.result import RedExecutionResult

    result = RedExecutionResult(
        step_id="RED-001",
        action="http_recon",
        message="Synthetic service observation",
        success=True,
        outcome="not_evaluated",
        data={"status": 200},
    )

    assert result.success is True
    assert result.finding_type is None
    assert result.outcome == "not_evaluated"

def test_credential_audit_result_does_not_expose_password():
    import json
    from dataclasses import asdict
    from agents.red.result import RedExecutionResult

    result = RedExecutionResult(
        step_id="RED-003",
        action="auth_bruteforce",
        message="Synthetic authentication assessment",
        success=True,
        outcome="finding",
        finding_type="weak_demo_credentials",
        severity="high",
        data={
            "synthetic": True,
            "attempts": 1,
        },
    )

    payload = json.dumps(asdict(result))

    assert "password" not in payload.lower()
    assert result.success is True
    assert result.outcome == "finding"
    assert result.finding_type == "weak_demo_credentials"
    assert result.severity == "high"

@pytest.mark.parametrize(
    "baseline_valid, fixture_verified, observation, expected",
    [
        (True, True, "synthetic_safe", "passed"),
        (True, True, "synthetic_unsafe", "finding"),
        (False, True, "synthetic_unsafe", "inconclusive"),
        (True, True, "server_error", "inconclusive"),
        (True, True, "unknown", "inconclusive"),
        (True, False, "synthetic_unsafe", "not_applicable"),
        (True, True, "normal_text_containing_sql", "inconclusive"),
    ],
)
def test_sql_lab_classification(
    baseline_valid,
    fixture_verified,
    observation,
    expected,
):
    from agents.red.assessment import classify_sql_lab

    assert classify_sql_lab(
        baseline_valid,
        fixture_verified,
        observation,
    ) == expected

@pytest.mark.parametrize(
    "verified, protected, baseline, observation, expected",
    [
        (
            True, True, True,
            "synthetic_access_denied", "passed"
        ),
        (
            True, True, True,
            "synthetic_unauthorized_access", "finding"
        ),
        (
            True, False, True,
            "synthetic_unauthorized_access", "not_applicable"
        ),
        (
            True, None, True,
            "synthetic_unauthorized_access", "inconclusive"
        ),
        (
            True, True, False,
            "synthetic_unauthorized_access", "inconclusive"
        ),
        (
            True, True, True,
            "server_error", "inconclusive"
        ),
        (
            False, True, True,
            "synthetic_unauthorized_access", "not_applicable"
        ),
        (
            True, True, True,
            "unknown", "inconclusive"
        ),
    ],
)
def test_access_control_lab_classification(
    verified,
    protected,
    baseline,
    observation,
    expected,
):
    from agents.red.assessment import classify_access_control_lab

    assert classify_access_control_lab(
        verified,
        protected,
        baseline,
        observation,
    ) == expected

@pytest.mark.parametrize(
    "verified, baseline, observation, expected",
    [
        (
            True, True,
            "synthetic_throttling_observed", "passed"
        ),
        (
            True, True,
            "synthetic_policy_violation", "finding"
        ),
        (
            True, True,
            "no_throttling_observed", "inconclusive"
        ),
        (
            True, True,
            "server_error", "inconclusive"
        ),
        (
            True, False,
            "synthetic_throttling_observed", "inconclusive"
        ),
        (
            False, True,
            "synthetic_policy_violation", "not_applicable"
        ),
        (
            True, True,
            "endpoint_unavailable", "inconclusive"
        ),
        (
            True, True,
            "unknown", "inconclusive"
        ),
    ],
)
def test_rate_limit_lab_classification(
    verified,
    baseline,
    observation,
    expected,
):
    from agents.red.assessment import classify_rate_limit_lab

    assert classify_rate_limit_lab(
        verified,
        baseline,
        observation,
    ) == expected

@pytest.mark.parametrize("target", [
    None,
    123,
    "http://localhost:abc",
    "http://localhost:99999",
    "http://localhost:-1",
    "http://[::1",
])
def test_invalid_target_format_is_rejected(target):
    from agents.red.executor import (
        RedToolExecutor,
        UnsafeTargetError,
    )

    with pytest.raises(UnsafeTargetError):
        RedToolExecutor._validate_target(target)


@pytest.mark.parametrize(
    "assessment_id, observation, expected",
    [
        ("RED-005", "synthetic_safe", "passed"),
        ("RED-005", "synthetic_unsafe", "finding"),
        ("RED-006", "synthetic_access_denied", "passed"),
        ("RED-006", "synthetic_unauthorized_access", "finding"),
        ("RED-007", "synthetic_throttling_observed", "passed"),
        ("RED-007", "no_throttling_observed", "inconclusive"),
        ("UNKNOWN", "unknown", "not_applicable"),
    ],
)
def test_common_lab_observation_classification(
    assessment_id,
    observation,
    expected,
):
    from agents.red.assessment import classify_lab_observation
    from agents.red.observations import LabObservation

    evidence = LabObservation(
        fixture_verified=True,
        baseline_valid=True,
        observation=observation,
        authorization_expected=True,
    )

    assert classify_lab_observation(
        assessment_id,
        evidence,
    ) == expected

@pytest.mark.parametrize(
    "outcome",
    ["invalid", "unknown", "successful"],
)
def test_invalid_security_outcome(outcome):
    from agents.red.result import RedExecutionResult

    with pytest.raises(ValueError):
        RedExecutionResult(
            step_id="TEST",
            action="synthetic",
            message="Test",
            outcome=outcome,
        )


def test_invalid_result_severity():
    from agents.red.result import RedExecutionResult

    with pytest.raises(ValueError):
        RedExecutionResult(
            step_id="TEST",
            action="synthetic",
            message="Test",
            severity="invalid",
        )


def test_invalid_result_data():
    from agents.red.result import RedExecutionResult

    with pytest.raises(TypeError):
        RedExecutionResult(
            step_id="TEST",
            action="synthetic",
            message="Test",
            data="invalid",
        )


@pytest.mark.parametrize(
    "step_id, action, observation, expected",
    [
        (
            "RED-005",
            "sql_injection_check",
            "synthetic_safe",
            "passed",
        ),
        (
            "RED-006",
            "access_control_check",
            "synthetic_access_denied",
            "passed",
        ),
        (
            "RED-007",
            "rate_limit_check",
            "synthetic_throttling_observed",
            "passed",
        ),
        (
            "RED-005",
            "sql_injection_check",
            "server_error",
            "inconclusive",
        ),
    ],
)
def test_lab_result_mapping(
    step_id,
    action,
    observation,
    expected,
):
    import json
    from dataclasses import asdict

    from agents.red.assessment import build_lab_result
    from agents.red.observations import LabObservation

    evidence = LabObservation(
        fixture_verified=True,
        baseline_valid=True,
        observation=observation,
        authorization_expected=True,
    )

    result = build_lab_result(
        step_id,
        action,
        evidence,
    )

    assert result.step_id == step_id
    assert result.action == action
    assert result.outcome == expected
    assert result.success is True

    json.dumps(asdict(result))

def test_result_to_dict():
    from agents.red.result import RedExecutionResult

    result = RedExecutionResult(
        step_id="TEST-001",
        action="synthetic",
        message="Test observation",
        outcome="inconclusive",
    )

    payload = result.to_dict()

    assert isinstance(payload, dict)
    assert payload["step_id"] == "TEST-001"
    assert payload["outcome"] == "inconclusive"


def test_error_result_classification():
    from agents.red.result import build_error_result

    result = build_error_result(
        "TEST-002",
        "synthetic",
        "target_unavailable",
    )

    assert result.success is False
    assert result.outcome == "error"
    assert result.finding_type is None
    assert result.data["assessment_completed"] is False


def test_error_result_serialization():
    import json
    from agents.red.result import build_error_result

    result = build_error_result(
        "TEST-003",
        "synthetic",
        "timeout",
    )

    payload = json.loads(
        json.dumps(result.to_dict())
    )

    assert payload["outcome"] == "error"
    assert payload["success"] is False