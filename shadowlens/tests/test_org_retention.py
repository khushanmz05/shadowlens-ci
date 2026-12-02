"""Issue #58: retention policy per organisation."""
import datetime

import pytest
from fastapi.testclient import TestClient

from app import api_keys, auth, retention
from app import db as db_module
from app.main import app

pytestmark = pytest.mark.real_auth

UTC = datetime.timezone.utc
NOW = datetime.datetime.now(UTC).replace(microsecond=0)
PASSWORD = "a long enough password"
RESULT = {
    "privacy_leak": {"flag": False, "probability": 0.05},
    "illegal_request": {"category": "none", "probability": 0.02},
    "usage_quality": {"label": "good", "notes": ""},
    "_classifier_used": "fake",
}


def _user(email, preset=None):
    user_id = db_module.upsert_user_with_password(email, email.split("@")[0], auth.hash_password(PASSWORD))
    if preset:
        db_module.set_user_retention(user_id, preset)
    return user_id


def _member(user_id, organisation_id, role="manager"):
    conn = db_module.get_conn()
    conn.execute("INSERT INTO organisation_memberships VALUES (?, ?, ?)", (user_id, organisation_id, role))
    conn.commit()
    conn.close()


def signed_in(email):
    client = TestClient(app)
    assert client.post("/api/auth/login", json={"email": email, "password": PASSWORD}).status_code == 200
    return client


def transcript(organisation_id, days_old, user_id=None):
    record = db_module.save_transcript(
        f"t{days_old}.txt", "User: hello\nAI: hi", RESULT,
        entries=[{"role": "User", "content": "hello"}, {"role": "AI", "content": "hi"}],
        organisation_id=organisation_id, uploaded_by_user_id=user_id,
    )
    conn = db_module.get_conn()
    conn.execute("UPDATE transcripts SET uploaded_at = ? WHERE id = ?",
                 ((NOW - datetime.timedelta(days=days_old)).isoformat(), record["id"]))
    conn.commit()
    conn.close()
    return record["id"]


def purged(transcript_id):
    conn = db_module.get_conn()
    row = conn.execute("SELECT content_purged_at FROM transcripts WHERE id = ?", (transcript_id,)).fetchone()
    conn.close()
    return None if row is None else row[0] is not None


def exists(transcript_id):
    return db_module.get_transcript(transcript_id) is not None


@pytest.fixture
def world(tmp_path, monkeypatch):
    monkeypatch.setattr(db_module, "DB_PATH", str(tmp_path / "test.db"))
    monkeypatch.setattr(auth, "_SCRYPT_N", 2**10)
    monkeypatch.setattr(retention, "DEFAULT_PRESET", "1_month")
    monkeypatch.setattr(retention, "FINDINGS_RETENTION_DAYS", 365)
    monkeypatch.setattr(retention, "ORG_MIN_DAYS", 7)
    monkeypatch.setattr(retention, "ORG_MAX_DAYS", 365)
    db_module.init_db()
    auth._failed_logins.clear()
    api_keys.reset_rate_limits()
    admin = _user("admin@acme.test")
    acme = db_module.create_organisation("Acme", admin)["id"]
    manager = _user("manager@acme.test")
    _member(manager, acme)
    other_admin = _user("admin@globex.test")
    globex = db_module.create_organisation("Globex", other_admin)["id"]
    return {"acme": acme, "globex": globex, "admin": signed_in("admin@acme.test"), "admin_id": admin,
            "manager": signed_in("manager@acme.test"), "globex_admin": signed_in("admin@globex.test")}


def url(world, organisation="acme", tail=""):
    return f"/api/organisations/{world[organisation]}/retention{tail}"


def set_days(world, days, client=None):
    return (client or world["admin"]).put(url(world), json={"retention_days": days})


# --- the effective period ---------------------------------------------------------

@pytest.mark.parametrize("user_preset, org_days, expected", [
    (None, None, (30, "default")),
    (None, 7, (7, "organisation")),
    (None, 90, (90, "organisation")),
    ("1_week", None, (7, "user")),
    ("1_year", None, (365, "user")),
    ("1_week", 90, (7, "user")),          # the shorter one wins
    ("1_year", 90, (90, "organisation")),  # a preset cannot keep data longer than the organisation allows
    ("1_month", 30, (30, "organisation")),
])
def test_the_shorter_of_user_preset_and_organisation_setting_applies(world, user_preset, org_days, expected):
    assert retention.effective_period(user_preset, org_days) == expected


# --- the purge -----------------------------------------------------------------------

def test_each_organisation_purges_by_its_own_setting(world):
    assert set_days(world, 7).status_code == 200
    acme_old = transcript(world["acme"], 10)
    acme_new = transcript(world["acme"], 3)
    globex_old = transcript(world["globex"], 10)    # Globex: system default, 30 days
    globex_older = transcript(world["globex"], 40)
    result = db_module.purge_expired(NOW)
    assert result == {"content_purged": 2, "records_deleted": 0}
    assert purged(acme_old) and not purged(acme_new)
    assert not purged(globex_old) and purged(globex_older)


def test_a_user_preset_only_shortens_the_organisation_period(world):
    set_days(world, 90)
    short = _user("short@acme.test", "1_week")
    long = _user("long@acme.test", "1_year")
    _member(short, world["acme"])
    _member(long, world["acme"])
    short_old = transcript(world["acme"], 10, short)
    long_old = transcript(world["acme"], 100, long)
    long_recent = transcript(world["acme"], 60, long)
    db_module.purge_expired(NOW)
    assert purged(short_old) and purged(long_old) and not purged(long_recent)


def test_records_are_still_deleted_after_the_findings_period(world):
    set_days(world, 365)
    old = transcript(world["acme"], 400)
    db_module.purge_expired(NOW)
    assert not exists(old)


def test_the_transcript_shows_its_period_and_where_it_comes_from(world):
    t = transcript(world["acme"], 1)
    record = db_module.get_transcript(t)
    assert (record["retention_days"], record["retention_source"]) == (30, "default")
    set_days(world, 14)
    record = db_module.get_transcript(t)
    assert (record["retention_days"], record["retention_source"]) == (14, "organisation")
    uploaded = datetime.datetime.fromisoformat(record["uploaded_at"])
    assert datetime.datetime.fromisoformat(record["content_expires_at"]) == uploaded + datetime.timedelta(days=14)


# --- reading and changing the policy ----------------------------------------------------

def test_any_member_reads_the_policy(world):
    body = world["manager"].get(url(world)).json()
    assert body["retention_days"] is None
    assert body["effective_days"] == 30 and body["source"] == "default"
    assert body["default_days"] == 30
    assert body["min_days"] == 7 and body["max_days"] == 365
    assert body["findings_retention_days"] == 365
    assert [c["days"] for c in body["choices"]] == [7, 14, 30, 90, 180, 365]
    assert body["can_change"] is False
    assert world["admin"].get(url(world)).json()["can_change"] is True


def test_only_admins_change_it(world):
    assert set_days(world, 7, world["manager"]).status_code == 403
    assert world["globex_admin"].put(url(world), json={"retention_days": 7}).status_code == 404
    assert world["globex_admin"].get(url(world)).status_code == 404
    assert TestClient(app).get(url(world)).status_code == 401
    assert world["admin"].get(url(world)).json()["retention_days"] is None


def test_api_keys_cannot_read_or_change_it(world):
    created = world["admin"].post(f"/api/organisations/{world['acme']}/api-keys",
                                  json={"name": "k", "scopes": ["transcripts:read", "transcripts:write"]}).json()
    keyed = TestClient(app, headers={"Authorization": f"Bearer {created['key']}"})
    assert keyed.get(url(world)).status_code == 403
    assert keyed.put(url(world), json={"retention_days": 7}).status_code == 403


@pytest.mark.parametrize("value", [6, 366, 0, -1, 30.5, "30", True])
def test_values_outside_the_allowed_range_are_refused(world, value):
    response = set_days(world, value)
    assert response.status_code == 422, response.text
    assert world["admin"].get(url(world)).json()["retention_days"] is None


def test_any_whole_number_in_range_and_null_resets(world):
    assert set_days(world, 45).json()["retention_days"] == 45
    body = set_days(world, None).json()
    assert body["retention_days"] is None and body["source"] == "default"


def test_the_platform_bounds_come_from_the_environment(monkeypatch):
    monkeypatch.setenv("SHADOWLENS_ORG_RETENTION_MIN_DAYS", "14")
    monkeypatch.setenv("SHADOWLENS_ORG_RETENTION_MAX_DAYS", "90")
    assert retention.org_bounds_from_env() == (14, 90)
    monkeypatch.setenv("SHADOWLENS_ORG_RETENTION_MIN_DAYS", "100")   # min above max: fall back
    assert retention.org_bounds_from_env() == (7, 365)
    monkeypatch.setenv("SHADOWLENS_ORG_RETENTION_MIN_DAYS", "nope")
    monkeypatch.delenv("SHADOWLENS_ORG_RETENTION_MAX_DAYS")
    assert retention.org_bounds_from_env() == (7, 365)


def test_choices_respect_the_platform_bounds(world, monkeypatch):
    monkeypatch.setattr(retention, "ORG_MIN_DAYS", 14)
    monkeypatch.setattr(retention, "ORG_MAX_DAYS", 90)
    assert [c["days"] for c in world["admin"].get(url(world)).json()["choices"]] == [14, 30, 90]


# --- preview and history ------------------------------------------------------------------

def test_the_preview_counts_what_a_shorter_period_would_delete(world):
    for days_old in (3, 10, 20, 40):
        transcript(world["acme"], days_old)
    transcript(world["globex"], 20)
    already = transcript(world["acme"], 50)
    db_module.purge_expired(NOW)           # the 40- and 50-day-old ones go now (30-day default)
    assert purged(already)
    preview = world["admin"].get(url(world, tail="/preview?days=7")).json()
    assert preview == {"days": 7, "conversations_to_delete": 2}
    assert world["admin"].get(url(world, tail="/preview?days=90")).json()["conversations_to_delete"] == 0
    assert world["manager"].get(url(world, tail="/preview?days=7")).status_code == 403
    assert world["admin"].get(url(world, tail="/preview?days=3")).status_code == 422


def test_changes_are_recorded_newest_first(world):
    set_days(world, 90)
    set_days(world, 90)                    # no change: not recorded
    set_days(world, 7)
    set_days(world, None)
    history = world["manager"].get(url(world)).json()["history"]
    assert [(h["old_days"], h["new_days"]) for h in history] == [(7, None), (90, 7), (None, 90)]
    assert all(h["changed_by_name"] == "admin" and h["changed_at"] for h in history)


def test_history_survives_the_admin_leaving_and_goes_with_the_organisation(world):
    set_days(world, 7)
    conn = db_module.get_conn()
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("DELETE FROM users WHERE id = ?", (world["admin_id"],))
    conn.commit()
    conn.close()
    assert [h["changed_by_name"] for h in db_module.retention_history(world["acme"])] == [None]
    db_module.delete_organisation(world["acme"])
    assert db_module.retention_history(world["acme"]) == []


# --- the schedule ------------------------------------------------------------------------------

def test_the_next_purge_follows_the_last_scheduled_run(world, monkeypatch):
    monkeypatch.setattr(retention, "PURGE_INTERVAL_HOURS", 24)
    body = world["manager"].get(url(world)).json()
    assert body["last_purge_at"] is None and body["next_purge_at"] is None
    db_module.record_scheduled_purge(NOW)
    body = world["manager"].get(url(world)).json()
    assert datetime.datetime.fromisoformat(body["last_purge_at"]) == NOW
    assert datetime.datetime.fromisoformat(body["next_purge_at"]) == NOW + datetime.timedelta(hours=24)


# --- after the review ----------------------------------------------------------------------

def test_the_preview_counts_presets_longer_than_a_first_period(world):
    # No organisation period yet: a 1-year preset keeps 100-day-old text.
    long = _user("long@acme.test", "1_year")
    _member(long, world["acme"])
    transcript(world["acme"], 100, long)
    assert world["admin"].get(url(world, tail="/preview?days=90")).json()["conversations_to_delete"] == 1


def test_the_preview_of_the_system_default_leaves_presets_uncapped(world, monkeypatch):
    set_days(world, 90)
    long = _user("long@acme.test", "1_year")
    _member(long, world["acme"])
    transcript(world["acme"], 60, long)        # kept by the preset once the organisation has none
    transcript(world["acme"], 40)              # no preset: 30-day default removes it
    body = world["admin"].get(url(world, tail="/preview")).json()
    assert body == {"days": None, "conversations_to_delete": 1}
    # The default is always allowed, even outside the organisation bounds.
    monkeypatch.setattr(retention, "ORG_MIN_DAYS", 60)
    assert world["admin"].get(url(world, tail="/preview")).status_code == 200
    assert set_days(world, None).status_code == 200


def test_the_preview_counts_as_of_the_next_scheduled_purge(world, monkeypatch):
    monkeypatch.setattr(retention, "PURGE_INTERVAL_HOURS", 24)
    db_module.record_scheduled_purge(NOW)      # next purge in 24 hours
    transcript(world["acme"], 6.5)             # past 7 days by then
    assert world["admin"].get(url(world, tail="/preview?days=7")).json()["conversations_to_delete"] == 1


def test_history_entries_have_ids(world):
    set_days(world, 7)
    set_days(world, 14)
    ids = [h["id"] for h in world["admin"].get(url(world)).json()["history"]]
    assert len(set(ids)) == 2
