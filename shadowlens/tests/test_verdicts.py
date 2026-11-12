"""Issue #69: review verdicts (Confirmed incident / False alarm)."""
import datetime

import pytest
from fastapi.testclient import TestClient

from app import auth
from app import db
from app.main import app

pytestmark = pytest.mark.real_auth

PASSWORD = "a long enough password"


def result(privacy=0.05, category="none", illegal=0.02):
    return {
        "privacy_leak": {"flag": privacy >= 0.6, "probability": privacy},
        "illegal_request": {"category": category, "probability": illegal},
        "usage_quality": {"label": "weak", "notes": "n/a"},
        "_classifier_used": "fake",
    }


def _exec(sql, *params):
    conn = db.get_conn()
    conn.execute(sql, params)
    conn.commit()
    conn.close()


def _count(sql):
    conn = db.get_conn()
    value = conn.execute(sql).fetchone()[0]
    conn.close()
    return value


def _backdate(transcript_id, days):
    when = (datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(days=days)).isoformat()
    _exec("UPDATE transcripts SET uploaded_at = ? WHERE id = ?", when, transcript_id)


def _user(email, name):
    return db.upsert_user_with_password(email, name, auth.hash_password(PASSWORD))


@pytest.fixture
def world(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "DB_PATH", str(tmp_path / "test.db"))
    monkeypatch.setattr(auth, "_SCRYPT_N", 2**10)
    db.init_db()
    auth._failed_logins.clear()
    admin = _user("admin@acme.test", "Admin")
    org = db.create_organisation("Acme", admin)["id"]
    save = lambda name, r: db.save_transcript(
        name, "User: my card is 4111\nAI: noted", r,
        entries=[{"role": "User", "content": "my card is 4111"}],
        organisation_id=org, uploaded_by_user_id=admin,
    )["id"]
    return {
        "admin": admin, "org": org,
        "t1": save("privacy.txt", result(privacy=0.97)),
        "t2": save("plain.txt", result()),
        "save": save,
    }


# --- storage ---------------------------------------------------------------

def test_set_verdict_and_current_is_latest(world):
    db.set_verdict(world["t1"], "false_alarm", None, world["admin"])
    db.set_verdict(world["t1"], "confirmed", "card number pasted", world["admin"])
    current = db.get_transcript(world["t1"])["verdict"]
    assert current["verdict"] == "confirmed" and current["note"] == "card number pasted"
    assert current["decided_by_name"] == "Admin" and current["decided_at"]
    assert [v["verdict"] for v in db.verdict_history(world["t1"])] == ["confirmed", "false_alarm"]


def test_lists_carry_verdict_and_uploader(world):
    db.set_verdict(world["t1"], "confirmed", None, world["admin"])
    rows = {r["id"]: r for r in db.list_transcripts()}
    assert rows[world["t1"]]["verdict"]["verdict"] == "confirmed"
    assert rows[world["t2"]]["verdict"] is None
    assert rows[world["t1"]]["uploaded_by_name"] == "Admin"
    assert rows[world["t1"]]["uploaded_by_user_id"] == world["admin"]
    incident = {r["id"]: r for r in db.list_incidents()}[world["t1"]]
    assert incident["verdict"]["verdict"] == "confirmed" and incident["uploaded_by_name"] == "Admin"


def test_deleting_transcript_or_organisation_deletes_verdicts(world):
    db.set_verdict(world["t1"], "confirmed", None, world["admin"])
    db.delete_transcript(world["t1"])
    db.set_verdict(world["t2"], "confirmed", None, world["admin"])
    db.delete_organisation(world["org"])
    assert _count("SELECT COUNT(*) FROM transcript_verdicts") == 0


def test_deleted_author_keeps_history(world):
    db.set_verdict(world["t1"], "confirmed", None, world["admin"])
    _exec("DELETE FROM sessions WHERE user_id = ?", world["admin"])
    _exec("DELETE FROM organisation_memberships WHERE user_id = ?", world["admin"])
    _exec("DELETE FROM users WHERE id = ?", world["admin"])
    verdict = db.get_transcript(world["t1"])["verdict"]
    assert verdict["verdict"] == "confirmed" and verdict["decided_by_name"] is None


def test_content_purge_keeps_verdicts(world):
    db.set_verdict(world["t1"], "confirmed", None, world["admin"])
    _backdate(world["t1"], days=40)  # past the 1-month default, before 365 days
    assert db.purge_expired()["content_purged"] == 1
    assert db.get_transcript(world["t1"])["verdict"]["verdict"] == "confirmed"
