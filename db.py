"""SQLite storage: document_chunks (rebuilt on re-ingestion) and query_log (append-only)."""

import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone

import config

SCHEMA = """
CREATE TABLE IF NOT EXISTS document_chunks (
    chunk_id TEXT PRIMARY KEY,
    document_name TEXT NOT NULL,
    country TEXT NOT NULL,
    section_number TEXT,
    section_title TEXT NOT NULL,
    text TEXT NOT NULL,
    last_updated_date TEXT
);

CREATE TABLE IF NOT EXISTS query_log (
    query_id INTEGER PRIMARY KEY AUTOINCREMENT,
    timestamp TEXT NOT NULL,
    hr_staff_name TEXT,
    country_selected TEXT NOT NULL,
    employee_type TEXT,
    work_type TEXT,
    staff_type TEXT,
    risk_designation TEXT,
    question TEXT NOT NULL,
    answer TEXT NOT NULL,
    citations TEXT NOT NULL,
    override_applied TEXT NOT NULL,
    status TEXT NOT NULL,
    feedback TEXT
);
"""


@contextmanager
def get_connection():
    conn = sqlite3.connect(config.DB_PATH)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def init_db():
    with get_connection() as conn:
        conn.executescript(SCHEMA)


def rebuild_chunks(chunks):
    """Delete and reinsert all document_chunks rows. Called from ingest.py."""
    with get_connection() as conn:
        conn.executescript(SCHEMA)
        conn.execute("DELETE FROM document_chunks")
        conn.executemany(
            """
            INSERT INTO document_chunks
                (chunk_id, document_name, country, section_number, section_title, text, last_updated_date)
            VALUES (:chunk_id, :document_name, :country, :section_number, :section_title, :text, :last_updated_date)
            """,
            chunks,
        )


def log_query(
    hr_staff_name,
    country_selected,
    employee_type,
    work_type,
    staff_type,
    risk_designation,
    question,
    answer,
    citations,
    override_applied,
    status,
):
    """Insert one query_log row. citations is a list of dicts, stored as JSON text."""
    with get_connection() as conn:
        conn.execute(
            """
            INSERT INTO query_log
                (timestamp, hr_staff_name, country_selected, employee_type, work_type,
                 staff_type, risk_designation, question, answer, citations,
                 override_applied, status, feedback)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, NULL)
            """,
            (
                datetime.now(timezone.utc).isoformat(),
                hr_staff_name,
                country_selected,
                employee_type,
                work_type,
                staff_type,
                risk_designation,
                question,
                answer,
                json.dumps(citations),
                "yes" if override_applied else "no",
                status,
            ),
        )
        return conn.execute("SELECT last_insert_rowid() AS id").fetchone()["id"]


def update_feedback(query_id, feedback):
    """feedback is 'up' or 'down'."""
    with get_connection() as conn:
        conn.execute(
            "UPDATE query_log SET feedback = ? WHERE query_id = ?",
            (feedback, query_id),
        )
