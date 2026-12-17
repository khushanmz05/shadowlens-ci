
"""
SQLite storage for the ShadowLens proof of concept.

Keeps the existing transcript classification fields while adding
organisation, user, membership, and parsed-message relationships.
"""
import sqlite3
import json
import datetime
import os

from . import invitations as invitation_rules
from . import retention
from . import access
from . import classifier_version


# Organisation that existing data and the first admin belong to by default.
DEFAULT_ORGANISATION = "ShadowLens"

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

        # Ingestion API (issue #61): the sender's id for idempotent retries,
        # and where the transcript came from.
        if "external_id" not in columns:
            conn.execute("ALTER TABLE transcripts ADD COLUMN external_id TEXT")
        if "source" not in columns:
            conn.execute("ALTER TABLE transcripts ADD COLUMN source TEXT")
        conn.execute("""
            CREATE UNIQUE INDEX IF NOT EXISTS transcripts_external_id
            ON transcripts (organisation_id, external_id)
            WHERE external_id IS NOT NULL
        """)

        # API keys (issue #60): the key a transcript was uploaded with.
        if "uploaded_by_api_key_id" not in columns:
            conn.execute("""
                ALTER TABLE transcripts
                ADD COLUMN uploaded_by_api_key_id INTEGER
                REFERENCES api_keys(id) ON DELETE SET NULL
            """)

        if "usage_metrics" not in columns:
            conn.execute("""
                ALTER TABLE transcripts
                ADD COLUMN usage_metrics TEXT
            """)

        # Retention (issue #17): when the conversation content was purged.
        if "content_purged_at" not in columns:
            conn.execute("""
                ALTER TABLE transcripts
                ADD COLUMN content_purged_at TEXT
            """)

        user_columns = {
            row[1]
            for row in conn.execute("PRAGMA table_info(users)").fetchall()
        }
        # Per-user retention preset; NULL means the system default.
        if "retention_preset" not in user_columns:
            conn.execute("""
                ALTER TABLE users
                ADD COLUMN retention_preset TEXT
            """)

        # Authentication (issue #54): users without a hash cannot sign in.
        if "password_hash" not in user_columns:
            conn.execute("""
                ALTER TABLE users
                ADD COLUMN password_hash TEXT
            """)

        # Evaluators (issue #94) work on ShadowLens itself: not an
        # organisation role, and only set from the command line.
        if "is_evaluator" not in user_columns:
            conn.execute("ALTER TABLE users ADD COLUMN is_evaluator INTEGER NOT NULL DEFAULT 0")

        # Sessions store only a SHA-256 hash of the browser's token.
        conn.execute("""
            CREATE TABLE IF NOT EXISTS sessions (
                token_hash TEXT PRIMARY KEY,
                user_id INTEGER NOT NULL,
                created_at TEXT NOT NULL,
                expires_at TEXT NOT NULL,
                FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
            )
        """)

        _create_parsed_entries_table(conn)

        conn.execute("""
            CREATE TABLE IF NOT EXISTS transcript_verdicts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                transcript_id INTEGER NOT NULL,
                verdict TEXT NOT NULL CHECK (verdict IN ('confirmed', 'false_alarm')),
                note TEXT,
                decided_by_user_id INTEGER,
                decided_at TEXT NOT NULL,
                FOREIGN KEY (transcript_id) REFERENCES transcripts(id) ON DELETE CASCADE,
                FOREIGN KEY (decided_by_user_id) REFERENCES users(id) ON DELETE SET NULL
            )
        """)

        conn.execute("""
            CREATE TABLE IF NOT EXISTS invitations (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                organisation_id INTEGER NOT NULL,
                token_hash TEXT NOT NULL UNIQUE,
                role TEXT NOT NULL CHECK (role IN ('admin', 'manager')),
                email TEXT,
                single_use INTEGER NOT NULL DEFAULT 1,
                use_count INTEGER NOT NULL DEFAULT 0,
                created_by_user_id INTEGER,
                created_at TEXT NOT NULL,
                expires_at TEXT NOT NULL,
                revoked_at TEXT,
                last_used_at TEXT,
                FOREIGN KEY (organisation_id)
                    REFERENCES organisations(id) ON DELETE CASCADE,
                FOREIGN KEY (created_by_user_id)
                    REFERENCES users(id) ON DELETE SET NULL
            )
        """)

        # Organisation API keys (issue #60): only a SHA-256 hash of the key
        # and a short visible prefix are stored.
        conn.execute("""
            CREATE TABLE IF NOT EXISTS api_keys (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                organisation_id INTEGER NOT NULL,
                name TEXT NOT NULL,
                scopes TEXT NOT NULL,
                prefix TEXT NOT NULL,
                key_hash TEXT NOT NULL UNIQUE,
                created_by_user_id INTEGER,
                created_at TEXT NOT NULL,
                last_used_at TEXT,
                expires_at TEXT,
                revoked_at TEXT,
                FOREIGN KEY (organisation_id)
                    REFERENCES organisations(id) ON DELETE CASCADE,
                FOREIGN KEY (created_by_user_id)
                    REFERENCES users(id) ON DELETE SET NULL
            )
        """)

        # Retention per organisation (issue #58): NULL means the system default.
        organisation_columns = {
            row[1] for row in conn.execute("PRAGMA table_info(organisations)").fetchall()
        }
        if "retention_days" not in organisation_columns:
            conn.execute("ALTER TABLE organisations ADD COLUMN retention_days INTEGER")

        conn.execute("""
            CREATE TABLE IF NOT EXISTS retention_changes (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                organisation_id INTEGER NOT NULL,
                changed_by_user_id INTEGER,
                changed_at TEXT NOT NULL,
                old_days INTEGER,
                new_days INTEGER,
                FOREIGN KEY (organisation_id)
                    REFERENCES organisations(id) ON DELETE CASCADE,
                FOREIGN KEY (changed_by_user_id)
                    REFERENCES users(id) ON DELETE SET NULL
            )
        """)

        # Teams inside an organisation (issue #56). A member has at most one
        # team per organisation; a transcript keeps the uploader's team at
        # upload, so moving someone later does not rewrite past trends.
        conn.execute("""
            CREATE TABLE IF NOT EXISTS teams (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                organisation_id INTEGER NOT NULL,
                name TEXT NOT NULL,
                created_at TEXT NOT NULL,
                FOREIGN KEY (organisation_id)
                    REFERENCES organisations(id) ON DELETE CASCADE
            )
        """)
        conn.execute(
            "CREATE UNIQUE INDEX IF NOT EXISTS teams_name"
            " ON teams (organisation_id, name COLLATE NOCASE)"
        )
        conn.execute("""
            CREATE TABLE IF NOT EXISTS team_memberships (
                user_id INTEGER NOT NULL,
                organisation_id INTEGER NOT NULL,
                team_id INTEGER NOT NULL,
                PRIMARY KEY (user_id, organisation_id),
                FOREIGN KEY (user_id, organisation_id)
                    REFERENCES organisation_memberships(user_id, organisation_id)
                    ON DELETE CASCADE,
                FOREIGN KEY (team_id) REFERENCES teams(id) ON DELETE CASCADE
            )
        """)
        transcript_columns_now = {
            row[1] for row in conn.execute("PRAGMA table_info(transcripts)").fetchall()
        }
        if "team_id" not in transcript_columns_now:
            conn.execute(
                "ALTER TABLE transcripts ADD COLUMN team_id INTEGER"
                " REFERENCES teams(id) ON DELETE SET NULL"
            )
        conn.execute("CREATE INDEX IF NOT EXISTS transcripts_team ON transcripts (team_id)")
        conn.execute(
            "CREATE INDEX IF NOT EXISTS team_memberships_team ON team_memberships (team_id)"
        )
        # Retention per team (issue #89): NULL means no period of its own.
        # A change keeps the team's name as it was; NULL is the organisation's.
        if "retention_days" not in {row[1] for row in conn.execute("PRAGMA table_info(teams)")}:
            conn.execute("ALTER TABLE teams ADD COLUMN retention_days INTEGER")
        if "team_name" not in {row[1] for row in conn.execute("PRAGMA table_info(retention_changes)")}:
            conn.execute("ALTER TABLE retention_changes ADD COLUMN team_name TEXT")
        # Members who have had a team in an organisation: only a first team
        # takes their older transcripts without one, so deleting a team and
        # reassigning its members never rewrites their history.
        conn.execute("""
            CREATE TABLE IF NOT EXISTS team_first_assignments (
                user_id INTEGER NOT NULL,
                organisation_id INTEGER NOT NULL,
                PRIMARY KEY (user_id, organisation_id),
                FOREIGN KEY (user_id, organisation_id)
                    REFERENCES organisation_memberships(user_id, organisation_id)
                    ON DELETE CASCADE
            )
        """)
        conn.execute(
            "INSERT OR IGNORE INTO team_first_assignments (user_id, organisation_id)"
            " SELECT user_id, organisation_id FROM team_memberships"
        )

        # Small key/value store for app state, such as when the scheduled
        # purge last ran, so the next run can be shown after a restart.
        conn.execute("""
            CREATE TABLE IF NOT EXISTS app_state (
                key TEXT PRIMARY KEY,
                value TEXT
            )
        """)

        conn.execute("""
            CREATE TABLE IF NOT EXISTS schema_migrations (
                name TEXT PRIMARY KEY,
                applied_at TEXT NOT NULL
            )
        """)
        # Permissions per member (issue #59): a manager's switches away from
        # the defaults, their history, and the conversation access log.
        conn.execute("""
            CREATE TABLE IF NOT EXISTS member_permissions (
                user_id INTEGER NOT NULL,
                organisation_id INTEGER NOT NULL,
                permission TEXT NOT NULL,
                granted INTEGER NOT NULL,
                PRIMARY KEY (user_id, organisation_id, permission),
                FOREIGN KEY (user_id, organisation_id)
                    REFERENCES organisation_memberships(user_id, organisation_id)
                    ON DELETE CASCADE
            )
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS permission_changes (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                organisation_id INTEGER NOT NULL,
                member_user_id INTEGER,
                member_name TEXT,
                changed_by_user_id INTEGER,
                changed_at TEXT NOT NULL,
                permission TEXT NOT NULL,
                granted INTEGER NOT NULL,
                FOREIGN KEY (organisation_id) REFERENCES organisations(id) ON DELETE CASCADE,
                FOREIGN KEY (member_user_id) REFERENCES users(id) ON DELETE SET NULL,
                FOREIGN KEY (changed_by_user_id) REFERENCES users(id) ON DELETE SET NULL
            )
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS content_views (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                organisation_id INTEGER NOT NULL,
                transcript_id INTEGER,
                filename TEXT NOT NULL,
                user_id INTEGER,
                user_name TEXT,
                viewed_at TEXT NOT NULL,
                FOREIGN KEY (organisation_id) REFERENCES organisations(id) ON DELETE CASCADE,
                FOREIGN KEY (transcript_id) REFERENCES transcripts(id) ON DELETE SET NULL,
                FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE SET NULL
            )
        """)
        conn.execute(
            "CREATE INDEX IF NOT EXISTS content_views_organisation"
            " ON content_views (organisation_id, viewed_at)"
        )
        conn.execute(
            "CREATE INDEX IF NOT EXISTS content_views_transcript ON content_views (transcript_id)"
        )

        _run_once(conn, "assign_unowned_transcripts_to_default_org", _assign_unowned_transcripts)
        # Managers existing before #59 saw every team: they keep that until an
        # admin switches it off. Managers added later start with their team.
        _run_once(conn, "managers_keep_all_teams", _managers_keep_all_teams)

        # How much of each transcript the classifiers saw (#53); kept after
        # the conversation is purged, since it describes the analysis.
        columns = {row[1] for row in conn.execute("PRAGMA table_info(transcripts)")}
        for column in ("classified_chars", "total_chars", "classify_calls"):
            if column not in columns:
                conn.execute(f"ALTER TABLE transcripts ADD COLUMN {column} INTEGER")
        _run_once(conn, "mark_partially_classified", _mark_partially_classified)

        # Classifier versions (#92): the configuration behind each finding.
        conn.execute("""
            CREATE TABLE IF NOT EXISTS classifier_versions (
                id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                config TEXT NOT NULL,
                first_used_at TEXT NOT NULL
            )
        """)
        columns = {row[1] for row in conn.execute("PRAGMA table_info(transcripts)")}
        if "classifier_version" not in columns:
            conn.execute(
                "ALTER TABLE transcripts ADD COLUMN classifier_version TEXT"
                " REFERENCES classifier_versions(id)"
            )
        _run_once(conn, "legacy_classifier_version", _legacy_classifier_version)

        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()




def _legacy_classifier_version(conn):
    """Transcripts classified before #92 get the honest 'legacy' version."""
    conn.execute(
        "INSERT OR IGNORE INTO classifier_versions (id, name, config, first_used_at) VALUES (?, ?, ?, ?)",
        (classifier_version.LEGACY_ID, classifier_version.LEGACY_NAME,
         json.dumps(classifier_version.LEGACY_CONFIG), _utc_now_iso()),
    )
    conn.execute(
        "UPDATE transcripts SET classifier_version = ? WHERE classifier_version IS NULL",
        (classifier_version.LEGACY_ID,),
    )


def _mark_partially_classified(conn):
    """Before #53 the classifiers saw the first 6,000 characters. Transcripts
    whose text is still there record that; purged ones stay unknown."""
    conn.execute(
        "UPDATE transcripts SET classified_chars = MIN(length(content), 6000),"
        " total_chars = length(content), classify_calls = 1"
        " WHERE content IS NOT NULL AND classified_chars IS NULL"
    )


def _managers_keep_all_teams(conn):
    conn.execute(
        "INSERT OR IGNORE INTO member_permissions (user_id, organisation_id, permission, granted)"
        " SELECT user_id, organisation_id, 'all_teams', 1"
        " FROM organisation_memberships WHERE role = 'manager'"
    )


def _run_once(conn, name, migration):
    """Apply a data migration a single time, recorded in schema_migrations."""
    if conn.execute(
        "SELECT 1 FROM schema_migrations WHERE name = ?", (name,)
    ).fetchone():
        return
    migration(conn)
    conn.execute(
        "INSERT INTO schema_migrations (name, applied_at) VALUES (?, ?)",
        (name, datetime.datetime.now(datetime.timezone.utc).isoformat()),
    )


def _get_or_create_organisation(conn, name: str) -> int:
    row = conn.execute(
        "SELECT id FROM organisations WHERE name = ? ORDER BY id LIMIT 1", (name,)
    ).fetchone()
    if row:
        return row[0]
    return conn.execute(
        "INSERT INTO organisations (name, created_at) VALUES (?, ?)",
        (name, datetime.datetime.now(datetime.timezone.utc).isoformat()),
    ).lastrowid


def _assign_unowned_transcripts(conn):
    """Issue #18: transcripts uploaded before access control had no
    organisation and would become invisible once data is scoped. Hand them to
    the default organisation. Runs once only: later NULLs (for example after an
    organisation is deleted) must stay orphaned, not move to another tenant."""
    if not conn.execute(
        "SELECT 1 FROM transcripts WHERE organisation_id IS NULL LIMIT 1"
    ).fetchone():
        return
    organisation_id = _get_or_create_organisation(conn, DEFAULT_ORGANISATION)
    conn.execute(
        "UPDATE transcripts SET organisation_id = ? WHERE organisation_id IS NULL",
        (organisation_id,),
    )


class DuplicateExternalId(Exception):
    """The organisation already has a transcript with this external id."""

    def __init__(self, transcript_id: int):
        super().__init__(transcript_id)
        self.transcript_id = transcript_id


def find_transcript_by_external_id(organisation_id: int | None, external_id: str) -> int | None:
    conn = get_conn()
    try:
        row = conn.execute(
            "SELECT id FROM transcripts WHERE organisation_id = ? AND external_id = ?",
            (organisation_id, external_id),
        ).fetchone()
        return row[0] if row else None
    finally:
        conn.close()


def find_member_by_email(organisation_id: int, email: str) -> int | None:
    """A member of this organisation with this email (case-insensitive).
    Other organisations' users are never matched."""
    conn = get_conn()
    try:
        row = conn.execute(
            """
            SELECT u.id FROM users AS u
            JOIN organisation_memberships AS m ON m.user_id = u.id
            WHERE m.organisation_id = ? AND lower(u.email) = lower(?)
            """,
            (organisation_id, email.strip()),
        ).fetchone()
        return row[0] if row else None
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
    uploaded_by_api_key_id: int | None = None,
    external_id: str | None = None,
    source: str | None = None,
) -> dict:
    """Store a classified transcript. Raises DuplicateExternalId when the
    organisation already has a transcript with this external id (#61)."""
    coverage = result.get("_coverage") or {}
    version = result.get("_classifier_version") or {}
    conn = get_conn()
    try:
        if version.get("id"):
            # Recorded once, the first time a version classifies something.
            conn.execute(
                "INSERT OR IGNORE INTO classifier_versions (id, name, config, first_used_at)"
                " VALUES (?, ?, ?, ?)",
                (version["id"], version["name"], json.dumps(version["config"], sort_keys=True), _utc_now_iso()),
            )
        cur = conn.execute(
            """
            INSERT INTO transcripts
                (filename, content, uploaded_at, privacy_leak_flag,
                 privacy_leak_prob, illegal_request_category,
                 illegal_request_prob, usage_quality_label, classifier_used,
                 raw_result, organisation_id, uploaded_by_user_id,
                 usage_metrics, uploaded_by_api_key_id, external_id, source,
                 classified_chars, total_chars, classify_calls, classifier_version, team_id)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?,
                    (SELECT team_id FROM team_memberships
                     WHERE organisation_id = ? AND user_id = ?))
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
                uploaded_by_api_key_id,
                external_id,
                source,
                coverage.get("classified_chars"),
                coverage.get("total_chars"),
                coverage.get("calls"),
                version.get("id"),
                organisation_id,
                uploaded_by_user_id,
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
    except sqlite3.IntegrityError:
        conn.rollback()
        existing = external_id is not None and conn.execute(
            "SELECT id FROM transcripts WHERE organisation_id = ? AND external_id = ?",
            (organisation_id, external_id),
        ).fetchone()
        if existing:
            raise DuplicateExternalId(existing[0]) from None
        raise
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
                   t.organisation_id, o.name,
                   t.uploaded_by_user_id,
                   COALESCE(up.display_name, up.email, 'API key ' || k.name),
                   t.team_id, tm.name,
                   t.classified_chars, t.total_chars, t.classify_calls,
                   t.classifier_version, cvn.name
            FROM transcripts AS t
            LEFT JOIN classifier_versions AS cvn ON cvn.id = t.classifier_version
            LEFT JOIN organisations AS o ON o.id = t.organisation_id
            LEFT JOIN users AS up ON up.id = t.uploaded_by_user_id
            LEFT JOIN api_keys AS k ON k.id = t.uploaded_by_api_key_id
            LEFT JOIN teams AS tm ON tm.id = t.team_id
            ORDER BY t.id DESC
            """
        ).fetchall()

        cols = [
            "id", "filename", "uploaded_at", "privacy_leak_flag",
            "privacy_leak_prob", "illegal_request_category",
            "illegal_request_prob", "usage_quality_label", "classifier_used",
            "usage_metrics", "organisation_id", "organisation_name",
            "uploaded_by_user_id", "uploaded_by_name", "team_id", "team_name",
            "classified_chars", "total_chars", "classify_calls",
            "classifier_version", "classifier_version_name",
        ]

        records = [dict(zip(cols, row)) for row in rows]
        _attach_verdicts(conn, records)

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
        # Purged transcripts have no content left: rebuilding from it would
        # overwrite the metrics that retention deliberately keeps.
        rows = conn.execute(
            "SELECT id, filename, content FROM transcripts"
            " WHERE content_purged_at IS NULL"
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
                   t.uploaded_by_user_id, u.display_name, u.email,
                   t.team_id, tm.name
            FROM transcripts AS t
            LEFT JOIN organisations AS o ON o.id = t.organisation_id
            LEFT JOIN users AS u ON u.id = t.uploaded_by_user_id
            LEFT JOIN teams AS tm ON tm.id = t.team_id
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
            "team_id",
            "team_name",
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
            SELECT t.id, t.filename, t.content, t.uploaded_at,
                   t.privacy_leak_flag, t.privacy_leak_prob,
                   t.illegal_request_category, t.illegal_request_prob,
                   t.usage_quality_label, t.classifier_used,
                   t.raw_result, t.usage_metrics,
                   t.content_purged_at, u.retention_preset, org.retention_days,
                   tm.retention_days, tm.name,
                   t.organisation_id, t.uploaded_by_user_id,
                   COALESCE(u.display_name, u.email, 'API key ' || k.name),
                   t.uploaded_by_api_key_id, t.team_id,
                   t.classified_chars, t.total_chars, t.classify_calls,
                   t.classifier_version, cvn.name
            FROM transcripts AS t
            LEFT JOIN classifier_versions AS cvn ON cvn.id = t.classifier_version
            LEFT JOIN users AS u ON u.id = t.uploaded_by_user_id
            LEFT JOIN api_keys AS k ON k.id = t.uploaded_by_api_key_id
            LEFT JOIN organisations AS org ON org.id = t.organisation_id
            LEFT JOIN teams AS tm ON tm.id = t.team_id
            WHERE t.id = ?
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
            "content_purged_at", "retention_preset", "organisation_retention_days",
            "team_retention_days", "team_name",
            "organisation_id", "uploaded_by_user_id", "uploaded_by_name",
            "uploaded_by_api_key_id", "team_id",
            "classified_chars", "total_chars", "classify_calls",
            "classifier_version", "classifier_version_name",
        ]
        record = dict(zip(columns, row))
        _attach_verdicts(conn, [record])
        user_preset = record["retention_preset"]
        org_days = record.pop("organisation_retention_days")
        team_days = record.pop("team_retention_days")
        record["retention_preset"] = retention.effective_preset(user_preset)
        record["retention_days"], record["retention_source"] = retention.effective_period(
            user_preset, org_days, team_days
        )
        record.update(
            retention.expiry_dates(record["uploaded_at"], user_preset, org_days, team_days)
        )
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


def delete_transcript(transcript_id: int) -> bool:
    """Delete one transcript and its parsed entries. Returns False if missing."""
    conn = get_conn()
    try:
        cur = conn.execute("DELETE FROM transcripts WHERE id = ?", (transcript_id,))
        conn.commit()
        return cur.rowcount > 0
    finally:
        conn.close()


def get_user(user_id: int) -> dict | None:
    conn = get_conn()
    try:
        row = conn.execute(
            "SELECT id, email, display_name, retention_preset FROM users WHERE id = ?",
            (user_id,),
        ).fetchone()
        if row is None:
            return None
        user = dict(zip(("id", "email", "display_name", "retention_preset"), row))
        user["effective_retention_preset"] = retention.effective_preset(
            user["retention_preset"]
        )
        return user
    finally:
        conn.close()


def set_user_retention(user_id: int, preset: str | None) -> dict | None:
    """Set a user's retention preset (None = system default). None if no user."""
    if preset is not None and preset not in retention.PRESETS:
        raise ValueError(f"Unknown retention preset: {preset}")
    conn = get_conn()
    try:
        cur = conn.execute(
            "UPDATE users SET retention_preset = ? WHERE id = ?",
            (preset, user_id),
        )
        conn.commit()
        if cur.rowcount == 0:
            return None
    finally:
        conn.close()
    return get_user(user_id)


def purge_expired(now=None) -> dict:
    """Apply the retention policy once.

    Purges conversation content past its retention period and deletes whole
    records past the findings retention period. Returns how many of each.
    """
    now = now or retention.now()
    conn = get_conn()
    try:
        rows = conn.execute(
            """
            SELECT t.id, t.uploaded_at, t.content_purged_at, u.retention_preset,
                   o.retention_days, tm.retention_days
            FROM transcripts AS t
            LEFT JOIN users AS u ON u.id = t.uploaded_by_user_id
            LEFT JOIN organisations AS o ON o.id = t.organisation_id
            LEFT JOIN teams AS tm ON tm.id = t.team_id
            """
        ).fetchall()

        to_delete, to_purge = [], []
        for transcript_id, uploaded_at, purged_at, preset, org_days, team_days in rows:
            expiry = retention.expiry_dates(uploaded_at, preset, org_days, team_days)
            if expiry["content_expires_at"] is None:
                continue  # unknown upload date: never guess, keep it
            if retention.parse_timestamp(expiry["record_expires_at"]) <= now:
                to_delete.append(transcript_id)
            elif (
                purged_at is None
                and retention.parse_timestamp(expiry["content_expires_at"]) <= now
            ):
                to_purge.append(transcript_id)

        purged_at = now.isoformat()
        for transcript_id in to_purge:
            conn.execute(
                "DELETE FROM parsed_entries WHERE transcript_id = ?",
                (transcript_id,),
            )
            conn.execute(
                """
                UPDATE transcripts
                SET content = NULL, raw_result = NULL, content_purged_at = ?
                WHERE id = ?
                """,
                (purged_at, transcript_id),
            )
            # A verdict note can quote the conversation: it goes with the text,
            # while the verdict, its author and date stay as findings (#69).
            conn.execute(
                "UPDATE transcript_verdicts SET note = NULL WHERE transcript_id = ?",
                (transcript_id,),
            )
        for transcript_id in to_delete:
            conn.execute("DELETE FROM transcripts WHERE id = ?", (transcript_id,))

        conn.commit()
        return {"content_purged": len(to_purge), "records_deleted": len(to_delete)}
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


# --- authentication (issue #54) -------------------------------------------

def _utc_now_iso() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def is_evaluator(user_id: int) -> bool:
    conn = get_conn()
    try:
        return conn.execute("SELECT 1 FROM users WHERE id = ? AND is_evaluator = 1", (user_id,)).fetchone() is not None
    finally:
        conn.close()


def set_evaluator(email: str, on: bool) -> bool:
    """False when no account has this email."""
    conn = get_conn()
    try:
        changed = conn.execute(
            "UPDATE users SET is_evaluator = ? WHERE lower(email) = lower(?)", (int(on), email.strip())
        ).rowcount
        conn.commit()
        return changed > 0
    finally:
        conn.close()


def list_evaluators() -> list[str]:
    conn = get_conn()
    try:
        return [row[0] for row in conn.execute("SELECT email FROM users WHERE is_evaluator = 1 ORDER BY email")]
    finally:
        conn.close()


def get_user_credentials(email: str) -> dict | None:
    conn = get_conn()
    try:
        row = conn.execute(
            "SELECT id, password_hash FROM users WHERE lower(email) = lower(?)",
            (email.strip(),),
        ).fetchone()
        return {"id": row[0], "password_hash": row[1]} if row else None
    finally:
        conn.close()


def get_user_profile(user_id: int) -> dict | None:
    """Public view of a user plus their organisation memberships."""
    conn = get_conn()
    try:
        row = conn.execute(
            "SELECT id, email, display_name FROM users WHERE id = ?", (user_id,)
        ).fetchone()
        if row is None:
            return None
        memberships = conn.execute(
            """
            SELECT m.organisation_id, o.name, m.role, tm.team_id, t.name
            FROM organisation_memberships AS m
            JOIN organisations AS o ON o.id = m.organisation_id
            LEFT JOIN team_memberships AS tm
                ON tm.user_id = m.user_id AND tm.organisation_id = m.organisation_id
            LEFT JOIN teams AS t ON t.id = tm.team_id
            WHERE m.user_id = ?
            ORDER BY o.name, o.id
            """,
            (user_id,),
        ).fetchall()
        overrides = _overrides(conn, "user_id = ?", (user_id,))
        result = []
        for m in memberships:
            switches = overrides.get((user_id, m[0]), {})
            result.append({
                "organisation_id": m[0], "organisation_name": m[1], "role": m[2],
                "team_id": m[3], "team_name": m[4], "overrides": switches,
                "permissions": sorted(access.effective_permissions(m[2], switches)),
            })
        return {
            "id": row[0],
            "email": row[1],
            "display_name": row[2],
            "memberships": result,
        }
    finally:
        conn.close()


def create_session(token_hash: str, user_id: int, expires_at) -> None:
    conn = get_conn()
    try:
        now = _utc_now_iso()
        conn.execute("DELETE FROM sessions WHERE expires_at <= ?", (now,))
        conn.execute(
            "INSERT INTO sessions (token_hash, user_id, created_at, expires_at)"
            " VALUES (?, ?, ?, ?)",
            (token_hash, user_id, now, expires_at.isoformat()),
        )
        conn.commit()
    finally:
        conn.close()


def get_session_user(token_hash: str, now) -> dict | None:
    conn = get_conn()
    try:
        row = conn.execute(
            "SELECT user_id FROM sessions WHERE token_hash = ? AND expires_at > ?",
            (token_hash, now.isoformat()),
        ).fetchone()
    finally:
        conn.close()
    return get_user_profile(row[0]) if row else None


def delete_session(token_hash: str) -> None:
    conn = get_conn()
    try:
        conn.execute("DELETE FROM sessions WHERE token_hash = ?", (token_hash,))
        conn.commit()
    finally:
        conn.close()


def upsert_user_with_password(email: str, display_name: str | None, password_hash: str) -> int:
    """Create the user, or set the password of an existing one. Returns the id."""
    conn = get_conn()
    try:
        row = conn.execute(
            "SELECT id FROM users WHERE lower(email) = lower(?)", (email.strip(),)
        ).fetchone()
        if row:
            conn.execute(
                "UPDATE users SET password_hash = ?,"
                " display_name = COALESCE(?, display_name) WHERE id = ?",
                (password_hash, display_name, row[0]),
            )
            # A password change signs the user out everywhere.
            conn.execute("DELETE FROM sessions WHERE user_id = ?", (row[0],))
            user_id = row[0]
        else:
            cur = conn.execute(
                "INSERT INTO users (email, display_name, created_at, password_hash)"
                " VALUES (?, ?, ?, ?)",
                (email.strip(), display_name, _utc_now_iso(), password_hash),
            )
            user_id = cur.lastrowid
        conn.commit()
        return user_id
    finally:
        conn.close()


def ensure_admin_membership(user_id: int, organisation_name: str) -> int:
    """Make the user an admin of the named organisation (created if missing)."""
    conn = get_conn()
    try:
        organisation_id = _get_or_create_organisation(conn, organisation_name)
        conn.execute(
            """
            INSERT INTO organisation_memberships (user_id, organisation_id, role)
            VALUES (?, ?, 'admin')
            ON CONFLICT (user_id, organisation_id) DO UPDATE SET role = 'admin'
            """,
            (user_id, organisation_id),
        )
        conn.commit()
        return organisation_id
    finally:
        conn.close()


# --- organisation management (issue #55) ----------------------------------

class LastAdminError(Exception):
    """Raised when a change would leave an organisation without an admin."""


def create_organisation(name: str, creator_user_id: int) -> dict:
    """Create an organisation with the creator as its first admin."""
    conn = get_conn()
    try:
        conn.execute("BEGIN IMMEDIATE")
        organisation_id = conn.execute(
            "INSERT INTO organisations (name, created_at) VALUES (?, ?)",
            (name, _utc_now_iso()),
        ).lastrowid
        conn.execute(
            "INSERT INTO organisation_memberships (user_id, organisation_id, role)"
            " VALUES (?, ?, 'admin')",
            (creator_user_id, organisation_id),
        )
        conn.commit()
        return {"id": organisation_id, "name": name}
    finally:
        conn.close()


def get_organisation(organisation_id: int) -> dict | None:
    """Organisation details with member and transcript counts."""
    conn = get_conn()
    try:
        row = conn.execute(
            """
            SELECT o.id, o.name, o.created_at,
                   (SELECT COUNT(*) FROM organisation_memberships
                    WHERE organisation_id = o.id),
                   (SELECT COUNT(*) FROM transcripts WHERE organisation_id = o.id)
            FROM organisations AS o WHERE o.id = ?
            """,
            (organisation_id,),
        ).fetchone()
        if row is None:
            return None
        return dict(zip(
            ("id", "name", "created_at", "member_count", "transcript_count"), row
        ))
    finally:
        conn.close()


def rename_organisation(organisation_id: int, name: str) -> None:
    conn = get_conn()
    try:
        conn.execute(
            "UPDATE organisations SET name = ? WHERE id = ?", (name, organisation_id)
        )
        conn.commit()
    finally:
        conn.close()


def delete_organisation(organisation_id: int) -> int:
    """Delete an organisation, its memberships and all of its transcripts
    (with their parsed messages and findings). Returns the number of
    transcripts deleted. Transcripts are deleted rather than orphaned: nobody
    could see orphaned data any more, so keeping it would serve no purpose."""
    conn = get_conn()
    try:
        conn.execute("BEGIN IMMEDIATE")
        deleted = conn.execute(
            "DELETE FROM transcripts WHERE organisation_id = ?", (organisation_id,)
        ).rowcount
        conn.execute("DELETE FROM organisations WHERE id = ?", (organisation_id,))
        conn.commit()
        return deleted
    finally:
        conn.close()


def list_members(organisation_id: int) -> list:
    conn = get_conn()
    try:
        rows = conn.execute(
            """
            SELECT u.id, u.email, u.display_name, m.role, tm.team_id, t.name
            FROM organisation_memberships AS m
            JOIN users AS u ON u.id = m.user_id
            LEFT JOIN team_memberships AS tm
                ON tm.user_id = m.user_id AND tm.organisation_id = m.organisation_id
            LEFT JOIN teams AS t ON t.id = tm.team_id
            WHERE m.organisation_id = ?
            ORDER BY m.role, lower(coalesce(u.display_name, u.email)), u.id
            """,
            (organisation_id,),
        ).fetchall()
        overrides = _overrides(conn, "organisation_id = ?", (organisation_id,))
        members = [
            dict(zip(("user_id", "email", "display_name", "role", "team_id", "team_name"), row))
            for row in rows
        ]
        for member in members:
            member["overrides"] = overrides.get((member["user_id"], organisation_id), {})
        return members
    finally:
        conn.close()


def _member_role(conn, organisation_id: int, user_id: int) -> str | None:
    row = conn.execute(
        "SELECT role FROM organisation_memberships"
        " WHERE organisation_id = ? AND user_id = ?",
        (organisation_id, user_id),
    ).fetchone()
    return row[0] if row else None


def _check_not_last_admin(conn, organisation_id: int) -> None:
    admins = conn.execute(
        "SELECT COUNT(*) FROM organisation_memberships"
        " WHERE organisation_id = ? AND role = 'admin'",
        (organisation_id,),
    ).fetchone()[0]
    if admins <= 1:
        raise LastAdminError("An organisation must keep at least one admin")


def set_member_role(organisation_id: int, user_id: int, role: str) -> bool:
    """Change a member's role. Returns False if they are not a member; raises
    LastAdminError when demoting the only admin. The check and the update run
    in one write transaction, so two admins demoting each other at the same
    time cannot both succeed."""
    conn = get_conn()
    try:
        conn.execute("BEGIN IMMEDIATE")
        current = _member_role(conn, organisation_id, user_id)
        if current is None:
            return False
        if current == "admin" and role != "admin":
            _check_not_last_admin(conn, organisation_id)
        conn.execute(
            "UPDATE organisation_memberships SET role = ?"
            " WHERE organisation_id = ? AND user_id = ?",
            (role, organisation_id, user_id),
        )
        conn.commit()
        return True
    finally:
        conn.close()


def remove_member(organisation_id: int, user_id: int) -> bool:
    """Remove a member. Returns False if they are not a member; raises
    LastAdminError when removing the only admin. Transcripts they uploaded
    stay with the organisation."""
    conn = get_conn()
    try:
        conn.execute("BEGIN IMMEDIATE")
        current = _member_role(conn, organisation_id, user_id)
        if current is None:
            return False
        if current == "admin":
            _check_not_last_admin(conn, organisation_id)
        conn.execute(
            "DELETE FROM organisation_memberships"
            " WHERE organisation_id = ? AND user_id = ?",
            (organisation_id, user_id),
        )
        conn.commit()
        return True
    finally:
        conn.close()


# --- invitations (issue #57) ----------------------------------------------

_INVITATION_COLUMNS = (
    "id", "organisation_id", "organisation_name", "role", "email", "single_use",
    "use_count", "created_by_user_id", "created_by_name", "created_at",
    "expires_at", "revoked_at", "last_used_at",
)
_INVITATION_SELECT = """
    SELECT i.id, i.organisation_id, o.name, i.role, i.email, i.single_use,
           i.use_count, i.created_by_user_id,
           COALESCE(u.display_name, u.email), i.created_at, i.expires_at,
           i.revoked_at, i.last_used_at
    FROM invitations AS i
    JOIN organisations AS o ON o.id = i.organisation_id
    LEFT JOIN users AS u ON u.id = i.created_by_user_id
"""


def _invitation(row) -> dict | None:
    if row is None:
        return None
    invitation = dict(zip(_INVITATION_COLUMNS, row))
    invitation["single_use"] = bool(invitation["single_use"])
    return invitation


def create_invitation(
    organisation_id: int, token_hash: str, role: str, email: str | None,
    single_use: bool, expires_at, created_by_user_id: int,
) -> dict:
    conn = get_conn()
    try:
        invitation_id = conn.execute(
            """
            INSERT INTO invitations (organisation_id, token_hash, role, email,
                single_use, created_by_user_id, created_at, expires_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (organisation_id, token_hash, role, email, int(single_use),
             created_by_user_id, _utc_now_iso(), expires_at.isoformat()),
        ).lastrowid
        conn.commit()
        return _invitation(conn.execute(
            _INVITATION_SELECT + " WHERE i.id = ?", (invitation_id,)
        ).fetchone())
    finally:
        conn.close()


def list_invitations(organisation_id: int) -> list:
    conn = get_conn()
    try:
        rows = conn.execute(
            _INVITATION_SELECT + " WHERE i.organisation_id = ? ORDER BY i.created_at DESC, i.id DESC",
            (organisation_id,),
        ).fetchall()
        return [_invitation(row) for row in rows]
    finally:
        conn.close()


def get_invitation_by_token_hash(token_hash: str) -> dict | None:
    conn = get_conn()
    try:
        return _invitation(conn.execute(
            _INVITATION_SELECT + " WHERE i.token_hash = ?", (token_hash,)
        ).fetchone())
    finally:
        conn.close()


def revoke_invitation(organisation_id: int, invitation_id: int) -> bool:
    conn = get_conn()
    try:
        cur = conn.execute(
            "UPDATE invitations SET revoked_at = ?"
            " WHERE id = ? AND organisation_id = ? AND revoked_at IS NULL",
            (_utc_now_iso(), invitation_id, organisation_id),
        )
        conn.commit()
        return cur.rowcount > 0
    finally:
        conn.close()


def _consume_invitation(conn, token_hash: str, email: str, at) -> dict:
    """Validate an invitation inside the caller's write transaction (so two
    people cannot both use a single-use link) and count one use."""
    error = invitation_rules.InvitationError
    invitation = _invitation(conn.execute(
        _INVITATION_SELECT + " WHERE i.token_hash = ?", (token_hash,)
    ).fetchone())
    if invitation is None:
        raise error("invalid")
    state = invitation_rules.status(invitation, at)
    if state != "pending":
        raise error(state)
    if invitation["email"] and invitation["email"] != email.strip().lower():
        raise error("email_mismatch")
    conn.execute(
        "UPDATE invitations SET use_count = use_count + 1, last_used_at = ? WHERE id = ?",
        (at.isoformat(), invitation["id"]),
    )
    return invitation


def accept_invitation(token_hash: str, user_id: int, at) -> dict:
    """Add an existing user to the invitation's organisation."""
    conn = get_conn()
    try:
        conn.execute("BEGIN IMMEDIATE")
        email = conn.execute("SELECT email FROM users WHERE id = ?", (user_id,)).fetchone()[0]
        invitation = _consume_invitation(conn, token_hash, email, at)
        if _member_role(conn, invitation["organisation_id"], user_id) is not None:
            raise invitation_rules.InvitationError("already_member")
        conn.execute(
            "INSERT INTO organisation_memberships (user_id, organisation_id, role) VALUES (?, ?, ?)",
            (user_id, invitation["organisation_id"], invitation["role"]),
        )
        conn.commit()
        return invitation
    finally:
        conn.close()


def register_with_invitation(
    token_hash: str, email: str, display_name: str, password_hash: str,
    at,
) -> tuple[int, dict]:
    """Create an account and its membership in one transaction."""
    conn = get_conn()
    try:
        conn.execute("BEGIN IMMEDIATE")
        invitation = _consume_invitation(conn, token_hash, email, at)
        if conn.execute(
            "SELECT 1 FROM users WHERE lower(email) = lower(?)", (email.strip(),)
        ).fetchone():
            raise invitation_rules.InvitationError("account_exists")
        user_id = conn.execute(
            "INSERT INTO users (email, display_name, created_at, password_hash) VALUES (?, ?, ?, ?)",
            (email.strip(), display_name, at.isoformat(), password_hash),
        ).lastrowid
        conn.execute(
            "INSERT INTO organisation_memberships (user_id, organisation_id, role) VALUES (?, ?, ?)",
            (user_id, invitation["organisation_id"], invitation["role"]),
        )
        conn.commit()
        return user_id, invitation
    finally:
        conn.close()


# --- review verdicts (issue #69) ------------------------------------------

_VERDICT_COLUMNS = ("verdict", "note", "decided_by_user_id", "decided_by_name", "decided_at")
_VERDICT_SELECT = """
    SELECT v.transcript_id, v.verdict, v.note, v.decided_by_user_id,
           COALESCE(u.display_name, u.email), v.decided_at
    FROM transcript_verdicts AS v
    LEFT JOIN users AS u ON u.id = v.decided_by_user_id
"""


def _verdict(row) -> dict:
    return dict(zip(_VERDICT_COLUMNS, row[1:]))


def _attach_verdicts(conn, records: list) -> None:
    """Set each record's `verdict` to its newest verdict, or None."""
    for record in records:
        record["verdict"] = None
    if not records:
        return
    by_id = {record["id"]: record for record in records}
    placeholders = ",".join("?" * len(by_id))
    rows = conn.execute(
        _VERDICT_SELECT + f"""
        WHERE v.id IN (
            SELECT MAX(id) FROM transcript_verdicts
            WHERE transcript_id IN ({placeholders}) GROUP BY transcript_id
        )
        """,
        list(by_id),
    ).fetchall()
    for row in rows:
        if row[0] in by_id:
            by_id[row[0]]["verdict"] = _verdict(row)


def set_verdict(transcript_id: int, verdict: str, note: str | None, user_id: int) -> dict:
    """Record a new verdict; earlier ones stay as history."""
    conn = get_conn()
    try:
        verdict_id = conn.execute(
            "INSERT INTO transcript_verdicts"
            " (transcript_id, verdict, note, decided_by_user_id, decided_at)"
            " VALUES (?, ?, ?, ?, ?)",
            (transcript_id, verdict, note, user_id, _utc_now_iso()),
        ).lastrowid
        conn.commit()
        return _verdict(conn.execute(_VERDICT_SELECT + " WHERE v.id = ?", (verdict_id,)).fetchone())
    finally:
        conn.close()


def verdict_history(transcript_id: int) -> list:
    """All verdicts of a transcript, newest first."""
    conn = get_conn()
    try:
        rows = conn.execute(
            _VERDICT_SELECT + " WHERE v.transcript_id = ? ORDER BY v.id DESC",
            (transcript_id,),
        ).fetchall()
        return [_verdict(row) for row in rows]
    finally:
        conn.close()


# --- API keys (issue #60) -----------------------------------------------------

_API_KEY_COLUMNS = (
    "id", "organisation_id", "name", "scopes", "prefix", "created_by_user_id",
    "created_by_name", "created_at", "last_used_at", "expires_at", "revoked_at",
)
_API_KEY_SELECT = """
    SELECT k.id, k.organisation_id, k.name, k.scopes, k.prefix, k.created_by_user_id,
           COALESCE(u.display_name, u.email), k.created_at, k.last_used_at,
           k.expires_at, k.revoked_at
    FROM api_keys AS k
    LEFT JOIN users AS u ON u.id = k.created_by_user_id
"""


def _api_key(row) -> dict | None:
    if row is None:
        return None
    key = dict(zip(_API_KEY_COLUMNS, row))
    key["scopes"] = key["scopes"].split(",") if key["scopes"] else []
    return key


def create_api_key(
    organisation_id: int, name: str, scopes: list, prefix: str, key_hash: str,
    expires_at, created_by_user_id: int,
) -> dict:
    conn = get_conn()
    try:
        key_id = conn.execute(
            """
            INSERT INTO api_keys (organisation_id, name, scopes, prefix, key_hash,
                created_by_user_id, created_at, expires_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (organisation_id, name, ",".join(scopes), prefix, key_hash, created_by_user_id,
             _utc_now_iso(), expires_at.isoformat() if expires_at else None),
        ).lastrowid
        conn.commit()
        return _api_key(conn.execute(_API_KEY_SELECT + " WHERE k.id = ?", (key_id,)).fetchone())
    finally:
        conn.close()


def list_active_api_keys(organisation_id: int, now) -> list:
    """Keys that still work: not revoked and not expired, newest first."""
    conn = get_conn()
    try:
        rows = conn.execute(
            _API_KEY_SELECT
            + " WHERE k.organisation_id = ? AND k.revoked_at IS NULL"
              " AND (k.expires_at IS NULL OR k.expires_at > ?)"
              " ORDER BY k.created_at DESC, k.id DESC",
            (organisation_id, now.isoformat()),
        ).fetchall()
        return [_api_key(row) for row in rows]
    finally:
        conn.close()


def find_active_api_key(key_hash: str, now) -> dict | None:
    conn = get_conn()
    try:
        return _api_key(conn.execute(
            _API_KEY_SELECT
            + " WHERE k.key_hash = ? AND k.revoked_at IS NULL"
              " AND (k.expires_at IS NULL OR k.expires_at > ?)",
            (key_hash, now.isoformat()),
        ).fetchone())
    finally:
        conn.close()


def touch_api_key(key_id: int, now, not_since) -> None:
    """Record a use, unless one was already recorded after `not_since`."""
    conn = get_conn()
    try:
        conn.execute(
            "UPDATE api_keys SET last_used_at = ?"
            " WHERE id = ? AND (last_used_at IS NULL OR last_used_at < ?)",
            (now.isoformat(), key_id, not_since.isoformat()),
        )
        conn.commit()
    finally:
        conn.close()


def revoke_api_key(organisation_id: int, key_id: int, now) -> bool:
    """Revoke a key that still works; False if missing, revoked or expired."""
    conn = get_conn()
    try:
        cur = conn.execute(
            "UPDATE api_keys SET revoked_at = ?"
            " WHERE id = ? AND organisation_id = ? AND revoked_at IS NULL"
            " AND (expires_at IS NULL OR expires_at > ?)",
            (now.isoformat(), key_id, organisation_id, now.isoformat()),
        )
        conn.commit()
        return cur.rowcount > 0
    finally:
        conn.close()


# --- retention per organisation (issue #58) -------------------------------------

def get_organisation_retention(organisation_id: int) -> int | None:
    conn = get_conn()
    try:
        row = conn.execute(
            "SELECT retention_days FROM organisations WHERE id = ?", (organisation_id,)
        ).fetchone()
        return row[0] if row else None
    finally:
        conn.close()


def set_organisation_retention(organisation_id: int, days: int | None, user_id: int) -> bool:
    """Save the period and record the change. False (nothing recorded) when
    the value is unchanged."""
    conn = get_conn()
    try:
        conn.execute("BEGIN IMMEDIATE")
        row = conn.execute(
            "SELECT retention_days FROM organisations WHERE id = ?", (organisation_id,)
        ).fetchone()
        old = row[0] if row else None
        if row is None or old == days:
            conn.rollback()
            return False
        conn.execute(
            "UPDATE organisations SET retention_days = ? WHERE id = ?", (days, organisation_id)
        )
        _record_retention_change(conn, organisation_id, user_id, old, days)
        conn.commit()
        return True
    finally:
        conn.close()


def _record_retention_change(conn, organisation_id, user_id, old, new, team_name=None) -> None:
    conn.execute(
        """
        INSERT INTO retention_changes
            (organisation_id, changed_by_user_id, changed_at, old_days, new_days, team_name)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (organisation_id, user_id, _utc_now_iso(), old, new, team_name),
    )


def retention_history(organisation_id: int, limit: int = 20) -> list:
    """The changes to the organisation's period and its teams' (#89), newest first."""
    conn = get_conn()
    try:
        rows = conn.execute(
            """
            SELECT c.id, c.changed_at, COALESCE(u.display_name, u.email), c.old_days, c.new_days, c.team_name
            FROM retention_changes AS c
            LEFT JOIN users AS u ON u.id = c.changed_by_user_id
            WHERE c.organisation_id = ?
            ORDER BY c.changed_at DESC, c.id DESC
            LIMIT ?
            """,
            (organisation_id, limit),
        ).fetchall()
        return [
            dict(zip(("id", "changed_at", "changed_by_name", "old_days", "new_days", "team_name"), row))
            for row in rows
        ]
    finally:
        conn.close()


def count_content_purged_with(organisation_id: int, org_days: int | None, now=None) -> int:
    """How many of the organisation's transcripts would lose their content at
    the next purge if its period were `org_days` (user presets and team periods still apply)."""
    now = now or retention.now()
    return sum(
        _content_expired(uploaded_at, now, preset, org_days, team_days)
        for uploaded_at, preset, _, team_days in _unpurged("t.organisation_id = ?", (organisation_id,))
    )


def _unpurged(where: str, params: tuple) -> list:
    """(uploaded_at, user preset, organisation days, team days) of the
    matching transcripts that still have their content."""
    conn = get_conn()
    try:
        return conn.execute(
            f"""
            SELECT t.uploaded_at, u.retention_preset, o.retention_days, tm.retention_days
            FROM transcripts AS t
            LEFT JOIN users AS u ON u.id = t.uploaded_by_user_id
            LEFT JOIN organisations AS o ON o.id = t.organisation_id
            LEFT JOIN teams AS tm ON tm.id = t.team_id
            WHERE t.content_purged_at IS NULL AND {where}
            """,
            params,
        ).fetchall()
    finally:
        conn.close()


def _content_expired(uploaded_at, now, preset, org_days, team_days) -> bool:
    expires = retention.expiry_dates(uploaded_at, preset, org_days, team_days)["content_expires_at"]
    return expires is not None and retention.parse_timestamp(expires) <= now


# --- retention per team (issue #89) ---------------------------------------------

def set_team_retention(team_id: int, days: int | None, user_id: int) -> dict | None:
    """Save the team's period and record the change (nothing is recorded when
    the value is the same). The team, or None if it no longer exists."""
    conn = get_conn()
    try:
        conn.execute("BEGIN IMMEDIATE")
        row = conn.execute(
            "SELECT organisation_id, name, retention_days FROM teams WHERE id = ?", (team_id,)
        ).fetchone()
        if row is None:
            conn.rollback()
            return None
        organisation_id, name, old = row
        if old != days:
            conn.execute("UPDATE teams SET retention_days = ? WHERE id = ?", (days, team_id))
            _record_retention_change(conn, organisation_id, user_id, old, days, name)
        conn.commit()
    finally:
        conn.close()
    return get_team(team_id)


def count_team_content_purged_with(team_id: int, days: int | None, now=None) -> int:
    """How many of the team's transcripts would lose their content at the next
    purge if its period were `days` (None: no period of its own)."""
    now = now or retention.now()
    return sum(
        _content_expired(uploaded_at, now, preset, org_days, days)
        for uploaded_at, preset, org_days, _ in _unpurged("t.team_id = ?", (team_id,))
    )


def count_first_team_content_purged(organisation_id: int, user_id: int, team_id: int, now=None) -> int:
    """How many more conversations the next purge would delete if this member
    joined this team. Only a first team takes a member's older transcripts
    (set_member_team), so it is 0 for any later one."""
    now = now or retention.now()
    conn = get_conn()
    try:
        had_team = conn.execute(
            "SELECT 1 FROM team_first_assignments WHERE user_id = ? AND organisation_id = ?",
            (user_id, organisation_id),
        ).fetchone()
        team = conn.execute("SELECT retention_days FROM teams WHERE id = ?", (team_id,)).fetchone()
    finally:
        conn.close()
    if had_team or team is None:
        return 0
    rows = _unpurged(
        "t.organisation_id = ? AND t.uploaded_by_user_id = ? AND t.team_id IS NULL", (organisation_id, user_id)
    )
    return sum(
        _content_expired(uploaded_at, now, preset, org_days, team[0])
        and not _content_expired(uploaded_at, now, preset, org_days, None)
        for uploaded_at, preset, org_days, _ in rows
    )


def record_scheduled_purge(at) -> None:
    conn = get_conn()
    try:
        conn.execute(
            "INSERT INTO app_state (key, value) VALUES ('last_scheduled_purge_at', ?)"
            " ON CONFLICT(key) DO UPDATE SET value = excluded.value",
            (at.isoformat(),),
        )
        conn.commit()
    finally:
        conn.close()


def last_scheduled_purge() -> str | None:
    conn = get_conn()
    try:
        row = conn.execute(
            "SELECT value FROM app_state WHERE key = 'last_scheduled_purge_at'"
        ).fetchone()
        return row[0] if row else None
    finally:
        conn.close()


# --- teams (issue #56) ------------------------------------------------------------

class DuplicateTeamName(Exception):
    """Another team of the organisation already has this name (case ignored)."""


class TeamNotFound(Exception):
    """No such team in this organisation."""


def _check_team_name_free(conn, organisation_id: int, name: str, except_id: int | None = None) -> None:
    # Python's casefold also folds non-ASCII ("Équipe", "straße"), which
    # SQLite's NOCASE index does not.
    folded = name.casefold()
    for team_id, existing in conn.execute(
        "SELECT id, name FROM teams WHERE organisation_id = ?", (organisation_id,)
    ):
        if team_id != except_id and existing.casefold() == folded:
            raise DuplicateTeamName(name)


def _is_unique_violation(error: sqlite3.IntegrityError) -> bool:
    return "UNIQUE" in str(error)


_TEAM_SELECT = """
    SELECT t.id, t.organisation_id, t.name, t.created_at,
           (SELECT COUNT(*) FROM team_memberships WHERE team_id = t.id),
           (SELECT COUNT(*) FROM transcripts WHERE team_id = t.id),
           t.retention_days, o.retention_days
    FROM teams AS t
    JOIN organisations AS o ON o.id = t.organisation_id
"""
_TEAM_COLUMNS = (
    "id", "organisation_id", "name", "created_at", "member_count", "transcript_count", "retention_days",
)


def _team(row) -> dict:
    """A team, with the period its conversations get before personal presets (#89)."""
    *values, org_days = row
    team = dict(zip(_TEAM_COLUMNS, values))
    team["effective_retention_days"] = retention.effective_period(None, org_days, team["retention_days"])[0]
    return team


def list_teams(organisation_ids) -> list:
    ids = list(organisation_ids)
    if not ids:
        return []
    conn = get_conn()
    try:
        rows = conn.execute(
            _TEAM_SELECT
            + f" WHERE t.organisation_id IN ({', '.join('?' * len(ids))})"
            " ORDER BY lower(t.name), t.id",
            ids,
        ).fetchall()
        return [_team(row) for row in rows]
    finally:
        conn.close()


def get_team(team_id: int) -> dict | None:
    conn = get_conn()
    try:
        row = conn.execute(_TEAM_SELECT + " WHERE t.id = ?", (team_id,)).fetchone()
        return _team(row) if row else None
    finally:
        conn.close()


def create_team(organisation_id: int, name: str) -> dict:
    conn = get_conn()
    try:
        conn.execute("BEGIN IMMEDIATE")
        _check_team_name_free(conn, organisation_id, name)
        cur = conn.execute(
            "INSERT INTO teams (organisation_id, name, created_at) VALUES (?, ?, ?)",
            (organisation_id, name, _utc_now_iso()),
        )
        conn.commit()
        team_id = cur.lastrowid
    except sqlite3.IntegrityError as error:
        conn.rollback()
        if _is_unique_violation(error):
            raise DuplicateTeamName(name) from None
        raise
    finally:
        conn.close()
    return get_team(team_id)


def rename_team(team_id: int, name: str) -> dict | None:
    """The renamed team, or None if it no longer exists."""
    conn = get_conn()
    try:
        conn.execute("BEGIN IMMEDIATE")
        row = conn.execute("SELECT organisation_id FROM teams WHERE id = ?", (team_id,)).fetchone()
        if row is None:
            conn.rollback()
            return None
        _check_team_name_free(conn, row[0], name, except_id=team_id)
        conn.execute("UPDATE teams SET name = ? WHERE id = ?", (name, team_id))
        conn.commit()
    except sqlite3.IntegrityError as error:
        conn.rollback()
        if _is_unique_violation(error):
            raise DuplicateTeamName(name) from None
        raise
    finally:
        conn.close()
    return get_team(team_id)


def delete_team(team_id: int, user_id: int | None = None) -> None:
    """Members and transcripts of the team are left with no team, so its
    retention period no longer applies: that is recorded as a change (#89)."""
    conn = get_conn()
    try:
        conn.execute("BEGIN IMMEDIATE")
        row = conn.execute(
            "SELECT organisation_id, name, retention_days FROM teams WHERE id = ?", (team_id,)
        ).fetchone()
        if row is not None and row[2] is not None:
            _record_retention_change(conn, row[0], user_id, row[2], None, row[1])
        conn.execute("DELETE FROM teams WHERE id = ?", (team_id,))
        conn.commit()
    finally:
        conn.close()


def set_member_team(organisation_id: int, user_id: int, team_id: int | None) -> bool:
    """Put a member in a team, or in none. False if they are not a member;
    TeamNotFound if the team is not one of the organisation's (checked inside
    the write, so a team deleted meanwhile is refused cleanly). A member's
    first team in the organisation also takes their transcripts there that
    have no team; later moves never change stored transcripts."""
    conn = get_conn()
    try:
        conn.execute("BEGIN IMMEDIATE")
        if _member_role(conn, organisation_id, user_id) is None:
            conn.rollback()
            return False
        if team_id is None:
            conn.execute(
                "DELETE FROM team_memberships WHERE organisation_id = ? AND user_id = ?",
                (organisation_id, user_id),
            )
            conn.commit()
            return True
        owner = conn.execute("SELECT organisation_id FROM teams WHERE id = ?", (team_id,)).fetchone()
        if owner is None or owner[0] != organisation_id:
            conn.rollback()
            raise TeamNotFound(team_id)
        conn.execute(
            """
            INSERT INTO team_memberships (user_id, organisation_id, team_id)
            VALUES (?, ?, ?)
            ON CONFLICT (user_id, organisation_id) DO UPDATE SET team_id = excluded.team_id
            """,
            (user_id, organisation_id, team_id),
        )
        first = conn.execute(
            "INSERT OR IGNORE INTO team_first_assignments (user_id, organisation_id) VALUES (?, ?)",
            (user_id, organisation_id),
        ).rowcount == 1
        if first:
            conn.execute(
                "UPDATE transcripts SET team_id = ?"
                " WHERE organisation_id = ? AND uploaded_by_user_id = ? AND team_id IS NULL",
                (team_id, organisation_id, user_id),
            )
        conn.commit()
        return True
    finally:
        conn.close()


# --- permissions per member and the access log (issue #59) -------------------------

def _overrides(conn, where: str, params: tuple) -> dict:
    """{(user_id, organisation_id): {permission: granted}} for matching rows."""
    result: dict = {}
    for user_id, organisation_id, permission, granted in conn.execute(
        f"SELECT user_id, organisation_id, permission, granted FROM member_permissions WHERE {where}",
        params,
    ):
        result.setdefault((user_id, organisation_id), {})[permission] = bool(granted)
    return result


def set_member_permission(
    organisation_id: int, user_id: int, permission: str, granted: bool, default: bool, changed_by: int,
) -> bool:
    """Switch one permission for a member and record it. Only differences
    from the default are stored. False when nothing changes."""
    conn = get_conn()
    try:
        conn.execute("BEGIN IMMEDIATE")
        row = conn.execute(
            "SELECT granted FROM member_permissions"
            " WHERE user_id = ? AND organisation_id = ? AND permission = ?",
            (user_id, organisation_id, permission),
        ).fetchone()
        current = bool(row[0]) if row else default
        if current == granted:
            conn.rollback()
            return False
        if granted == default:
            conn.execute(
                "DELETE FROM member_permissions"
                " WHERE user_id = ? AND organisation_id = ? AND permission = ?",
                (user_id, organisation_id, permission),
            )
        else:
            conn.execute(
                "INSERT INTO member_permissions (user_id, organisation_id, permission, granted)"
                " VALUES (?, ?, ?, ?)"
                " ON CONFLICT (user_id, organisation_id, permission)"
                " DO UPDATE SET granted = excluded.granted",
                (user_id, organisation_id, permission, int(granted)),
            )
        name = conn.execute(
            "SELECT COALESCE(display_name, email) FROM users WHERE id = ?", (user_id,)
        ).fetchone()
        conn.execute(
            """
            INSERT INTO permission_changes
                (organisation_id, member_user_id, member_name, changed_by_user_id,
                 changed_at, permission, granted)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (organisation_id, user_id, name[0] if name else None, changed_by,
             _utc_now_iso(), permission, int(granted)),
        )
        conn.commit()
        return True
    finally:
        conn.close()


def permission_history(organisation_id: int, user_id: int, limit: int = 20) -> list:
    conn = get_conn()
    try:
        rows = conn.execute(
            """
            SELECT c.id, c.changed_at, COALESCE(u.display_name, u.email), c.permission, c.granted
            FROM permission_changes AS c
            LEFT JOIN users AS u ON u.id = c.changed_by_user_id
            WHERE c.organisation_id = ? AND c.member_user_id = ?
            ORDER BY c.changed_at DESC, c.id DESC
            LIMIT ?
            """,
            (organisation_id, user_id, limit),
        ).fetchall()
        return [
            {"id": r[0], "changed_at": r[1], "changed_by_name": r[2], "permission": r[3], "granted": bool(r[4])}
            for r in rows
        ]
    finally:
        conn.close()


CONTENT_VIEW_REPEAT_MINUTES = 10


def _recent_view(conn, transcript_id: int, user_id: int, now: str) -> bool:
    last = conn.execute(
        "SELECT viewed_at FROM content_views WHERE transcript_id = ? AND user_id = ?"
        " ORDER BY id DESC LIMIT 1",
        (transcript_id, user_id),
    ).fetchone()
    if last is None:
        return False
    gap = datetime.datetime.fromisoformat(now) - datetime.datetime.fromisoformat(last[0])
    return gap < datetime.timedelta(minutes=CONTENT_VIEW_REPEAT_MINUTES)


def record_content_view(organisation_id: int, transcript_id: int, filename: str, user_id: int) -> bool:
    """Record that a user was shown a conversation; a repeat by the same
    person within CONTENT_VIEW_REPEAT_MINUTES counts once. True if recorded."""
    now = _utc_now_iso()
    conn = get_conn()
    try:
        # Read first without a write lock: most page loads are repeats.
        if _recent_view(conn, transcript_id, user_id, now):
            return False
        conn.execute("BEGIN IMMEDIATE")
        last = conn.execute(
            "SELECT viewed_at FROM content_views WHERE transcript_id = ? AND user_id = ?"
            " ORDER BY id DESC LIMIT 1",
            (transcript_id, user_id),
        ).fetchone()
        if last is not None:
            gap = datetime.datetime.fromisoformat(now) - datetime.datetime.fromisoformat(last[0])
            if gap < datetime.timedelta(minutes=CONTENT_VIEW_REPEAT_MINUTES):
                conn.rollback()
                return False
        name = conn.execute(
            "SELECT COALESCE(display_name, email) FROM users WHERE id = ?", (user_id,)
        ).fetchone()
        conn.execute(
            "INSERT INTO content_views (organisation_id, transcript_id, filename, user_id, user_name, viewed_at)"
            " VALUES (?, ?, ?, ?, ?, ?)",
            (organisation_id, transcript_id, filename, user_id, name[0] if name else None, now),
        )
        conn.commit()
        return True
    finally:
        conn.close()


def content_views(organisation_id: int, transcript_id: int | None = None, limit: int = 100) -> list:
    """Conversation views, newest first. Names and file names are kept as they
    were, so entries stay readable after an account or transcript is deleted."""
    where = "v.organisation_id = ?"
    params: list = [organisation_id]
    if transcript_id is not None:
        where += " AND v.transcript_id = ?"
        params.append(transcript_id)
    conn = get_conn()
    try:
        rows = conn.execute(
            f"""
            SELECT v.id, v.transcript_id, v.filename, v.user_id,
                   COALESCE(u.display_name, u.email, v.user_name), v.viewed_at
            FROM content_views AS v
            LEFT JOIN users AS u ON u.id = v.user_id
            WHERE {where}
            ORDER BY v.viewed_at DESC, v.id DESC
            LIMIT ?
            """,
            (*params, limit),
        ).fetchall()
        return [
            dict(zip(("id", "transcript_id", "filename", "user_id", "user_name", "viewed_at"), row))
            for row in rows
        ]
    finally:
        conn.close()
