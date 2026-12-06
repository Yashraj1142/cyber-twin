"""One-shot, network-scoped Docker workers for adapters that opt in."""

from __future__ import annotations

import asyncio
import hashlib
import json
import logging
import os
import queue
import threading
import time
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)

REPO_ROOT = Path(__file__).resolve().parents[2]
WORKER_DOCKERFILE = REPO_ROOT / "digital_twin" / "docker" / "agent-worker" / "Dockerfile"
MAX_JOB_BYTES = 64 * 1024
MAX_OUTPUT_BYTES = 2 * 1024 * 1024


class DockerAgentRuntime:
    """Build and run a short-lived worker attached only to the selected Twin."""

    def __init__(self, *, timeout_seconds: int | None = None):
        self.timeout_seconds = timeout_seconds or int(os.getenv("CYBERTWIN_AGENT_TIMEOUT", "600"))
        self._client = None
        self._image: str | None = None

    def _docker(self):
        if self._client is None:
            import docker

            self._client = docker.from_env(timeout=120)
            self._client.ping()
        return self._client

    def _image_tag(self) -> str:
        digest = hashlib.sha256()
        files = [REPO_ROOT / "requirements.txt", WORKER_DOCKERFILE]
        for root_name in ("agents", "backend"):
            files.extend(
                path for path in (REPO_ROOT / root_name).rglob("*.py")
                if "__pycache__" not in path.parts
            )
        for path in sorted(set(files)):
            digest.update(path.relative_to(REPO_ROOT).as_posix().encode())
            digest.update(path.read_bytes())
        return f"cyber-twin/agent-worker:{digest.hexdigest()[:16]}"

    def _ensure_image(self) -> str:
        client = self._docker()
        tag = self._image_tag()
        try:
            client.images.get(tag)
            self._image = tag
            return tag
        except Exception:
            pass
        logger.info("Building isolated agent worker image %s", tag)
        try:
            _image, build_logs = client.images.build(
                path=str(REPO_ROOT),
                dockerfile=WORKER_DOCKERFILE.relative_to(REPO_ROOT).as_posix(),
                tag=tag,
                rm=True,
                forcerm=True,
            )
            for entry in build_logs:
                if entry.get("error"):
                    raise RuntimeError(entry["error"])
        except Exception as exc:
            raise RuntimeError(f"Could not build the Cyber-Twin agent worker image: {exc}") from exc
        self._image = tag
        return tag

    @staticmethod
    def _validate_private_network(client, target) -> None:
        try:
            network = client.networks.get(target.network_name)
            network.reload()
        except Exception as exc:
            raise RuntimeError("The selected Twin's private Docker network is unavailable") from exc
        attrs = network.attrs or {}
        labels = attrs.get("Labels") or {}
        if (
            labels.get("cybertwin.application") != target.application_id
            or labels.get("cybertwin.role") != "private-services"
            or not attrs.get("Internal", False)
        ):
            raise RuntimeError("Refusing to attach an agent worker to an unverified Twin network")

    async def run(self, *, agent: str, target, config: dict, context, emit_event):
        client = await asyncio.to_thread(self._docker)
        await asyncio.to_thread(self._validate_private_network, client, target)
        image = await asyncio.to_thread(self._ensure_image)
        job = {
            "agent": str(getattr(agent, "value", agent)),
            "target": target.model_dump(mode="json"),
            "config": config,
            "context": {
                "run_id": context.run_id,
                "assessment_id": context.assessment_id,
                "agent": str(getattr(context.agent, "value", context.agent)),
                "prior_results": context.prior_results,
            },
        }
        encoded_job = json.dumps(job, separators=(",", ":"), default=str)
        if len(encoded_job.encode("utf-8")) > MAX_JOB_BYTES:
            raise ValueError(f"Agent job exceeds the {MAX_JOB_BYTES}-byte worker limit")

        run_suffix = context.run_id[:12]
        container = await asyncio.to_thread(
            client.containers.create,
            image,
            name=f"cybertwin-agent-{agent}-{run_suffix}",
            command=["python", "-m", "backend.agent_worker"],
            environment={"CYBERTWIN_AGENT_JOB": encoded_job},
            network=target.network_name,
            user="10001:10001",
            mem_limit="512m",
            nano_cpus=500_000_000,
            pids_limit=128,
            cap_drop=["ALL"],
            security_opt=["no-new-privileges:true"],
            read_only=True,
            tmpfs={"/tmp": "rw,noexec,nosuid,size=16m"},
            labels={
                "cybertwin.application": target.application_id,
                "cybertwin.twin": target.twin_id,
                "cybertwin.run": context.run_id,
                "cybertwin.assessment": context.assessment_id or "",
                "cybertwin.agent": str(getattr(agent, "value", agent)),
                "cybertwin.role": "agent-worker",
            },
            restart_policy={"Name": "no"},
        )

        output: queue.Queue = queue.Queue()
        consumed_bytes = 0
        final_result = None
        worker_error = None

        def read_protocol():
            pending = b""
            try:
                for chunk in container.logs(stream=True, follow=True, stdout=True, stderr=False):
                    pending += chunk
                    while b"\n" in pending:
                        line, pending = pending.split(b"\n", 1)
                        if line:
                            output.put(line)
                if pending.strip():
                    output.put(pending)
            except Exception as exc:
                output.put(exc)
            finally:
                output.put(None)

        reader = threading.Thread(target=read_protocol, name=f"agent-log-{run_suffix}", daemon=True)
        started = time.monotonic()
        try:
            await asyncio.to_thread(container.start)
            reader.start()
            while True:
                if time.monotonic() - started > self.timeout_seconds:
                    raise TimeoutError(f"Agent worker exceeded {self.timeout_seconds} seconds")
                try:
                    line = await asyncio.to_thread(output.get, True, 0.25)
                except queue.Empty:
                    continue
                if line is None:
                    break
                if isinstance(line, Exception):
                    raise RuntimeError(f"Could not read agent worker output: {line}")
                consumed_bytes += len(line)
                if consumed_bytes > MAX_OUTPUT_BYTES:
                    raise RuntimeError("Agent worker exceeded the 2 MiB output limit")
                try:
                    record = json.loads(line.decode("utf-8"))
                except (UnicodeDecodeError, json.JSONDecodeError) as exc:
                    raise RuntimeError("Agent worker emitted an invalid JSONL protocol record") from exc
                kind = record.get("kind")
                if kind == "event":
                    await emit_event(
                        record.get("event_type", "agent.progress"),
                        record.get("message", "Agent progress"),
                        record.get("data") or {},
                    )
                elif kind == "result":
                    final_result = record.get("result")
                elif kind == "error":
                    worker_error = str(record.get("error", "Agent worker failed"))[:2000]
                else:
                    raise RuntimeError(f"Unknown worker protocol record kind: {kind!r}")

            wait_result = await asyncio.to_thread(container.wait, timeout=10)
            exit_code = (wait_result or {}).get("StatusCode", 1)
            if worker_error:
                raise RuntimeError(worker_error)
            if exit_code != 0:
                raise RuntimeError(f"Agent worker exited with status {exit_code}")
            if final_result is None:
                raise RuntimeError("Agent worker exited without a result record")
            return final_result
        except Exception:
            try:
                await asyncio.to_thread(container.kill)
            except Exception:
                pass
            raise
        finally:
            try:
                await asyncio.to_thread(container.remove, force=True, v=True)
            except Exception:
                logger.warning("Could not remove one-shot agent container %s", getattr(container, "id", "unknown"))
