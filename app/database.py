import sqlite3
import json
from datetime import datetime
from pathlib import Path

DB_PATH = Path(__file__).parent.parent / "workflow.db"


def get_connection():
    conn = sqlite3.connect(str(DB_PATH))
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS requests (
            request_id TEXT PRIMARY KEY,
            workflow_id TEXT NOT NULL,
            applicant_id TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'PENDING',
            decision TEXT,
            data TEXT NOT NULL,
            explanation TEXT,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS audit_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            request_id TEXT NOT NULL,
            stage TEXT NOT NULL,
            event TEXT NOT NULL,
            details TEXT,
            timestamp TEXT NOT NULL
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS state_history (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            request_id TEXT NOT NULL,
            from_status TEXT,
            to_status TEXT NOT NULL,
            reason TEXT,
            timestamp TEXT NOT NULL
        )
    """)

    conn.commit()
    conn.close()


def request_exists(request_id: str) -> bool:
    conn = get_connection()
    row = conn.execute(
        "SELECT request_id FROM requests WHERE request_id = ?", (request_id,)
    ).fetchone()
    conn.close()
    return row is not None


def create_request(request_id, workflow_id, applicant_id, data: dict):
    now = datetime.utcnow().isoformat()
    conn = get_connection()
    conn.execute(
        """INSERT INTO requests (request_id, workflow_id, applicant_id, status, data, created_at, updated_at)
           VALUES (?, ?, ?, 'PENDING', ?, ?, ?)""",
        (request_id, workflow_id, applicant_id, json.dumps(data), now, now),
    )
    conn.commit()
    conn.close()


def update_request(request_id, status, decision=None, explanation=None):
    now = datetime.utcnow().isoformat()
    conn = get_connection()
    conn.execute(
        """UPDATE requests SET status=?, decision=?, explanation=?, updated_at=?
           WHERE request_id=?""",
        (status, decision, json.dumps(explanation) if explanation else None, now, request_id),
    )
    conn.commit()
    conn.close()


def get_request(request_id: str):
    conn = get_connection()
    row = conn.execute(
        "SELECT * FROM requests WHERE request_id = ?", (request_id,)
    ).fetchone()
    conn.close()
    return dict(row) if row else None


def add_audit_log(request_id, stage, event, details=None):
    now = datetime.utcnow().isoformat()
    conn = get_connection()
    conn.execute(
        "INSERT INTO audit_logs (request_id, stage, event, details, timestamp) VALUES (?, ?, ?, ?, ?)",
        (request_id, stage, event, json.dumps(details) if details else None, now),
    )
    conn.commit()
    conn.close()


def get_audit_logs(request_id: str):
    conn = get_connection()
    rows = conn.execute(
        "SELECT * FROM audit_logs WHERE request_id = ? ORDER BY timestamp ASC", (request_id,)
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def add_state_history(request_id, from_status, to_status, reason=None):
    now = datetime.utcnow().isoformat()
    conn = get_connection()
    conn.execute(
        "INSERT INTO state_history (request_id, from_status, to_status, reason, timestamp) VALUES (?, ?, ?, ?, ?)",
        (request_id, from_status, to_status, reason, now),
    )
    conn.commit()
    conn.close()


def get_state_history(request_id: str):
    conn = get_connection()
    rows = conn.execute(
        "SELECT * FROM state_history WHERE request_id = ? ORDER BY timestamp ASC", (request_id,)
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]
