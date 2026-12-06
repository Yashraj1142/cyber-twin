import json
import re
import time
from urllib.error import HTTPError, URLError
from urllib.parse import urlparse
from urllib.request import HTTPRedirectHandler, Request, build_opener

from agents.red.result import RedExecutionResult
from agents.red.selector import SelectedTool


class UnsafeTargetError(ValueError):
    pass


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, request, file_pointer, code, message, headers, new_url):
        return None


class RedToolExecutor:
    """Runs only allowlisted, low-impact checks against the isolated demo."""

    _demo_hosts = {"127.0.0.1", "localhost"}
    _demo_port = 3000
    _credential_candidates = (
        ("admin", "admin"),
        ("cybertwin", "cybertwin"),
        ("cybertwin_admin", "cybertwin_admin"),
        ("abc", "abc"),
        ("cybertwin_test", "cybertwin123"),
        ("demo", "demo"),
    )
    _attempt_delay_seconds = 0.9
    _demo_routes = ("/", "/health", "/api/activity", "/api/login", "/api/search", "/api/users/1")

    def __init__(self):
        self._http = build_opener(_NoRedirect())

    def execute(self, step, tool: SelectedTool, on_event=None):
        if step.action != tool.action:
            raise ValueError("Selected tool does not match the planned step")
        base_url = self._validate_target(step.target)

        if step.action == "http_recon":
            status, headers, _ = self._request(base_url, "GET")

            return RedExecutionResult(
                step_id=step.step_id,
                action=step.action,
                message=f"{step.step_id} RECON: GET / returned HTTP {status}",
                severity="info",
                outcome="not_evaluated",
                data={
                    "status": status,
                    "server": headers.get("Server"),
                },
            )

        if step.action == "security_header_check":
            status, headers, _ = self._request(base_url, "GET")

            if not 200 <= status < 300:
                return RedExecutionResult(
                    step_id=step.step_id,
                    action=step.action,
                    message="Security-header assessment inconclusive",
                    success=True,
                    outcome="inconclusive",
                    data={"status": status},
                )

            expected = (
                "Content-Security-Policy",
                "X-Frame-Options",
                "X-Content-Type-Options",
            )

            present = {key.lower() for key in headers}

            missing = [
                name for name in expected
                if name.lower() not in present
            ]

            return RedExecutionResult(
                step_id=step.step_id,
                action=step.action,
                message=(
                    f"{step.step_id} HEADERS: "
                    f"missing {', '.join(missing) if missing else 'none'}"
                ),
                severity="info",
                outcome="not_evaluated",
                data={
                    "status": status,
                    "missing_headers": missing,
                    "review_required": bool(missing),
                },
            )

        if step.action == "auth_bruteforce":
            attempts = 0
            for username, password in self._credential_candidates:
                attempts += 1
                if attempts > 1:
                    time.sleep(self._attempt_delay_seconds)
                if on_event:
                    on_event({"type": "red.attempt", "step_id": step.step_id, "username": username, "attempt": attempts})
                payload = json.dumps({"username": username, "password": password}).encode("utf-8")
                status, _, body = self._request(f"{base_url.rstrip('/')}/api/login", "POST", payload, agent_request=True)
                try:
                    result = json.loads(body.decode("utf-8"))
                except (ValueError, UnicodeDecodeError):
                    result = {}
                if status == 200 and result.get("authenticated") is True:
                    return RedExecutionResult(
                        step.step_id, step.action,
                        f"{step.step_id} CREDENTIAL AUDIT: demo credential accepted after {attempts} attempts",
                        severity="high", finding_type="weak_demo_credentials", outcome="finding",
                        data={"attempts": attempts, "accepted_username": username},
                    )
            return RedExecutionResult(
                step.step_id, step.action,
                f"{step.step_id} CREDENTIAL AUDIT: no fixed demo credential worked",
                outcome="passed",
                data={"attempts": attempts},
            )

        if step.action == "endpoint_enumeration":
            checked, discovered = [], []
            for route in self._demo_routes:
                status, _, _ = self._request(f"{base_url.rstrip('/')}{route}", "GET")
                checked.append({"route": route, "status": status})
                if status != 404:
                    discovered.append({"route": route, "status": status})
            return RedExecutionResult(
                step.step_id, step.action,
                f"{step.step_id} ENDPOINTS: discovered {len(discovered)} of {len(checked)} allowlisted routes",
                severity="info",
                finding_type=None,
                outcome="not_evaluated",
                data={"checked_endpoints": checked, "discovered_endpoints": discovered},
            )


        # if step.action == "sql_injection_check":
        #     baseline_status, _headers, baseline_body = self._request(
        #         f"{base_url}/api/search?q=cybertwin", "GET"
        #     )

        #     test_cases = (
        #         ("quote", "%27"),
        #         ("boolean_probe", "%27%20OR%20%271%27%3D%271"),
        #     )
        #     observations = []

        #     for case_id, encoded_value in test_cases:
        #         status, _headers, body = self._request(
        #             f"{base_url}/api/search?q={encoded_value}", "GET",
        #             agent_request=True,
        #         )
        #         text = body.decode("utf-8", errors="replace")[:500].lower()
        #         suspicious = (
        #             status >= 500
        #             or "sql" in text
        #             or "syntax error" in text
        #             or "database error" in text
        #         )
        #         observations.append({
        #             "case": case_id,
        #             "status": status,
        #             "suspicious": suspicious,
        #         })

        #     vulnerable = any(item["suspicious"] for item in observations)
        #     return RedExecutionResult(
        #         step_id=step.step_id,
        #         action=step.action,
        #         message=(
        #             f"{step.step_id} SQLI ASSESSMENT: "
        #             f"bounded test completed; potential weakness={vulnerable}"
        #         ),
        #         success=True,
        #         data={
        #             "baseline_status": baseline_status,
        #             "baseline_preview": baseline_body.decode(
        #                 "utf-8", errors="replace"
        #             )[:160],
        #             "observations": observations,
        #             "potential_vulnerability": vulnerable,
        #         },
        #     )

        # if step.action == "access_control_check":
        #     # Seeded Digital Twin resources only. The demo contract should make
        #     # user 1 accessible and user 2 forbidden to the same test identity.
        #     allowed_status, _headers, _allowed_body = self._request(
        #         f"{base_url}/api/users/1", "GET", agent_request=True
        #     )
        #     denied_status, _headers, denied_body = self._request(
        #         f"{base_url}/api/users/2", "GET", agent_request=True
        #     )

        #     # For the lab contract, 401/403 is the expected protected result.
        #     broken_access_control = denied_status not in (401, 403, 404)

        #     return RedExecutionResult(
        #         step_id=step.step_id,
        #         action=step.action,
        #         message=(
        #             f"{step.step_id} ACCESS CONTROL: seeded cross-object request "
        #             f"returned HTTP {denied_status}; "
        #             f"potential weakness={broken_access_control}"
        #         ),
        #         success=True,
        #         data={
        #             "authorized_object_status": allowed_status,
        #             "cross_object_status": denied_status,
        #             "cross_object_preview": denied_body.decode(
        #                 "utf-8", errors="replace"
        #             )[:160],
        #             "potential_vulnerability": broken_access_control,
        #         },
        #     )

        # if step.action == "rate_limit_check":
        #     max_requests = 8
        #     delay_seconds = 0.10
        #     statuses = []

        #     for attempt in range(1, max_requests + 1):
        #         status, headers, _body = self._request(
        #             f"{base_url}/api/login", "POST",
        #             json.dumps({
        #                 "username": "rate_limit_test",
        #                 "password": "invalid-demo-password",
        #             }).encode("utf-8"),
        #             agent_request=True,
        #         )
        #         statuses.append(status)
        #         if on_event:
        #             on_event(
        #                 f"{step.step_id} ATTEMPT {attempt}/{max_requests}: "
        #                 f"HTTP {status}"
        #             )
        #         if status == 429:
        #             break
        #         time.sleep(delay_seconds)

        #     throttled = 429 in statuses
        #     return RedExecutionResult(
        #         step_id=step.step_id,
        #         action=step.action,
        #         message=(
        #             f"{step.step_id} RATE LIMIT: bounded burst completed; "
        #             f"throttling_detected={throttled}"
        #         ),
        #         success=True,
        #         data={
        #             "max_requests": max_requests,
        #             "statuses": statuses,
        #             "throttling_detected": throttled,
        #         },
        #     )
        if step.action in (
            "sql_injection_check",
            "access_control_check",
            "rate_limit_check",
        ):
            return RedExecutionResult(
                step_id=step.step_id,
                action=step.action,
                message=(
                    f"{step.step_id}: verified lab fixture unavailable"
                ),
                success=True,
                severity="info",
                outcome="not_applicable",
                data={
                    "reason": "fixture_contract_pending",
                    "assessment_performed": False,
                },
            )

        raise ValueError(f"No executor is registered for action: {step.action}")

    @classmethod
    def _validate_target(cls, target):
        if not isinstance(target, str):
            raise UnsafeTargetError("Target must be a URL string")

        try:
            parsed = urlparse(target)
            port = parsed.port
        except ValueError as exc:
            raise UnsafeTargetError("Malformed target URL") from exc
        host_is_demo_container = bool(parsed.hostname and re.fullmatch(r"cybertwin-demo-[a-f0-9]{12}", parsed.hostname))
        host_is_private_proxy = bool(parsed.hostname and re.fullmatch(r"cybertwin-proxy-[a-f0-9]{12}", parsed.hostname))
        demo_proxy_target = host_is_private_proxy and port == 8080 and parsed.path in {"/demo", "/demo/"}
        direct_demo_target = (
            (parsed.hostname in cls._demo_hosts or host_is_demo_container)
            and port == cls._demo_port
            and parsed.path in ("", "/")
        )
        if (
            parsed.scheme != "http"
            or not (direct_demo_target or demo_proxy_target)
            or parsed.username is not None
            or parsed.password is not None
            or parsed.query
            or parsed.fragment
        ):
            raise UnsafeTargetError("Red Agent is restricted to the bundled demo or its Twin-internal proxy")
        return f"http://{parsed.hostname}:{parsed.port}{parsed.path if demo_proxy_target else ''}"

    def _request(self, url, method, body=None, agent_request=False, allow_query=False):
        parsed = urlparse(url)
        if parsed.query and not allow_query:
            raise UnsafeTargetError("Query strings are allowed only for the bounded input-validation probe")
        headers = {
            "Accept": "application/json",
            "User-Agent": "CyberTwin-Red-Agent/1.0",
            "X-Cybertwin-Agent": "red-agent",
        }
        if body is not None:
            headers["Content-Type"] = "application/json"
        request = Request(url, data=body, headers=headers, method=method)
        try:
            with self._http.open(request, timeout=3) as response:
                return response.status, response.headers, response.read(4096)
        except HTTPError as response:
            return response.code, response.headers, response.read(4096)
        except URLError as exc:
            raise RuntimeError(f"Demo target is unavailable at {url}: {exc.reason}") from exc
