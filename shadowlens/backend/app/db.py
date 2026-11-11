
"""
SQLite storage for the ShadowLens proof of concept.

Keeps the existing transcript classification fields while adding
organisation, user, membership, and parsed-message relationships.
"""
import sqlite3
import json
import datetime
import os


DB_PATH = os.environ.get(
    "SHADOWLENS_DB_PATH",
    os.path.join(os.path.dirname(__file__), "..", "shadowlens.db"),
)


def get_conn():
    conn = sqlite3.connect(DB_PATH)
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def _create_parsed_entries_table(conn):
    conn.execute("""
        CREATE TABLE IF NOT EXISTS parsed_entries (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            transcript_id INTEGER NOT NULL,
            sequence_number INTEGER NOT NULL,
            role TEXT NOT NULL,
            content TEXT NOT NULL,
            UNIQUE (transcript_id, sequence_number),
            FOREIGN KEY (transcript_id)
                REFERENCES transcripts(id) ON DELETE CASCADE
        )
    """)


def init_db():
    conn = get_conn()
    try:
        conn.execute("BEGIN IMMEDIATE")

        conn.execute("""
            CREATE TABLE IF NOT EXISTS organisations (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                created_at TEXT NOT NULL
            )
        """)

        conn.execute("""
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                email TEXT NOT NULL UNIQUE,
                display_name TEXT,
                created_at TEXT NOT NULL
            )
        """)

        conn.execute("""
            CREATE TABLE IF NOT EXISTS organisation_memberships (
                user_id INTEGER NOT NULL,
                organisation_id INTEGER NOT NULL,
                role TEXT NOT NULL CHECK (role IN ('admin', 'manager')),
                PRIMARY KEY (user_id, organisation_id),
                FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
                FOREIGN KEY (organisation_id)
                    REFERENCES organisations(id) ON DELETE CASCADE
            )
        """)

        conn.execute("""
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
        """)

        columns = {
            row[1]
            for row in conn.execute(
                "PRAGMA table_info(transcripts)"
            ).fetchall()
        }

        if "organisation_id" not in columns:
            conn.execute("""
                ALTER TABLE transcripts
                ADD COLUMN organisation_id INTEGER
                REFERENCES organisations(id) ON DELETE SET NULL
            """)

        if "uploaded_by_user_id" not in columns:
            conn.execute("""
                ALTER TABLE transcripts
                ADD COLUMN uploaded_by_user_id INTEGER
                REFERENCES users(id) ON DELETE SET NULL
            """)

        if "usage_metrics" not in columns:
            conn.execute("""
                ALTER TABLE transcripts
                ADD COLUMN usage_metrics TEXT
            """)

        _create_parsed_entries_table(conn)

        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()




def save_transcript(
    filename: str,
    content: str,
    result: dict,
    entries: list | None = None,
    organisation_id: int | None = None,
    uploaded_by_user_id: int | None = None,
    usage_metrics: dict | None = None,
) -> dict:
    conn = get_conn()
    try:
        cur = conn.execute(
            """
            INSERT INTO transcripts
                (filename, content, uploaded_at, privacy_leak_flag,
                 privacy_leak_prob, illegal_request_category,
                 illegal_request_prob, usage_quality_label, classifier_used,
                 raw_result, organisation_id, uploaded_by_user_id,
                 usage_metrics)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                filename,
                content,
                datetime.datetime.now(datetime.timezone.utc).isoformat(),
                int(result["privacy_leak"]["flag"]),
                result["privacy_leak"]["probability"],
                result["illegal_request"]["category"],
                result["illegal_request"]["probability"],
                result["usage_quality"]["label"],
                result.get("_classifier_used", "unknown"),
                json.dumps(result),
                organisation_id,
                uploaded_by_user_id,
                (
                    json.dumps(usage_metrics)
                    if usage_metrics is not None
                    else None
                ),
            ),
        )
        row_id = cur.lastrowid

        for index, entry in enumerate(entries or [], start=1):
            conn.execute(
                """
                INSERT INTO parsed_entries
                    (transcript_id, sequence_number, role, content)
                VALUES (?, ?, ?, ?)
                """,
                (row_id, index, entry["role"], entry["content"]),
            )

        conn.commit()
        return {
            "id": row_id,
            "filename": filename,
            **result,
            "usage_metrics": usage_metrics,
        }
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def list_transcripts() -> list:
    conn = get_conn()
    try:
        rows = conn.execute(
            """
            SELECT t.id, t.filename, t.uploaded_at, t.privacy_leak_flag,
                   t.privacy_leak_prob, t.illegal_request_category,
                   t.illegal_request_prob, t.usage_quality_label,
                   t.classifier_used, t.usage_metrics,
                   t.organisation_id, o.name
            FROM transcripts AS t
            LEFT JOIN organisations AS o ON o.id = t.organisation_id
            ORDER BY t.id DESC
            """
        ).fetchall()

        cols = [
            "id", "filename", "uploaded_at", "privacy_leak_flag",
            "privacy_leak_prob", "illegal_request_category",
            "illegal_request_prob", "usage_quality_label", "classifier_used",
            "usage_metrics", "organisation_id", "organisation_name",
        ]

        records = [dict(zip(cols, row)) for row in rows]

        for record in records:
            stored_metrics = record["usage_metrics"]
            record["usage_metrics"] = (
                json.loads(stored_metrics)
                if stored_metrics is not None
                else None
            )

        return records
    finally:
        conn.close()


def list_parsed_entries(transcript_id: int) -> list:
    conn = get_conn()
    try:
        rows = conn.execute(
            """
            SELECT id, transcript_id, sequence_number, role, content
            FROM parsed_entries
            WHERE transcript_id = ?
            ORDER BY sequence_number
            """,
            (transcript_id,),
        ).fetchall()
        cols = ["id", "transcript_id", "sequence_number", "role", "content"]
        return [dict(zip(cols, row)) for row in rows]
    finally:
        conn.close()


def backfill_usage_metrics(calculator, parser) -> None:
    """Rebuild metrics and parsed entries for records created before metrics existed."""
    conn = get_conn()
    try:
        rows = conn.execute(
            "SELECT id, filename, content FROM transcripts"
        ).fetchall()
        for transcript_id, filename, content in rows:
            entries = list_parsed_entries(transcript_id)
            if not entries or all(
                entry.get("role", "").lower() == "unknown"
                for entry in entries
            ):
                entries = parser(
                    filename or "transcript.txt",
                    (content or "").encode("utf-8"),
                )
                conn.execute(
                    "DELETE FROM parsed_entries WHERE transcript_id = ?",
                    (transcript_id,),
                )
                for index, entry in enumerate(entries, start=1):
                    conn.execute(
                        """
                        INSERT INTO parsed_entries
                            (transcript_id, sequence_number, role, content)
                        VALUES (?, ?, ?, ?)
                        """,
                        (transcript_id, index, entry["role"], entry["content"]),
                    )
            metrics = calculator(entries)
            conn.execute(
                "UPDATE transcripts SET usage_metrics = ? WHERE id = ?",
                (json.dumps(metrics), transcript_id),
            )
        conn.commit()
    finally:
        conn.close()


def list_incidents() -> list:
    """Return transcripts with a privacy or illegal-request incident."""
    conn = get_conn()
    try:
        rows = conn.execute(
            """
            SELECT t.id, t.filename, t.uploaded_at, t.privacy_leak_flag,
                   t.privacy_leak_prob, t.illegal_request_category,
                   t.illegal_request_prob, t.usage_quality_label,
                   t.classifier_used, t.usage_metrics,
                   t.organisation_id, o.name
            FROM transcripts AS t
            LEFT JOIN organisations AS o ON o.id = t.organisation_id
            WHERE t.privacy_leak_flag = 1
               OR (
                   t.illegal_request_category IS NOT NULL
                   AND t.illegal_request_category != 'none'
               )
               OR (
                   t.privacy_leak_prob IS NOT NULL
                   AND t.privacy_leak_prob >= 0.15
               )
            ORDER BY t.id DESC
            """
        ).fetchall()

        columns = [
            "id",
            "filename",
            "uploaded_at",
            "privacy_leak_flag",
            "privacy_leak_prob",
            "illegal_request_category",
            "illegal_request_prob",
            "usage_quality_label",
            "classifier_used",
            "usage_metrics",
            "organisation_id",
            "organisation_name",
        ]
        records = [dict(zip(columns, row)) for row in rows]
        for record in records:
            record["usage_metrics"] = (
                json.loads(record["usage_metrics"])
                if record["usage_metrics"] is not None
                else None
            )
        return records
    finally:
        conn.close()


def list_usage_trend_records() -> list:
    """Return stored quality labels with their upload time, team and uploader.

    Team and uploader columns stay `None` for transcripts that are not linked
    to an organisation or user yet; the trend layer reports those breakdowns
    as unavailable instead of guessing.
    """
    conn = get_conn()
    try:
        rows = conn.execute(
            """
            SELECT t.id, t.uploaded_at, t.usage_quality_label,
                   t.organisation_id, o.name,
                   t.uploaded_by_user_id, u.display_name, u.email
            FROM transcripts AS t
            LEFT JOIN organisations AS o ON o.id = t.organisation_id
            LEFT JOIN users AS u ON u.id = t.uploaded_by_user_id
            ORDER BY t.uploaded_at, t.id
            """
        ).fetchall()

        columns = [
            "id",
            "uploaded_at",
            "usage_quality_label",
            "organisation_id",
            "organisation_name",
            "uploaded_by_user_id",
            "user_display_name",
            "user_email",
        ]
        return [dict(zip(columns, row)) for row in rows]
    finally:
        conn.close()


def list_organisations() -> list:
    """Return all organisations, oldest first, for filter dropdowns."""
    conn = get_conn()
    try:
        rows = conn.execute(
            "SELECT id, name FROM organisations ORDER BY name, id"
        ).fetchall()
        return [dict(zip(("id", "name"), row)) for row in rows]
    finally:
        conn.close()


def get_transcript(transcript_id: int) -> dict | None:
    """Return a transcript and its stored classification evidence."""
    conn = get_conn()
    try:
        row = conn.execute(
            """
            SELECT id, filename, content, uploaded_at,
                   privacy_leak_flag, privacy_leak_prob,
                   illegal_request_category, illegal_request_prob,
                   usage_quality_label, classifier_used,
                   raw_result, usage_metrics
            FROM transcripts
            WHERE id = ?
            """,
            (transcript_id,),
        ).fetchone()

        if row is None:
            return None

        columns = [
            "id", "filename", "content", "uploaded_at",
            "privacy_leak_flag", "privacy_leak_prob",
            "illegal_request_category", "illegal_request_prob",
            "usage_quality_label", "classifier_used",
            "raw_result", "usage_metrics",
        ]
        record = dict(zip(columns, row))
        record["raw_result"] = (
            json.loads(record["raw_result"])
            if record["raw_result"] else None
        )
        record["usage_metrics"] = (
            json.loads(record["usage_metrics"])
            if record["usage_metrics"] else None
        )
        record["parsed_entries"] = list_parsed_entries(transcript_id)
        return record
    finally:
        conn.close()
