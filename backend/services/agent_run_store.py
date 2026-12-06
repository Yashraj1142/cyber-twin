"""SQLite persistence for agent runs and their shared event stream."""

import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from uuid import uuid4

from backend.services.application_store import DB_PATH


def _now():
    return datetime.now(timezone.utc).isoformat()


def _connect():
    connection = sqlite3.connect(DB_PATH, timeout=15)
    connection.row_factory = sqlite3.Row
    return connection


@contextmanager
def _db():
    connection = _connect()
    try:
        yield connection
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def initialize():
    with _db() as db:
        db.execute("""CREATE TABLE IF NOT EXISTS assessments (
            id TEXT PRIMARY KEY,
            application_id TEXT NOT NULL,
            twin_id TEXT NOT NULL,
            target_profile TEXT NOT NULL CHECK(target_profile IN ('application', 'demo')),
            status TEXT NOT NULL CHECK(status IN ('queued', 'running', 'completed', 'partial', 'failed')),
            agent_run_ids_json TEXT NOT NULL,
            results_json TEXT NOT NULL DEFAULT '{}',
            error TEXT,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        )""")
        db.execute("""CREATE TABLE IF NOT EXISTS agent_runs (
            id TEXT PRIMARY KEY,
            assessment_id TEXT REFERENCES assessments(id) ON DELETE SET NULL,
            application_id TEXT NOT NULL,
            twin_id TEXT NOT NULL,
            target_profile TEXT NOT NULL DEFAULT 'application' CHECK(target_profile IN ('application', 'demo')),
            agent TEXT NOT NULL CHECK(agent IN ('red', 'blue', 'purple')),
            status TEXT NOT NULL CHECK(status IN ('queued', 'running', 'completed', 'failed')),
            config_json TEXT NOT NULL,
            result_json TEXT,
            error TEXT,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        )""")
        db.execute("""CREATE TABLE IF NOT EXISTS agent_events (
            event_id TEXT PRIMARY KEY,
            run_id TEXT NOT NULL REFERENCES agent_runs(id) ON DELETE CASCADE,
            assessment_id TEXT,
            application_id TEXT,
            twin_id TEXT,
            agent TEXT NOT NULL CHECK(agent IN ('red', 'blue', 'purple')),
            event_type TEXT NOT NULL,
            occurred_at TEXT NOT NULL,
            message TEXT NOT NULL,
            data_json TEXT NOT NULL
        )""")
        run_columns = {row[1] for row in db.execute("PRAGMA table_info(agent_runs)")}
        if "assessment_id" not in run_columns:
            db.execute("ALTER TABLE agent_runs ADD COLUMN assessment_id TEXT REFERENCES assessments(id) ON DELETE SET NULL")
        if "target_profile" not in run_columns:
            db.execute("ALTER TABLE agent_runs ADD COLUMN target_profile TEXT NOT NULL DEFAULT 'application'")
        event_columns = {row[1] for row in db.execute("PRAGMA table_info(agent_events)")}
        if "assessment_id" not in event_columns:
            db.execute("ALTER TABLE agent_events ADD COLUMN assessment_id TEXT")
        if "application_id" not in event_columns:
            db.execute("ALTER TABLE agent_events ADD COLUMN application_id TEXT")
        if "twin_id" not in event_columns:
            db.execute("ALTER TABLE agent_events ADD COLUMN twin_id TEXT")
        db.execute("CREATE INDEX IF NOT EXISTS idx_assessments_application ON assessments(application_id, created_at DESC)")
        db.execute("CREATE INDEX IF NOT EXISTS idx_agent_runs_application ON agent_runs(application_id, created_at DESC)")
        db.execute("CREATE INDEX IF NOT EXISTS idx_agent_events_run ON agent_events(run_id, occurred_at)")
        db.execute("CREATE INDEX IF NOT EXISTS idx_agent_events_assessment ON agent_events(assessment_id, occurred_at)")


def create_assessment(application_id, twin_id, target_profile, agents, configs=None):
    assessment_id = uuid4().hex[:16]
    now = _now()
    run_ids = {agent: uuid4().hex[:16] for agent in agents}
    with _db() as db:
        db.execute(
            "INSERT INTO assessments (id, application_id, twin_id, target_profile, status, agent_run_ids_json, created_at, updated_at) "
            "VALUES (?, ?, ?, ?, 'queued', ?, ?, ?)",
            (assessment_id, application_id, twin_id, target_profile, json.dumps(run_ids), now, now),
        )
        for agent, run_id in run_ids.items():
            db.execute(
                "INSERT INTO agent_runs (id, assessment_id, application_id, twin_id, target_profile, agent, status, config_json, created_at, updated_at) "
                "VALUES (?, ?, ?, ?, ?, ?, 'queued', ?, ?, ?)",
                (run_id, assessment_id, application_id, twin_id, target_profile, agent, json.dumps((configs or {}).get(agent, {})), now, now),
            )
    return get_assessment(assessment_id)


def update_assessment(assessment_id, *, status, results=None, error=None):
    with _db() as db:
        db.execute(
            "UPDATE assessments SET status = ?, results_json = ?, error = ?, updated_at = ? WHERE id = ?",
            (status, json.dumps(results or {}), error, _now(), assessment_id),
        )
    return get_assessment(assessment_id)


def get_assessment(assessment_id):
    with _db() as db:
        row = db.execute("SELECT * FROM assessments WHERE id = ?", (assessment_id,)).fetchone()
    return _assessment_record(row) if row else None


def list_assessments(application_id=None, limit=100):
    with _db() as db:
        if application_id:
            rows = db.execute(
                "SELECT * FROM assessments WHERE application_id = ? ORDER BY created_at DESC LIMIT ?",
                (application_id, limit),
            ).fetchall()
        else:
            rows = db.execute("SELECT * FROM assessments ORDER BY created_at DESC LIMIT ?", (limit,)).fetchall()
    return [_assessment_record(row) for row in rows]


def create_run(application_id, twin_id, agent, config, assessment_id=None, target_profile="application"):
    run_id = uuid4().hex[:16]
    now = _now()
    with _db() as db:
        db.execute(
            "INSERT INTO agent_runs (id, assessment_id, application_id, twin_id, target_profile, agent, status, config_json, created_at, updated_at) "
            "VALUES (?, ?, ?, ?, ?, ?, 'queued', ?, ?, ?)",
            (run_id, assessment_id, application_id, twin_id, target_profile, agent, json.dumps(config), now, now),
        )
    return get_run(run_id)


def update_run(run_id, *, status, result=None, error=None):
    with _db() as db:
        db.execute(
            "UPDATE agent_runs SET status = ?, result_json = ?, error = ?, updated_at = ? WHERE id = ?",
            (status, json.dumps(result) if result is not None else None, error, _now(), run_id),
        )
    return get_run(run_id)


def append_event(event):
    payload = event.model_dump(mode="json")
    with _db() as db:
        db.execute(
            "INSERT INTO agent_events (event_id, run_id, assessment_id, application_id, twin_id, agent, event_type, occurred_at, message, data_json) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                payload["event_id"], payload["run_id"], payload.get("assessment_id"), payload["application_id"],
                payload["twin_id"], payload["agent"], payload["event_type"],
                payload["occurred_at"], payload["message"], json.dumps(payload["data"]),
            ),
        )
    return payload


def get_run(run_id):
    with _db() as db:
        row = db.execute("SELECT * FROM agent_runs WHERE id = ?", (run_id,)).fetchone()
    return _run_record(row) if row else None


def list_runs(application_id=None, agent=None, limit=100):
    with _db() as db:
        if application_id and agent:
            rows = db.execute(
                "SELECT * FROM agent_runs WHERE application_id = ? AND agent = ? ORDER BY created_at DESC LIMIT ?",
                (application_id, agent, limit),
            ).fetchall()
        elif application_id:
            rows = db.execute(
                "SELECT * FROM agent_runs WHERE application_id = ? ORDER BY created_at DESC LIMIT ?",
                (application_id, limit),
            ).fetchall()
        elif agent:
            rows = db.execute(
                "SELECT * FROM agent_runs WHERE agent = ? ORDER BY created_at DESC LIMIT ?",
                (agent, limit),
            ).fetchall()
        else:
            rows = db.execute("SELECT * FROM agent_runs ORDER BY created_at DESC LIMIT ?", (limit,)).fetchall()
    return [_run_record(row) for row in rows]


def list_events(run_id, limit=1000):
    with _db() as db:
        rows = db.execute(
            "SELECT * FROM agent_events WHERE run_id = ? ORDER BY occurred_at, event_id LIMIT ?",
            (run_id, limit),
        ).fetchall()
    return [{
        "event_id": row["event_id"],
        "run_id": row["run_id"],
        "assessment_id": row["assessment_id"],
        "application_id": row["application_id"],
        "twin_id": row["twin_id"],
        "agent": row["agent"],
        "event_type": row["event_type"],
        "occurred_at": row["occurred_at"],
        "message": row["message"],
        "data": json.loads(row["data_json"]),
    } for row in rows]


def list_assessment_events(assessment_id, limit=5000):
    with _db() as db:
        rows = db.execute(
            "SELECT * FROM agent_events WHERE assessment_id = ? ORDER BY occurred_at, event_id LIMIT ?",
            (assessment_id, limit),
        ).fetchall()
    return [_event_record(row) for row in rows]


def list_recent_events(*, application_id=None, agent=None, limit=200):
    clauses = []
    values = []
    if application_id:
        clauses.append("r.application_id = ?")
        values.append(application_id)
    if agent:
        clauses.append("e.agent = ?")
        values.append(agent)
    where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    values.append(limit)
    with _db() as db:
        rows = db.execute(
            f"SELECT e.* FROM agent_events e JOIN agent_runs r ON r.id = e.run_id "
            f"{where} ORDER BY e.occurred_at DESC LIMIT ?",
            values,
        ).fetchall()
    return [_event_record(row) for row in rows]


def _event_record(row):
    return {
        "event_id": row["event_id"],
        "run_id": row["run_id"],
        "assessment_id": row["assessment_id"],
        "application_id": row["application_id"],
        "twin_id": row["twin_id"],
        "agent": row["agent"],
        "event_type": row["event_type"],
        "occurred_at": row["occurred_at"],
        "message": row["message"],
        "data": json.loads(row["data_json"]),
    }


def _run_record(row):
    return {
        "id": row["id"],
        "assessment_id": row["assessment_id"],
        "application_id": row["application_id"],
        "twin_id": row["twin_id"],
        "target_profile": row["target_profile"],
        "agent": row["agent"],
        "status": row["status"],
        "config": json.loads(row["config_json"]),
        "result": json.loads(row["result_json"]) if row["result_json"] else None,
        "error": row["error"],
        "created_at": row["created_at"],
        "updated_at": row["updated_at"],
    }


def _assessment_record(row):
    return {
        "id": row["id"],
        "application_id": row["application_id"],
        "twin_id": row["twin_id"],
        "target_profile": row["target_profile"],
        "status": row["status"],
        "agent_run_ids": json.loads(row["agent_run_ids_json"]),
        "results": json.loads(row["results_json"]),
        "error": row["error"],
        "created_at": row["created_at"],
        "updated_at": row["updated_at"],
    }


initialize()
