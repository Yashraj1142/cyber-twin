"""Assessment-scoped telemetry sourced from the Twin's real proxy access log."""

from __future__ import annotations

import asyncio
import hashlib
import json
import logging
import re
import time
from datetime import datetime, timezone
from typing import AsyncIterator

import docker

from backend.schemas.agent_runs import DigitalTwinTarget
from backend.schemas.telemetry import TwinTelemetryEvent

logger = logging.getLogger(__name__)
_REQUEST = re.compile(r"^(GET|POST|PUT|PATCH|DELETE|HEAD|OPTIONS)\s+(\S+)")
_COMBINED = re.compile(
    r'^(?P<remote>\S+) \S+ \S+ \[(?P<time>[^]]+)\] '
    r'"(?P<method>GET|POST|PUT|PATCH|DELETE|HEAD|OPTIONS) '
    r'(?P<path>\S+) HTTP/[^\"]+" (?P<status>\d+) \S+ '
    r'"[^\"]*" "(?P<user_agent>[^\"]*)"(?: "[^\"]*")*$'
)


def _docker_client():
    client = docker.from_env(timeout=30)
    client.ping()
    return client


class DockerProxyTelemetrySession:
    """Poll the selected Twin's JSON access log while the Red run is active."""

    def __init__(self, target: DigitalTwinTarget, assessment_id: str, container):
        self.target = target
        self.assessment_id = assessment_id
        self.container = container
        self.since = int(time.time())
        self.closed = False
        self._seen: set[str] = set()

    async def events(self) -> AsyncIterator[TwinTelemetryEvent]:
        while not self.closed:
            batch = await asyncio.to_thread(self._read_batch)
            for event in batch:
                yield event
            if not batch and not self.closed:
                await asyncio.sleep(0.25)

    def _read_batch(self) -> list[TwinTelemetryEvent]:
        try:
            output = self.container.logs(
                since=self.since,
                timestamps=True,
                stdout=True,
                stderr=False,
            )
        except Exception:
            logger.exception("Could not read Twin proxy telemetry logs")
            return []

        events = []
        for raw_line in output.splitlines():
            line_id = hashlib.sha256(raw_line).hexdigest()
            if line_id in self._seen:
                continue
            self._seen.add(line_id)
            try:
                timestamp_text, payload = raw_line.decode("utf-8").split(" ", 1)
            except (UnicodeDecodeError, ValueError):
                continue
            try:
                record = json.loads(payload)
                request = _REQUEST.match(str(record.get("request", "")))
                if request is None:
                    continue
                method, raw_path = request.groups()
                agent = record.get("agent")
                remote_addr = record.get("remote_addr")
                log_time = str(record.get("time", timestamp_text)).replace("Z", "+00:00")
                user_agent = record.get("user_agent", "")
                status_code = int(record.get("status", 0))
            except (ValueError, TypeError, json.JSONDecodeError):
                combined = _COMBINED.match(payload)
                if combined is None:
                    continue
                method = combined.group("method")
                raw_path = combined.group("path")
                agent = "red-agent" if combined.group("user_agent").startswith("CyberTwin-Red-Agent/") else None
                remote_addr = combined.group("remote")
                user_agent = combined.group("user_agent")
                log_time = datetime.strptime(combined.group("time"), "%d/%b/%Y:%H:%M:%S %z").isoformat()
                status_code = int(combined.group("status"))
            if agent != "red-agent" and not str(user_agent).startswith("CyberTwin-Red-Agent/"):
                continue
            path = raw_path.split("?", 1)[0]
            if path.startswith("/demo/"):
                path = path[len("/demo"):]
            try:
                occurred_at = datetime.fromisoformat(log_time).astimezone(timezone.utc)
            except (TypeError, ValueError):
                continue

            is_login = path.rstrip("/") == "/api/login"
            event_type = "authentication" if is_login else "http.request"
            status = ("success" if 200 <= status_code < 400 else "failed") if is_login else str(status_code)
            attributes = {
                "source_ip": str(remote_addr or "unknown"),
                "target": path,
                "request_path": path,
                "method": method,
                "action": "login" if is_login else method.lower(),
                "status": status,
                "status_code": status_code,
                "user_agent": user_agent,
                "agent": "red-agent",
            }
            events.append(TwinTelemetryEvent(
                telemetry_event_id=line_id,
                assessment_id=self.assessment_id,
                application_id=self.target.application_id,
                twin_id=self.target.twin_id,
                occurred_at=occurred_at,
                event_type=event_type,
                source="proxy",
                resource=path,
                attributes=attributes,
            ))
        return events

    async def close(self) -> None:
        self.closed = True


class DockerProxyTelemetryProvider:
    async def start_session(self, target: DigitalTwinTarget, assessment_id: str):
        from backend.services import application_store

        application = application_store.get_application(target.application_id)
        container_id = application.get("proxy_container_id") if application else None
        if not container_id:
            raise RuntimeError("The selected Twin has no registered telemetry proxy container")

        client = await asyncio.to_thread(_docker_client)
        container = await asyncio.to_thread(client.containers.get, container_id)
        await asyncio.to_thread(container.reload)
        labels = container.labels or {}
        if (
            labels.get("cybertwin.application") != target.application_id
            or labels.get("cybertwin.role") != "proxy"
        ):
            raise RuntimeError("The Twin proxy container labels do not match the selected target")
        if container.status != "running":
            raise RuntimeError("The selected Twin proxy is not running")
        return DockerProxyTelemetrySession(target, assessment_id, container)


class CompositeTelemetryProvider:
    def __init__(self):
        from backend.services.local_telemetry import LocalTelemetryProvider

        self.local_provider = LocalTelemetryProvider()
        self.docker_provider = DockerProxyTelemetryProvider()

    async def start_session(self, target: DigitalTwinTarget, assessment_id: str):
        if getattr(target, "scope", None) == "local-demo":
            return await self.local_provider.start_session(target, assessment_id)

        return await self.docker_provider.start_session(target, assessment_id)


def register() -> None:
    from backend.services.telemetry_registry import register_telemetry_provider

    register_telemetry_provider(CompositeTelemetryProvider())
