import json
import queue
import threading
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


class LocalDemoManager:
    """Runs a controlled demo service bound exclusively to loopback."""

    HOST = "127.0.0.1"
    PORT = 3000

    def __init__(self):
        self._server = None
        self._thread = None
        self._lock = threading.RLock()
        self._subscribers = set()
        self.application_id = None
        self.twin_id = None

    def start(self, application_id: str, twin_id: str):
        with self._lock:
            if self._server is not None:
                if self.application_id == application_id:
                    return self.status()
                raise RuntimeError("Another local demo is already running.")

            manager = self

            class DemoHandler(BaseHTTPRequestHandler):
                def log_message(self, *_args):
                    pass

                def _respond(self, status, payload):
                    body = json.dumps(payload).encode("utf-8")
                    self.send_response(status)
                    self.send_header("Content-Type", "application/json")
                    self.send_header("Content-Length", str(len(body)))
                    self.send_header("X-Content-Type-Options", "nosniff")
                    self.end_headers()
                    self.wfile.write(body)

                def _record(self, status):
                    manager.record_event({
                        "occurred_at": datetime.now(timezone.utc),
                        "event_type": "http_request",
                        "source": "local-demo",
                        "resource": self.path.split("?", 1)[0],
                        "attributes": {
                            "source_ip": "127.0.0.1",
                            "target": self.path.split("?", 1)[0],
                            "action": self.command.lower(),
                            "status": "success" if status < 400 else "failure",
                            "status_code": status,
                            "user_agent": self.headers.get("User-Agent", ""),
                        },
                    })

                def do_GET(self):
                    path = self.path.split("?", 1)[0]

                    routes = {
                        "/": (200, {
                            "service": "CYBER-TWIN Local Demo",
                            "message": "Controlled security assessment fixture",
                            "health": "/health",
                        }),
                        "/health": (200, {
                            "status": "ok",
                            "service": "cyber-twin-local-demo",
                        }),
                        "/api/activity": (200, {
                            "service": "cyber-twin-local-demo",
                            "activity": "Demo service is responding",
                        }),
                    }

                    status, payload = routes.get(
                        path,
                        (404, {"error": "Not found"}),
                    )
                    self._respond(status, payload)
                    self._record(status)

                def do_POST(self):
                    path = self.path.split("?", 1)[0]

                    if path != "/api/login":
                        self._respond(404, {"error": "Not found"})
                        self._record(404)
                        return

                    try:
                        length = int(self.headers.get("Content-Length", "0"))
                        if length < 0 or length > 1024:
                            raise ValueError("Invalid request size")
                        payload = json.loads(self.rfile.read(length))
                        username = payload.get("username")
                        password = payload.get("password")
                    except (ValueError, TypeError, json.JSONDecodeError):
                        self._respond(400, {"error": "Invalid JSON"})
                        self._record(400)
                        return

                    authenticated = (
                        username == "demo" and password == "demo"
                    )
                    status = 200 if authenticated else 401
                    self._respond(status, {
                        "authenticated": authenticated,
                        "message": (
                            "Demo account accepted"
                            if authenticated else "Invalid credentials"
                        ),
                    })
                    self._record(status)

                    manager.record_event({
                        "occurred_at": datetime.now(timezone.utc),
                        "event_type": "authentication",
                        "source": "local-demo",
                        "resource": "/api/login",
                        "attributes": {
                            "source_ip": "127.0.0.1",
                            "target": "/api/login",
                            "action": "login",
                            "status": "success" if authenticated else "failed",
                            "username": str(username) if username is not None else "unknown",
                            "status_code": status,
                            "user_agent": self.headers.get("User-Agent", ""),
                        },
                    })

            self._server = ThreadingHTTPServer(
                (self.HOST, self.PORT),
                DemoHandler,
            )
            self._server.daemon_threads = True
            self.application_id = application_id
            self.twin_id = twin_id
            self._thread = threading.Thread(
                target=self._server.serve_forever,
                name="cyber-twin-local-demo",
                daemon=True,
            )
            self._thread.start()
            return self.status()

    def record_event(self, event):
        with self._lock:
            for subscriber in tuple(self._subscribers):
                subscriber.put_nowait(event)

    def subscribe(self):
        subscriber = queue.Queue()
        with self._lock:
            self._subscribers.add(subscriber)
        return subscriber

    def unsubscribe(self, subscriber):
        with self._lock:
            self._subscribers.discard(subscriber)

    def status(self):
        return {
            "running": self._server is not None,
            "host": self.HOST,
            "port": self.PORT,
            "application_id": self.application_id,
            "twin_id": self.twin_id,
        }

    def stop(self, application_id=None):
        with self._lock:
            if self._server is None:
                return False
            if application_id and application_id != self.application_id:
                raise ValueError("Application does not own the local demo.")

            server = self._server
            thread = self._thread
            self._server = None
            self._thread = None
            self.application_id = None
            self.twin_id = None

        server.shutdown()
        server.server_close()
        if thread:
            thread.join(timeout=3)
        return True


local_demo_manager = LocalDemoManager()
