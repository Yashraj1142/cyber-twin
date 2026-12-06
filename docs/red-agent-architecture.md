# CYBER-TWIN — Red Agent Integration Handover

## Architecture

RedPlanner → RedToolSelector → RedToolExecutor → RedExecutionResult → Shared Result Mapper → Backend Integration Interface

The Red Agent owns assessment planning, allowlisted tool selection, assessment observations and result classification. The central orchestrator owns assessment coordination, target resolution, persistence and event delivery.

## Assessment Catalogue

| ID | Action | Assessment |
|---|---|---|
| RED-001 | http_recon | HTTP reconnaissance |
| RED-002 | security_header_check | Security-header assessment |
| RED-003 | auth_bruteforce | Demo credential audit |
| RED-004 | endpoint_enumeration | Endpoint enumeration |
| RED-005 | sql_injection_check | SQL injection assessment |
| RED-006 | access_control_check | Broken access control assessment |
| RED-007 | rate_limit_check | Rate-limiting assessment |

## Module Responsibilities

- planner.py — Defines the seven-step assessment catalogue.
- selector.py — Enforces the approved action allowlist.
- executor.py — Contains assessment execution and target-safety policy.
- result.py — Defines structured results, serialization and error-result handling.
- assessment.py — Classifies deterministic synthetic lab observations.
- observations.py — Defines the common lab observation structure.
- integration.py — Maps internal results to Integration Contract v1.0.
- backend/agent_adapters/red.py — Contains the registration scaffold and runner interface.

## Integration Input

The shared runner interface receives:

- target: Backend-resolved DigitalTwinTarget.
- config: Agent-specific configuration.
- emit_event: Backend-owned event callback.
- context: AgentRunContext containing run and assessment identity.

Target URLs must not be overridden through user-provided configuration.

## Internal Result Fields

Each RedExecutionResult contains:

- step_id
- action
- message
- success
- severity
- finding_type
- data
- outcome

The success field represents execution success, not vulnerability confirmation.

Supported security outcomes are passed, finding, inconclusive, not_applicable, error and not_evaluated.

## Shared Output

The result mapper follows Integration Contract v1.0:

- schema_version
- summary
- findings
- metrics
- data

Individual Red assessment results are stored under data.results. Synthetic observations are not promoted to confirmed vulnerabilities in the common findings array.

## Events

The legacy controller supports:

- red.state
- red.plan
- red.step.started
- red.telemetry
- red.step.completed
- red.completed

The shared backend callback accepts event_type, message and JSON-serializable data. The backend owns event identifiers, timestamps, persistence and broadcasting.

## Testing

Run:

`python -m pytest agents/red/test_red_agent.py tests/test_red_adapter.py -q`

Latest reported result: 82 passed.

Tests cover planning, selection, state transitions, target validation, result serialization, synthetic assessment classification, legacy controller events, shared result validation and registration.

## Outstanding Integration Requirements

1. Resolve compatibility between the existing demo-only target policy and the backend's dynamic proxy port and path.
2. Provide trusted deterministic fixtures for RED-005, RED-006 and RED-007.
3. Complete the functional execution adapter and shared event mapping.
4. Resolve the obsolete MVP backend adapter importing RedAgentOrchestrator.
5. Verify actual WebSocket delivery and coordinated Red, Blue and Purple execution.

## Known Limitations

RED-005–007 currently have tested synthetic classification logic and temporary executor fallbacks.

The registration scaffold deliberately reports execution as unavailable until target and fixture integration is resolved. It must not be advertised as an operational Red runner.

The 82 passing tests establish unit and contract-level correctness for the tested components, not live vulnerability assessment effectiveness or complete system integration.