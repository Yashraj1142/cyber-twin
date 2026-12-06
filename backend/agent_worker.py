"""One-shot entrypoint used inside isolated Docker agent workers.

Stdout is a versioned-in-practice JSONL transport. Adapter prints/logging are
redirected to stderr so the backend can consume only protocol records.
"""

from __future__ import annotations

import asyncio
import contextlib
import json
import os
import sys
import traceback
from typing import Any


def _write_record(record: dict[str, Any]) -> None:
    sys.__stdout__.write(json.dumps(record, separators=(",", ":"), default=str) + "\n")
    sys.__stdout__.flush()


async def _run_job(job: dict[str, Any]) -> dict[str, Any]:
    from backend.schemas.agent_runs import AgentRunContext, AgentRunResult, DigitalTwinTarget
    from backend.services.agent_registry import get_agent_runner
    from backend.services.integration_loader import register_integrations

    register_integrations()
    agent = job["agent"]
    runner = get_agent_runner(agent)
    if runner is None:
        raise RuntimeError(f"The {agent} adapter is not registered in the worker image")

    target = DigitalTwinTarget.model_validate(job["target"])
    context_payload = job["context"]
    context = AgentRunContext(
        run_id=context_payload["run_id"],
        assessment_id=context_payload.get("assessment_id"),
        agent=agent,
        telemetry_session=None,
        prior_results=context_payload.get("prior_results") or {},
    )

    async def emit_event(event_type: str, message: str, data: Any = None) -> None:
        _write_record({
            "kind": "event",
            "event_type": event_type,
            "message": message,
            "data": data or {},
        })

    result = await runner.run(target, job.get("config") or {}, emit_event, context)
    if not isinstance(result, dict):
        result = {"summary": str(result or "")}
    return AgentRunResult.model_validate(result).model_dump(mode="json")


def main() -> int:
    try:
        raw_job = os.environ.get("CYBERTWIN_AGENT_JOB", "")
        if not raw_job or len(raw_job.encode("utf-8")) > 64 * 1024:
            raise ValueError("Missing or oversized CYBERTWIN_AGENT_JOB")
        job = json.loads(raw_job)
        with contextlib.redirect_stdout(sys.stderr):
            result = asyncio.run(_run_job(job))
        _write_record({"kind": "result", "result": result})
        return 0
    except BaseException as exc:
        # Keep the protocol useful while leaving the stack trace in stderr for
        # local Docker diagnostics. Do not echo the input job or config.
        _write_record({"kind": "error", "error": str(exc)[:2000] or type(exc).__name__})
        traceback.print_exc(file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
