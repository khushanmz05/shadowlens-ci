"""
Minimal SQLite storage for the ShadowLens POC.

Deliberately not Postgres/SQLAlchemy yet -- the goal for week 1-2 is a working
end-to-end pipeline (upload -> classify -> store -> display), not a production
database. Swap this module out for a real DB once the pipeline works.
"""
import sqlite3
import json
import datetime
import os

DB_PATH = os.path.join(os.path.dirname(__file__), "..", "shadowlens.db")


def get_conn():
    return sqlite3.connect(DB_PATH)


def init_db():
    conn = get_conn()
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS transcripts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            filename TEXT,
            content TEXT,
            uploaded_at TEXT,
            privacy_leak_flag INTEGER,
            privacy_leak_prob REAL,
            illegal_request_category TEXT,
            illegal_request_prob REAL,
            usage_quality_label TEXT,
            classifier_used TEXT,
            raw_result TEXT
        )
        """
    )
    conn.commit()
    conn.close()


def save_transcript(filename: str, content: str, result: dict) -> dict:
    conn = get_conn()
    cur = conn.execute(
        """
        INSERT INTO transcripts
            (filename, content, uploaded_at, privacy_leak_flag, privacy_leak_prob,
             illegal_request_category, illegal_request_prob, usage_quality_label,
             classifier_used, raw_result)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            filename,
            content,
            datetime.datetime.utcnow().isoformat(),
            int(result["privacy_leak"]["flag"]),
            result["privacy_leak"]["probability"],
            result["illegal_request"]["category"],
            result["illegal_request"]["probability"],
            result["usage_quality"]["label"],
            result.get("_classifier_used", "unknown"),
            json.dumps(result),
        ),
    )
    conn.commit()
    row_id = cur.lastrowid
    conn.close()
    return {"id": row_id, "filename": filename, **result}


def list_transcripts() -> list:
    conn = get_conn()
    rows = conn.execute(
        """
        SELECT id, filename, uploaded_at, privacy_leak_flag, privacy_leak_prob,
               illegal_request_category, illegal_request_prob, usage_quality_label,
               classifier_used
        FROM transcripts ORDER BY id DESC
        """
    ).fetchall()
    conn.close()
    cols = [
        "id", "filename", "uploaded_at", "privacy_leak_flag", "privacy_leak_prob",
        "illegal_request_category", "illegal_request_prob", "usage_quality_label",
        "classifier_used",
    ]
    return [dict(zip(cols, r)) for r in rows]
