import sqlite3
from contextlib import contextmanager
import os
from typing import Optional, List, Dict
from models import Job, now_iso
from datetime import datetime, timedelta
DB_PATH = os.environ.get("QUEUECTL_DB", os.path.join("data", "queue.db"))
os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
os.makedirs("logs", exist_ok=True)
SCHEMA = """
PRAGMA journal_mode=WAL;
CREATE TABLE IF NOT EXISTS jobs (
    id TEXT PRIMARY KEY,
    command TEXT NOT NULL,
    state TEXT NOT NULL,
    attempts INTEGER NOT NULL,
    max_retries INTEGER NOT NULL,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    run_at TEXT NOT NULL,
    last_exit_code INTEGER,
    output TEXT,
    timeout INTEGER,
    priority INTEGER DEFAULT 0
);
CREATE TABLE IF NOT EXISTS config (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS metrics (
    key TEXT PRIMARY KEY,
    value REAL
);
"""
def init_db():
    with sqlite3.connect(DB_PATH, timeout=30) as conn:
        cur = conn.cursor()
        cur.executescript(SCHEMA)
        cur.execute("INSERT OR IGNORE INTO config (key,value) VALUES (?,?)", ("max_retries","3"))
        cur.execute("INSERT OR IGNORE INTO config (key,value) VALUES (?,?)", ("backoff_base","2"))
        cur.execute("INSERT OR IGNORE INTO metrics (key,value) VALUES (?,?)", ("jobs_processed",0))
        cur.execute("INSERT OR IGNORE INTO metrics (key,value) VALUES (?,?)", ("jobs_failed",0))
        cur.execute("INSERT OR IGNORE INTO metrics (key,value) VALUES (?,?)", ("jobs_retried",0))
        conn.commit()
@contextmanager
def get_conn():
    conn = sqlite3.connect(DB_PATH, timeout=30, isolation_level=None)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
    finally:
        conn.close()
def enqueue_job(job: Job):
    with get_conn() as conn:
        cur = conn.cursor()
        cur.execute(
            "INSERT INTO jobs (id,command,state,attempts,max_retries,created_at,updated_at,run_at,last_exit_code,output,timeout,priority) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
            (job.id, job.command, job.state, job.attempts, job.max_retries, job.created_at, job.updated_at, job.run_at, job.last_exit_code, job.output, job.timeout, job.priority)
        )
        conn.commit()
def list_jobs(state: Optional[str]=None) -> List[Dict]:
    with get_conn() as conn:
        cur = conn.cursor()
        if state:
            cur.execute("SELECT * FROM jobs WHERE state=? ORDER BY priority DESC, created_at", (state,))
        else:
            cur.execute("SELECT * FROM jobs ORDER BY priority DESC, created_at")
        rows = [dict(r) for r in cur.fetchall()]
        return rows
def get_job(job_id: str) -> Optional[Dict]:
    with get_conn() as conn:
        cur = conn.cursor()
        cur.execute("SELECT * FROM jobs WHERE id=?", (job_id,))
        r = cur.fetchone()
        return dict(r) if r else None
def update_job_fields(job_id: str, **fields):
    if not fields:
        return
    keys = ", ".join(f"{k}=?" for k in fields.keys())
    values = list(fields.values())
    values.append(job_id)
    with get_conn() as conn:
        cur = conn.cursor()
        cur.execute(f"UPDATE jobs SET {keys}, updated_at=? WHERE id=?", (*values[:-1], now_iso(), job_id))
        conn.commit()
def pick_job_for_processing(now_ts: str) -> Optional[Dict]:
    with get_conn() as conn:
        cur = conn.cursor()
        cur.execute("BEGIN IMMEDIATE")
        cur.execute(
            "SELECT id,command,attempts,max_retries,run_at,timeout,priority FROM jobs WHERE state='pending' AND run_at<=? ORDER BY priority DESC, created_at LIMIT 1",
            (now_ts,)
        )
        row = cur.fetchone()
        if not row:
            conn.commit()
            return None
        job_id = row[0]
        attempts = row[2] + 1
        cur.execute("UPDATE jobs SET state='processing', attempts=?, updated_at=? WHERE id=? AND state='pending'",
                    (attempts, now_ts, job_id))
        if cur.rowcount != 1:
            conn.commit()
            return None
        conn.commit()
        cur.execute("SELECT * FROM jobs WHERE id=?", (job_id,))
        return dict(cur.fetchone())
def move_job_to_dead(job_id: str, last_exit_code: int, output: str):
    with get_conn() as conn:
        cur = conn.cursor()
        cur.execute("UPDATE jobs SET state='dead', last_exit_code=?, output=?, updated_at=? WHERE id=?",
                    (last_exit_code, output, now_iso(), job_id))
        cur.execute("UPDATE metrics SET value = value + 1 WHERE key='jobs_failed'")
        conn.commit()
def mark_job_completed(job_id: str, exit_code: int, output: str, runtime_seconds: float = None):
    with get_conn() as conn:
        cur = conn.cursor()
        cur.execute("UPDATE jobs SET state='completed', last_exit_code=?, output=?, updated_at=? WHERE id=?",
                    (exit_code, output, now_iso(), job_id))
        cur.execute("UPDATE metrics SET value = value + 1 WHERE key='jobs_processed'")
        conn.commit()
def retry_job_schedule(job_id: str, delay_seconds: int, last_exit_code: int, output: str):
    run_at = (datetime.utcnow() + timedelta(seconds=delay_seconds)).strftime("%Y-%m-%dT%H:%M:%SZ")
    with get_conn() as conn:
        cur = conn.cursor()
        cur.execute("UPDATE jobs SET state='pending', run_at=?, last_exit_code=?, output=?, updated_at=? WHERE id=?",
                    (run_at, last_exit_code, output, now_iso(), job_id))
        cur.execute("UPDATE metrics SET value = value + 1 WHERE key='jobs_retried'")
        conn.commit()
def inc_metric(key: str, amount: float = 1):
    with get_conn() as conn:
        cur = conn.cursor()
        cur.execute("INSERT OR REPLACE INTO metrics (key,value) VALUES (?, COALESCE((SELECT value FROM metrics WHERE key=?),0) + ?)", (key,key,amount))
        conn.commit()
def get_metrics() -> Dict[str, float]:
    with get_conn() as conn:
        cur = conn.cursor()
        cur.execute("SELECT key,value FROM metrics")
        return {r['key']: r['value'] for r in cur.fetchall()}
