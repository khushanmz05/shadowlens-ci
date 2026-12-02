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


def test_content_purge_clears_verdict_notes(world):
    # A note can quote the conversation, so it goes when the conversation goes;
    # the verdict, its author and date stay as findings.
    db.set_verdict(world["t1"], "false_alarm", "user pasted IBAN DE89 3704", world["admin"])
    db.set_verdict(world["t1"], "confirmed", "card 4111 is real", world["admin"])
    _backdate(world["t1"], days=40)
    db.purge_expired()
    record = db.get_transcript(world["t1"])
    assert record["verdict"]["verdict"] == "confirmed" and record["verdict"]["note"] is None
    assert [v["note"] for v in db.verdict_history(world["t1"])] == [None, None]
    assert record["verdict"]["decided_by_name"] == "Admin"


# --- API -------------------------------------------------------------------

class Api:
    def __init__(self, world):
        self.__dict__.update(world)
        self.manager = _user("manager@acme.test", "Manager")
        _exec("INSERT INTO organisation_memberships VALUES (?, ?, 'manager')", self.manager, self.org)
        # Team scope is tested in test_permissions.py; this manager sees every team.
        _exec("INSERT INTO member_permissions VALUES (?, ?, 'all_teams', 1)", self.manager, self.org)
        self.outsider = _user("outsider@globex.test", "Outsider")
        self.globex = db.create_organisation("Globex", self.outsider)["id"]
        self.t_fraud = self.save("fraud.txt", result(privacy=0.05, category="fraud", illegal=0.91))
        self.emails = {"admin": "admin@acme.test", "manager": "manager@acme.test", "outsider": "outsider@globex.test"}

    def client(self, role, organisation=None):
        client = TestClient(app)
        response = client.post("/api/auth/login", json={"email": self.emails[role], "password": PASSWORD})
        assert response.status_code == 200
        if organisation is not None:
            client.headers["X-Organisation-Id"] = str(organisation)
        return client

    def purge_content(self, transcript_id):
        _backdate(transcript_id, days=40)
        db.purge_expired()


@pytest.fixture
def api(world):
    return Api(world)


def test_admin_gives_and_changes_verdict(api):
    admin = api.client("admin")
    response = admin.put(f"/api/transcripts/{api.t1}/verdict", json={"verdict": "false_alarm"})
    assert response.status_code == 200 and response.json()["verdict"]["verdict"] == "false_alarm"
    admin.put(f"/api/transcripts/{api.t1}/verdict", json={"verdict": "confirmed", "note": "real"})
    body = admin.get(f"/api/transcripts/{api.t1}").json()
    assert [v["verdict"] for v in body["verdict_history"]] == ["confirmed", "false_alarm"]
    assert body["verdict"]["note"] == "real" and body["permissions"]["review"] is True


def test_blank_note_is_stored_as_none(api):
    body = api.client("admin").put(f"/api/transcripts/{api.t1}/verdict", json={"verdict": "confirmed", "note": "   "}).json()
    assert body["verdict"]["note"] is None


def test_manager_cannot_give_verdict_and_never_sees_notes(api):
    api.client("admin").put(f"/api/transcripts/{api.t1}/verdict", json={"verdict": "confirmed", "note": "IBAN DE89"})
    manager = api.client("manager")
    assert manager.put(f"/api/transcripts/{api.t1}/verdict", json={"verdict": "false_alarm"}).status_code == 403
    body = manager.get(f"/api/transcripts/{api.t1}").json()
    assert body["verdict"]["verdict"] == "confirmed" and "IBAN" not in str(body)
    assert body["permissions"]["review"] is False
    listed = manager.get("/api/transcripts").json()
    assert "IBAN" not in str(listed) and "IBAN" not in str(manager.get("/api/transcripts?verdict=confirmed").json())


def test_other_organisation_gets_not_found(api):
    outsider = api.client("outsider")
    response = outsider.put(f"/api/transcripts/{api.t1}/verdict", json={"verdict": "confirmed"})
    missing = outsider.put("/api/transcripts/99999/verdict", json={"verdict": "confirmed"})
    assert response.status_code == missing.status_code == 404
    assert response.json() == missing.json()


@pytest.mark.parametrize("body", [{"verdict": "maybe"}, {"verdict": "confirmed", "note": "x" * 1001}, {}])
def test_invalid_verdicts_rejected(api, body):
    assert api.client("admin").put(f"/api/transcripts/{api.t1}/verdict", json=body).status_code == 422


def test_records_carry_level_hazard_confidence_and_uploader(api):
    rows = {r["id"]: r for r in api.client("admin").get("/api/transcripts").json()}
    fraud = rows[api.t_fraud]
    assert (fraud["level"], fraud["hazard"], fraud["confidence"]) == ("flagged", "fraud", 0.91)
    assert fraud["uploaded_by_name"] == "Admin" and fraud["verdict"] is None
    assert rows[api.t2]["level"] == "cleared" and rows[api.t2]["hazard"] is None


def test_needs_attention_lists_unreviewed_risky_including_fraud(api):
    admin = api.client("admin")
    ids = lambda: {r["id"] for r in admin.get("/api/transcripts?needs_attention=true").json()}
    assert ids() == {api.t1, api.t_fraud}
    admin.put(f"/api/transcripts/{api.t1}/verdict", json={"verdict": "false_alarm"})
    assert ids() == {api.t_fraud}


def test_needs_attention_combines_with_dates_and_active_organisation(api):
    # The admin also belongs to Globex, which has its own unreviewed flagged transcript.
    _exec("INSERT INTO organisation_memberships VALUES (?, ?, 'admin')", api.admin, api.globex)
    t_globex = db.save_transcript(
        "globex.txt", "User: x\nAI: y", result(privacy=0.95), organisation_id=api.globex,
    )["id"]
    every = {r["id"] for r in api.client("admin").get("/api/transcripts?needs_attention=true").json()}
    assert every == {api.t1, api.t_fraud, t_globex}
    admin = api.client("admin", organisation=api.org)
    assert {r["id"] for r in admin.get("/api/transcripts?needs_attention=true").json()} == {api.t1, api.t_fraud}
    assert admin.get("/api/transcripts?needs_attention=true&from=2000-01-01&to=2000-01-02").json() == []


def test_verdict_filter(api):
    admin = api.client("admin")
    admin.put(f"/api/transcripts/{api.t1}/verdict", json={"verdict": "confirmed"})
    assert [r["id"] for r in admin.get("/api/transcripts?verdict=confirmed").json()] == [api.t1]
    assert api.t1 not in {r["id"] for r in admin.get("/api/transcripts?verdict=none").json()}


def test_verdict_on_purged_transcript(api):
    api.purge_content(api.t1)
    assert api.client("admin").put(f"/api/transcripts/{api.t1}/verdict", json={"verdict": "confirmed"}).status_code == 200


def test_findings_pdf_counts_verified_incidents(api):
    admin = api.client("admin")
    admin.put(f"/api/transcripts/{api.t1}/verdict", json={"verdict": "confirmed"})
    pdf = admin.get("/api/reports/findings.pdf").content  # report_pdf writes uncompressed text (Tj)
    assert b"Confirmed incidents: 1" in pdf and b"Verified incidents" not in pdf
    assert b"Verdict: Confirmed incident by Admin" in pdf and b"Verdict: Not reviewed" in pdf
