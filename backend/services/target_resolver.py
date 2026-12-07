"""Resolve a user-selected application ID to a backend-owned Twin target."""

from fastapi import HTTPException

from backend.schemas.agent_runs import DigitalTwinTarget, TargetProfile
from backend.services import application_store


def resolve_digital_twin(
    application_id: str,
    target_profile: TargetProfile = TargetProfile.APPLICATION,
) -> DigitalTwinTarget:
    application = application_store.get_application(application_id)
    if application is None:
        raise HTTPException(status_code=404, detail="Application not found")
    if application["build_status"] != "ready" or application["status"] != "running":
        raise HTTPException(status_code=409, detail="Application Twin must be built and running")

    if application.get("execution_mode", "docker") == "local":
        if target_profile != TargetProfile.DEMO:
            raise HTTPException(
                status_code=409,
                detail="Local demo applications support only the demo target profile",
            )

        from backend.services.local_demo_manager import local_demo_manager

        status = local_demo_manager.status()
        if not status["running"] or status["application_id"] != application_id:
            raise HTTPException(
                status_code=409,
                detail="Local demo service is not running for this application",
            )

        local_url = f"http://127.0.0.1:{application.get('local_port') or 3000}"
        return DigitalTwinTarget(
            application_id=application["id"],
            twin_id=application.get("twin_id") or application["id"],
            target_profile=target_profile,
            base_url=local_url,
            service_url=local_url,
            proxy_service_url=None,
            application_url=local_url,
            demo_url=local_url,
            network_name=None,
            scope="local-demo",
        )

    application_url = application.get("target_url")
    demo_url = application.get("demo_url")
    if not application_url or not application.get("network_name"):
        raise HTTPException(status_code=409, detail="Application has no resolved Docker Twin target")
    if target_profile == TargetProfile.DEMO and not demo_url:
        raise HTTPException(status_code=409, detail="This application has no isolated demo target")

    selected_url = demo_url if target_profile == TargetProfile.DEMO else application_url
    if target_profile == TargetProfile.DEMO:
        if not application.get("demo_container_id"):
            raise HTTPException(status_code=409, detail="Demo container is not registered for this Twin")
        service_url = f"http://cybertwin-demo-{application_id}:3000"
        proxy_service_url = f"http://cybertwin-proxy-{application_id}:8080/demo/"
    else:
        service_url = f"http://cybertwin-app-{application_id}:{application['app_port']}"
        proxy_service_url = None

    return DigitalTwinTarget(
        application_id=application["id"],
        twin_id=application.get("twin_id") or application["id"],
        target_profile=target_profile,
        base_url=selected_url,
        service_url=service_url,
        proxy_service_url=proxy_service_url,
        application_url=application_url,
        demo_url=demo_url,
        network_name=application["network_name"],
        scope=f"uploaded-docker-twin:{target_profile.value}",
    )
