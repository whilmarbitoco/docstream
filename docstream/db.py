"""SQLite job store for runs (P0: single record; P1 will expand)."""
from __future__ import annotations

import os
import sqlite3
from typing import Optional


def _conn(workdir: str) -> sqlite3.Connection:
    os.makedirs(workdir, exist_ok=True)
    db_path = os.path.join(workdir, "jobs.db")
    conn = sqlite3.connect(db_path)
    conn.execute(
        """CREATE TABLE IF NOT EXISTS jobs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            source TEXT,
            schema TEXT,
            needs_review INTEGER,
            result_json TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )"""
    )
    conn.commit()
    return conn


def save_job(workdir: str, source: str, schema_name: str, needs_review: bool, result_json: str) -> int:
    conn = _conn(workdir)
    cur = conn.execute(
        "INSERT INTO jobs (source, schema, needs_review, result_json) VALUES (?,?,?,?)",
        (source, schema_name, int(needs_review), result_json),
    )
    conn.commit()
    job_id = cur.lastrowid
    conn.close()
    return job_id


def get_job(workdir: str, job_id: int) -> Optional[dict]:
    conn = _conn(workdir)
    row = conn.execute("SELECT * FROM jobs WHERE id=?", (job_id,)).fetchone()
    conn.close()
    if not row:
        return None
    cols = ["id", "source", "schema", "needs_review", "result_json", "created_at"]
    return dict(zip(cols, row))
