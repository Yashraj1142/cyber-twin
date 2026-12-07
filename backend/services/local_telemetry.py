import asyncio
from datetime import datetime, timezone
from uuid import uuid4

from backend.schemas.telemetry import TwinTelemetryEvent
from backend.services.local_demo_manager import local_demo_manager


class LocalTelemetrySession:
    def __init__(self, target, assessment_id):
        self.target = target
        self.assessment_id = assessment_id
        self.subscriber = local_demo_manager.subscribe()
        self.closed = False

    async def events(self):
        try:
            while not self.closed:
                try:
                    event = await asyncio.to_thread(
                        self.subscriber.get, True, 0.2
                    )
                except Exception:
                    continue

                yield TwinTelemetryEvent(
                    telemetry_event_id=str(uuid4()),
                    assessment_id=self.assessment_id,
                    application_id=self.target.application_id,
                    twin_id=self.target.twin_id,
                    occurred_at=event.get(
                        "occurred_at", datetime.now(timezone.utc)
                    ),
                    event_type=event["event_type"],
                    source=event["source"],
                    resource=event.get("resource"),
                    attributes=event.get("attributes", {}),
                )
        finally:
            local_demo_manager.unsubscribe(self.subscriber)

    async def close(self):
        self.closed = True
        local_demo_manager.unsubscribe(self.subscriber)


class LocalTelemetryProvider:
    async def start_session(self, target, assessment_id):
        status = local_demo_manager.status()

        if not status["running"]:
            raise RuntimeError("Local demo service is not running.")

        if status["application_id"] != target.application_id:
            raise RuntimeError("Local demo application does not match target.")

        if status["twin_id"] != target.twin_id:
            raise RuntimeError("Local demo Twin does not match target.")

        return LocalTelemetrySession(target, assessment_id)


def register():
    from backend.services.telemetry_registry import register_telemetry_provider

    register_telemetry_provider(LocalTelemetryProvider())
