import asyncio
import uuid
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from typing import Any


def utc_now():
    return datetime.now(timezone.utc).isoformat()


@dataclass
class AgentEvent:
    type: str
    agent: str
    message: str
    simulation_id: str
    step_id: str | None = None
    severity: str = "info"
    data: dict[str, Any] = field(default_factory=dict)
    timestamp: str = field(default_factory=utc_now)

    def to_dict(self):
        return asdict(self)


class SimulationStore:
    def __init__(self):
        self.simulations = {}
        self.queues = {}

    def create(self, application_id, target):
        simulation_id = uuid.uuid4().hex[:12]
        record = {
            "id": simulation_id, "application_id": application_id, "target": target,
            "status": "queued", "events": [], "red_results": [],
            "alerts": [], "incidents": [], "purple": None,
            "created_at": utc_now(), "updated_at": utc_now(),
        }
        self.simulations[simulation_id] = record
        self.queues[simulation_id] = []
        return record

    def get(self, simulation_id):
        return self.simulations.get(simulation_id)

    def list(self):
        return list(self.simulations.values())

    def emit(self, event: AgentEvent):
        record = self.get(event.simulation_id)
        if not record:
            return
        payload = event.to_dict()
        record["events"].append(payload)
        record["updated_at"] = utc_now()
        for queue in list(self.queues.get(event.simulation_id, [])):
            queue.put_nowait(payload)

    def subscribe(self, simulation_id):
        queue = asyncio.Queue()
        self.queues.setdefault(simulation_id, []).append(queue)
        return queue

    def unsubscribe(self, simulation_id, queue):
        queues = self.queues.get(simulation_id, [])
        if queue in queues:
            queues.remove(queue)


store = SimulationStore()