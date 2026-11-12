import datetime
import typing

import pytest
from fastapi.testclient import TestClient

from app import db as db_module
from app import main as main_module
from app import retention, parsers, usage_metrics
from app.main import app
from conftest import ensure_test_org

UTC = datetime.timezone.utc
# Relative to the real clock: the API purge endpoint uses the current time.
NOW = datetime.datetime.now(UTC).replace(microsecond=0)

FAKE_RESULT = {
    "privacy_leak": {"flag": True, "probability": 0.97},
    "illegal_request": {"category": "none", "probability": 0.02},
    "usage_quality": {"label": "weak", "notes": "quotes the conversation"},
    "_classifier_used": "fake",
}


@pytest.fixture
def fresh_db(tmp_path, monkeypatch):
    monkeypatch.setattr(db_module, "DB_PATH", str(tmp_path / "test.db"))
    monkeypatch.setattr(retention, "DEFAULT_PRESET", "1_month")
    monkeypatch.setattr(retention, "FINDINGS_RETENTION_DAYS", 365)
    db_module.init_db()


def _add_user(email, preset=None):
    org_id = ensure_test_org()
    conn = db_module.get_conn()
    cur = conn.execute(
        "INSERT INTO users (email, created_at, retention_preset) VALUES (?, ?, ?)",
        (email, NOW.isoformat(), preset),
    )
    conn.execute(
        "INSERT INTO organisation_memberships (user_id, organisation_id, role)"
        " VALUES (?, ?, 'manager')",
        (cur.lastrowid, org_id),
    )
    conn.commit()
    conn.close()
    return cur.lastrowid


def _add_transcript(days_old, user_id=None):
    entries = [{"role": "User", "content": "my card is 4111"}, {"role": "AI", "content": "ok"}]
    record = db_module.save_transcript(
        filename=f"t{days_old}.txt",
        content="User: my card is 4111\nAI: ok",
        result=FAKE_RESULT,
        entries=entries,
        uploaded_by_user_id=user_id,
        usage_metrics=usage_metrics.calculate_usage_metrics(entries),
        organisation_id=ensure_test_org(),
    )
    uploaded = (NOW - datetime.timedelta(days=days_old)).isoformat()
    conn = db_module.get_conn()
    conn.execute("UPDATE transcripts SET uploaded_at = ? WHERE id = ?", (uploaded, record["id"]))
    conn.commit()
    conn.close()
    return record["id"]


def _row(transcript_id):
    conn = db_module.get_conn()
    row = conn.execute(
        "SELECT content, raw_result, content_purged_at, usage_metrics, "
        "privacy_leak_flag, usage_quality_label FROM transcripts WHERE id = ?",
        (transcript_id,),
    ).fetchone()
    entries = conn.execute(
        "SELECT COUNT(*) FROM parsed_entries WHERE transcript_id = ?", (transcript_id,)
    ).fetchone()[0]
    conn.close()
    return row, entries


# --- policy maths ----------------------------------------------------------

def test_default_preset_is_one_month(fresh_db):
    assert retention.effective_preset(None) == "1_month"
    assert retention.effective_preset("bogus") == "1_month"
    assert retention.content_retention_days(None) == 30


def test_user_preset_overrides_default():
    assert retention.content_retention_days("1_week") == 7
    assert retention.content_retention_days("1_year") == 365


def test_record_never_deleted_before_content(monkeypatch):
    monkeypatch.setattr(retention, "FINDINGS_RETENTION_DAYS", 100)
    assert retention.record_retention_days("1_year") == 365
    assert retention.record_retention_days("1_week") == 100


def test_expiry_dates():
    dates = retention.expiry_dates("2026-01-01T00:00:00+00:00", "1_week")
    assert dates["content_expires_at"].startswith("2026-01-08")
    assert retention.expiry_dates(None, "1_week") == {
        "content_expires_at": None, "record_expires_at": None,
    }


def test_api_preset_choices_match_policy():
    hint = typing.get_type_hints(main_module.RetentionUpdate)["preset"]
    literal = next(arg for arg in typing.get_args(hint) if arg is not type(None))
    assert set(typing.get_args(literal)) == set(retention.PRESETS)


# --- purge -----------------------------------------------------------------

def test_purge_removes_content_but_keeps_findings(fresh_db):
    old = _add_transcript(days_old=31)
    recent = _add_transcript(days_old=29)

    assert db_module.purge_expired(NOW) == {"content_purged": 1, "records_deleted": 0}

    (content, raw, purged_at, metrics, flag, label), entries = _row(old)
    assert content is None and raw is None and entries == 0
    assert purged_at == NOW.isoformat()
    assert metrics is not None and flag == 1 and label == "weak"

    (content, *_), entries = _row(recent)
    assert content is not None and entries == 2


def test_purge_uses_each_users_preset(fresh_db):
    weekly = _add_user("a@example.com", "1_week")
    yearly = _add_user("b@example.com", "1_year")
    weekly_t = _add_transcript(days_old=8, user_id=weekly)
    yearly_t = _add_transcript(days_old=200, user_id=yearly)
    default_t = _add_transcript(days_old=8)

    db_module.purge_expired(NOW)

    assert _row(weekly_t)[0][0] is None
    assert _row(yearly_t)[0][0] is not None
    assert _row(default_t)[0][0] is not None


def test_purge_deletes_records_after_findings_period(fresh_db):
    expired = _add_transcript(days_old=366)
    kept = _add_transcript(days_old=300)

    result = db_module.purge_expired(NOW)

    assert result == {"content_purged": 1, "records_deleted": 1}
    assert db_module.get_transcript(expired) is None
    assert db_module.get_transcript(kept) is not None


def test_purge_is_idempotent(fresh_db):
    _add_transcript(days_old=40)
    db_module.purge_expired(NOW)
    assert db_module.purge_expired(NOW) == {"content_purged": 0, "records_deleted": 0}


def test_purge_keeps_transcripts_with_unknown_upload_date(fresh_db):
    transcript_id = _add_transcript(days_old=400)
    conn = db_module.get_conn()
    conn.execute("UPDATE transcripts SET uploaded_at = NULL WHERE id = ?", (transcript_id,))
    conn.commit()
    conn.close()

    assert db_module.purge_expired(NOW) == {"content_purged": 0, "records_deleted": 0}


def test_startup_backfill_does_not_wipe_purged_metrics(fresh_db):
    transcript_id = _add_transcript(days_old=40)
    db_module.purge_expired(NOW)
    before = _row(transcript_id)[0][3]

    db_module.backfill_usage_metrics(
        usage_metrics.calculate_usage_metrics, parsers.parse_transcript_entries
    )

    assert _row(transcript_id)[0][3] == before


# --- API -------------------------------------------------------------------

@pytest.fixture
def client(fresh_db):
    return TestClient(app)


def test_retention_policy_endpoint(client):
    body = client.get("/api/retention").json()
    assert [p["id"] for p in body["presets"]] == ["1_week", "1_month", "1_year"]
    assert body["default_preset"] == "1_month"
    assert body["findings_retention_days"] == 365


def test_transcript_detail_shows_retention(client):
    user = _add_user("c@example.com", "1_week")
    transcript_id = _add_transcript(days_old=2, user_id=user)

    body = client.get(f"/api/transcripts/{transcript_id}").json()

    assert body["retention_preset"] == "1_week"
    assert body["content_purged_at"] is None
    expected = (NOW - datetime.timedelta(days=2) + datetime.timedelta(days=7)).isoformat()
    assert body["content_expires_at"] == expected


def test_purge_endpoint_and_purged_detail(client):
    transcript_id = _add_transcript(days_old=36)

    result = client.post("/api/retention/purge").json()
    assert result["content_purged"] == 1

    body = client.get(f"/api/transcripts/{transcript_id}").json()
    assert body["content"] is None and body["parsed_entries"] == []
    assert body["content_purged_at"] is not None
    assert body["privacy_leak_flag"] == 1


def test_delete_transcript(client):
    transcript_id = _add_transcript(days_old=1)

    assert client.delete(f"/api/transcripts/{transcript_id}").status_code == 204
    assert client.get(f"/api/transcripts/{transcript_id}").status_code == 404
    assert _row(transcript_id)[1] == 0  # parsed entries cascade
    assert client.delete(f"/api/transcripts/{transcript_id}").status_code == 404


def test_set_user_retention(client):
    user = _add_user("d@example.com")

    body = client.put(f"/api/users/{user}/retention", json={"preset": "1_year"}).json()
    assert body["retention_preset"] == "1_year"
    assert body["effective_retention_preset"] == "1_year"

    reset = client.put(f"/api/users/{user}/retention", json={"preset": None}).json()
    assert reset["retention_preset"] is None
    assert reset["effective_retention_preset"] == "1_month"


def test_set_user_retention_rejects_bad_input(client):
    user = _add_user("e@example.com")
    assert client.put(f"/api/users/{user}/retention", json={"preset": "2_days"}).status_code == 422
    assert client.put("/api/users/9999/retention", json={"preset": "1_week"}).status_code == 404
