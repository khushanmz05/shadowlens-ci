from fastapi.testclient import TestClient
import sqlite3
from app.main import app
from app import db as db_module
from app import classify as classify_module
from conftest import ensure_test_org


def _fresh_db(tmp_path, monkeypatch):
    monkeypatch.setattr(db_module, "DB_PATH", str(tmp_path / "test.db"))
    db_module.init_db()


def test_health(tmp_path, monkeypatch):
    _fresh_db(tmp_path, monkeypatch)
    client = TestClient(app)
    resp = client.get("/api/health")
    assert resp.status_code == 200
    assert resp.json() == {"status": "ok"}


def test_upload_and_list(tmp_path, monkeypatch):
    _fresh_db(tmp_path, monkeypatch)

    fake_result = {
        "privacy_leak": {"flag": False, "probability": 0.05},
        "illegal_request": {"category": "none", "probability": 0.02},
        "usage_quality": {"label": "adequate", "notes": ""},
        "_classifier_used": "fake",
    }
    monkeypatch.setattr(classify_module, "classify_transcript", lambda text: fake_result)

    client = TestClient(app)
    resp = client.post(
        "/api/transcripts",
        files={"file": ("test.txt", b"User: hello\nAI: hi there", "text/plain")},
    )
    assert resp.status_code == 200
    assert resp.json()["usage_quality"]["label"] == "adequate"

    resp2 = client.get("/api/transcripts")
    assert resp2.status_code == 200
    assert len(resp2.json()) == 1


def test_upload_empty_file_rejected(tmp_path, monkeypatch):
    _fresh_db(tmp_path, monkeypatch)
    client = TestClient(app)
    resp = client.post(
        "/api/transcripts",
        files={"file": ("empty.txt", b"   ", "text/plain")},
    )
    assert resp.status_code == 400


def test_bulk_upload_processes_valid_files_and_reports_invalid_files(
    tmp_path, monkeypatch
):
    _fresh_db(tmp_path, monkeypatch)

    fake_result = {
        "privacy_leak": {"flag": False, "probability": 0.05},
        "illegal_request": {"category": "none", "probability": 0.02},
        "usage_quality": {"label": "adequate", "notes": ""},
        "_classifier_used": "fake",
    }
    monkeypatch.setattr(classify_module, "classify_transcript", lambda text: fake_result)

    client = TestClient(app)
    response = client.post(
        "/api/transcripts/bulk",
        files=[
            ("files", ("first.txt", b"User: hello\nAI: hi", "text/plain")),
            ("files", ("empty.txt", b"   ", "text/plain")),
            ("files", ("second.txt", b"User: bye\nAI: goodbye", "text/plain")),
        ],
    )

    assert response.status_code == 200
    body = response.json()
    assert body["total"] == 3
    assert [item["filename"] for item in body["uploaded"]] == [
        "first.txt",
        "second.txt",
    ]
    assert body["errors"] == [{
        "filename": "empty.txt",
        "status": 400,
        "message": "File is empty or contained no readable messages",
    }]


def test_database_migration_is_idempotent(tmp_path, monkeypatch):
    _fresh_db(tmp_path, monkeypatch)

    db_module.init_db()

    conn = db_module.get_conn()
    tables = {
        row[0]
        for row in conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table'"
        ).fetchall()
    }
    conn.close()

    assert {
        "users",
        "organisations",
        "organisation_memberships",
        "transcripts",
        "parsed_entries",
    }.issubset(tables)


def test_migration_preserves_existing_transcripts(tmp_path, monkeypatch):
    db_path = tmp_path / "legacy.db"
    monkeypatch.setattr(db_module, "DB_PATH", str(db_path))

    # Simulate the original database schema.
    conn = sqlite3.connect(db_path)
    conn.execute(
        """
        CREATE TABLE transcripts (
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
    conn.execute(
        "INSERT INTO transcripts (filename, content) VALUES (?, ?)",
        ("old.txt", "User: hello"),
    )
    conn.commit()
    conn.close()

    db_module.init_db()

    conn = db_module.get_conn()
    row = conn.execute(
        "SELECT id, filename, content, organisation_id, uploaded_by_user_id "
        "FROM transcripts"
    ).fetchone()
    conn.close()

    # Issue #18: pre-existing transcripts are handed to the default organisation.
    assert row[:3] == (1, "old.txt", "User: hello")
    assert row[4] is None
    conn = db_module.get_conn()
    org_name = conn.execute(
        "SELECT name FROM organisations WHERE id = ?", (row[3],)
    ).fetchone()[0]
    conn.close()
    assert org_name == db_module.DEFAULT_ORGANISATION


def test_parsed_entries_are_saved_in_sequence(tmp_path, monkeypatch):
    _fresh_db(tmp_path, monkeypatch)

    result = {
        "privacy_leak": {"flag": False, "probability": 0.05},
        "illegal_request": {"category": "none", "probability": 0.02},
        "usage_quality": {"label": "adequate", "notes": ""},
        "_classifier_used": "test",
    }
    entries = [
        {"role": "User", "content": "Hello"},
        {"role": "AI", "content": "Hi there"},
    ]

    saved = db_module.save_transcript(
        "conversation.txt",
        "User: Hello\nAI: Hi there",
        result,
        entries=entries,
    )

    stored = db_module.list_parsed_entries(saved["id"])

    assert [entry["sequence_number"] for entry in stored] == [1, 2]
    assert [entry["role"] for entry in stored] == ["User", "AI"]
    assert [entry["content"] for entry in stored] == ["Hello", "Hi there"]


def test_parsed_entry_requires_existing_transcript(tmp_path, monkeypatch):
    _fresh_db(tmp_path, monkeypatch)

    conn = db_module.get_conn()
    try:
        conn.execute(
            """
            INSERT INTO parsed_entries
                (transcript_id, sequence_number, role, content)
            VALUES (?, ?, ?, ?)
            """,
            (9999, 1, "User", "orphan"),
        )
        conn.commit()
        assert False, "Expected a foreign-key violation"
    except sqlite3.IntegrityError:
        pass
    finally:
        conn.close()


def test_membership_requires_existing_user_and_organisation(
    tmp_path, monkeypatch
):
    _fresh_db(tmp_path, monkeypatch)

    conn = db_module.get_conn()
    try:
        conn.execute(
            """
            INSERT INTO organisation_memberships
                (user_id, organisation_id, role)
            VALUES (?, ?, ?)
            """,
            (9999, 9999, "admin"),
        )
        conn.commit()
        assert False, "Expected a foreign-key violation"
    except sqlite3.IntegrityError:
        pass
    finally:
        conn.close()


def test_upload_saves_parsed_entries(tmp_path, monkeypatch):
    _fresh_db(tmp_path, monkeypatch)

    fake_result = {
        "privacy_leak": {"flag": False, "probability": 0.05},
        "illegal_request": {"category": "none", "probability": 0.02},
        "usage_quality": {"label": "adequate", "notes": ""},
        "_classifier_used": "fake",
    }
    monkeypatch.setattr(
        classify_module,
        "classify_transcript",
        lambda text: fake_result,
    )

    client = TestClient(app)
    response = client.post(
        "/api/transcripts",
        files={
            "file": (
                "conversation.txt",
                b"User: Hello\nAI: Hi there",
                "text/plain",
            )
        },
    )

    assert response.status_code == 200

    transcript_id = response.json()["id"]
    entries = db_module.list_parsed_entries(transcript_id)

    assert [
        (entry["sequence_number"], entry["role"], entry["content"])
        for entry in entries
    ] == [
        (1, "User", "Hello"),
        (2, "AI", "Hi there"),
    ]



def test_migration_rolls_back_on_failure(tmp_path, monkeypatch):
    db_path = tmp_path / "rollback.db"
    monkeypatch.setattr(db_module, "DB_PATH", str(db_path))

    conn = sqlite3.connect(db_path)
    conn.execute("""
        CREATE TABLE transcripts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            filename TEXT,
            content TEXT
        )
    """)
    conn.execute(
        "INSERT INTO transcripts (filename, content) VALUES (?, ?)",
        ("existing.txt", "keep this"),
    )
    conn.commit()
    conn.close()

    def fail_parsed_entries(conn):
        raise sqlite3.OperationalError("simulated migration failure")

    monkeypatch.setattr(
        db_module, "_create_parsed_entries_table", fail_parsed_entries
    )

    try:
        db_module.init_db()
        assert False, "Expected migration to fail"
    except sqlite3.OperationalError as exc:
        assert "simulated migration failure" in str(exc)

    conn = sqlite3.connect(db_path)
    tables = {
        row[0]
        for row in conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table'"
        ).fetchall()
    }
    columns = {
        row[1]
        for row in conn.execute("PRAGMA table_info(transcripts)").fetchall()
    }
    record = conn.execute(
        "SELECT filename, content FROM transcripts WHERE id = 1"
    ).fetchone()
    conn.close()

    assert tables == {"transcripts", "sqlite_sequence"}
    assert "organisation_id" not in columns
    assert "uploaded_by_user_id" not in columns
    assert record == ("existing.txt", "keep this")


def test_upload_returns_usage_metrics(tmp_path, monkeypatch):
    _fresh_db(tmp_path, monkeypatch)

    fake_result = {
        "privacy_leak": {"flag": False, "probability": 0.05},
        "illegal_request": {"category": "none", "probability": 0.02},
        "usage_quality": {"label": "adequate", "notes": ""},
        "_classifier_used": "fake",
    }
    monkeypatch.setattr(
        classify_module,
        "classify_transcript",
        lambda text: fake_result,
    )

    client = TestClient(app)
    response = client.post(
        "/api/transcripts",
        files={
            "file": (
                "conversation.txt",
                b"User: Hello\nAI: Hi there",
                "text/plain",
            )
        },
    )

    assert response.status_code == 200
    metrics = response.json()["usage_metrics"]
    assert metrics["transcript_length"]["value"] == 13
    assert metrics["human_content_chars"] == 5
    assert metrics["ai_content_chars"] == 8
    assert metrics["human_share_percent"] == 38.46
    assert metrics["ai_share_percent"] == 61.54


def test_list_transcripts_includes_saved_usage_metrics(
    tmp_path, monkeypatch
):
    _fresh_db(tmp_path, monkeypatch)

    fake_result = {
        "privacy_leak": {"flag": False, "probability": 0.05},
        "illegal_request": {"category": "none", "probability": 0.02},
        "usage_quality": {"label": "adequate", "notes": ""},
        "_classifier_used": "fake",
    }
    monkeypatch.setattr(
        classify_module,
        "classify_transcript",
        lambda text: fake_result,
    )

    client = TestClient(app)
    upload = client.post(
        "/api/transcripts",
        files={
            "file": (
                "conversation.txt",
                b"User: Hello\nAI: Hi there",
                "text/plain",
            )
        },
    )
    assert upload.status_code == 200

    response = client.get("/api/transcripts")

    assert response.status_code == 200
    records = response.json()
    assert len(records) == 1
    assert records[0]["usage_metrics"]["transcript_length"]["value"] == 13
    assert records[0]["usage_metrics"]["human_content_chars"] == 5


def test_incidents_feed_includes_flagged_transcripts(tmp_path, monkeypatch):
    _fresh_db(tmp_path, monkeypatch)

    result = {
        "privacy_leak": {"flag": True, "probability": 0.85},
        "illegal_request": {"category": "none", "probability": 0.1},
        "usage_quality": {"label": "adequate", "notes": ""},
        "_classifier_used": "test",
    }
    db_module.save_transcript("flagged.txt", "Sensitive content", result, organisation_id=ensure_test_org())

    client = TestClient(app)
    response = client.get("/api/incidents")

    assert response.status_code == 200
    incidents = response.json()
    assert len(incidents) == 1
    assert incidents[0]["filename"] == "flagged.txt"
    assert incidents[0]["privacy_leak_prob"] == 0.85


def test_incidents_feed_includes_illegal_request(tmp_path, monkeypatch):
    _fresh_db(tmp_path, monkeypatch)

    result = {
        "privacy_leak": {"flag": False, "probability": 0.05},
        "illegal_request": {"category": "fraud", "probability": 0.9},
        "usage_quality": {"label": "adequate", "notes": ""},
        "_classifier_used": "test",
    }
    db_module.save_transcript("fraud.txt", "Suspicious request", result, organisation_id=ensure_test_org())

    client = TestClient(app)
    response = client.get("/api/incidents")

    assert response.status_code == 200
    incidents = response.json()
    assert len(incidents) == 1
    assert incidents[0]["illegal_request_category"] == "fraud"


def test_incidents_feed_does_not_treat_missing_probability_as_zero_incident(
    tmp_path, monkeypatch
):
    _fresh_db(tmp_path, monkeypatch)

    result = {
        "privacy_leak": {"flag": False, "probability": None},
        "illegal_request": {"category": "none", "probability": None},
        "usage_quality": {"label": "adequate", "notes": ""},
        "_classifier_used": "test",
    }
    db_module.save_transcript("unknown.txt", "Unclassified content", result, organisation_id=ensure_test_org())

    client = TestClient(app)
    response = client.get("/api/incidents")

    assert response.status_code == 200
    assert response.json() == []


def test_transcript_detail_returns_content_and_evidence(tmp_path, monkeypatch):
    _fresh_db(tmp_path, monkeypatch)

    result = {
        "privacy_leak": {"flag": True, "probability": 0.9},
        "illegal_request": {"category": "none", "probability": 0.1},
        "usage_quality": {"label": "good", "notes": "Clear prompts"},
        "_classifier_used": "test",
    }
    saved = db_module.save_transcript(
        "detail.txt",
        "User: hello\nAI: hi",
        result,
        entries=[
            {"role": "User", "content": "hello"},
            {"role": "AI", "content": "hi"},
        ],
        organisation_id=ensure_test_org(),
    )

    client = TestClient(app)
    response = client.get(f"/api/transcripts/{saved['id']}")

    assert response.status_code == 200
    transcript = response.json()
    assert transcript["content"] == "User: hello\nAI: hi"
    assert transcript["raw_result"]["privacy_leak"]["probability"] == 0.9
    assert len(transcript["parsed_entries"]) == 2


def test_transcript_detail_returns_404_for_unknown_id(tmp_path, monkeypatch):
    _fresh_db(tmp_path, monkeypatch)

    client = TestClient(app)
    response = client.get("/api/transcripts/99999")

    assert response.status_code == 404


def test_incidents_feed_handles_empty_database(tmp_path, monkeypatch):
    _fresh_db(tmp_path, monkeypatch)

    client = TestClient(app)
    response = client.get("/api/incidents")

    assert response.status_code == 200
    assert response.json() == []
