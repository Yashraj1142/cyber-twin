"""Resolve a user-selected application ID to a backend-owned Twin target."""

from fastapi import HTTPException

from backend.schemas.agent_runs import DigitalTwinTarget
from backend.services import application_store


def resolve_digital_twin(application_id: str) -> DigitalTwinTarget:
    application = application_store.get_application(application_id)
    if application is None:
        raise HTTPException(status_code=404, detail="Application not found")
    if application["build_status"] != "ready" or application["status"] != "running":
        raise HTTPException(status_code=409, detail="Application Twin must be built and running")
    if not application.get("target_url") or not application.get("network_name"):
        raise HTTPException(status_code=409, detail="Application has no resolved Docker Twin target")

    return DigitalTwinTarget(
        application_id=application["id"],
        twin_id=application.get("twin_id") or application["id"],
        base_url=application["target_url"],
        network_name=application["network_name"],
    )
