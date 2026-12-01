"""Issue #60: organisation API keys."""
import datetime
import logging
import sqlite3

import pytest
from fastapi.testclient import TestClient

from app import api_keys, auth
from app import classify as classify_module
from app import db as db_module
from app.main import app

pytestmark = pytest.mark.real_auth

PASSWORD = "a long enough password"
FAKE_RESULT = {
    "privacy_leak": {"flag": True, "probability": 0.9},
    "illegal_request": {"category": "none", "probability": 0.02},
    "usage_quality": {"label": "adequate", "notes": ""},
    "_classifier_used": "fake",
}
CONVERSATION = "User: my card number is 4111 1111 1111 1111\nAI: Please do not share that."
ALL_SCOPES = ["transcripts:read", "transcripts:write"]


def _user(email):
    return db_module.upsert_user_with_password(email, email.split("@")[0], auth.hash_password(PASSWORD))


def signed_in(email):
    client = TestClient(app)
    assert client.post("/api/auth/login", json={"email": email, "password": PASSWORD}).status_code == 200
    return client


def with_key(key):
    return TestClient(app, headers={"Authorization": f"Bearer {key}"})


@pytest.fixture
def world(tmp_path, monkeypatch):
    monkeypatch.setattr(db_module, "DB_PATH", str(tmp_path / "test.db"))
    monkeypatch.setattr(auth, "_SCRYPT_N", 2**10)
    db_module.init_db()
    auth._failed_logins.clear()
    api_keys.reset_rate_limits()
    classified = []
    monkeypatch.setattr(classify_module, "classify_transcript", lambda text: (classified.append(text), FAKE_RESULT)[1])

    admin = _user("admin@acme.test")
    acme = db_module.create_organisation("Acme", admin)["id"]
    manager = _user("manager@acme.test")
    conn = db_module.get_conn()
    conn.execute("INSERT INTO organisation_memberships VALUES (?, ?, 'manager')", (manager, acme))
    conn.commit()
    conn.close()
    outsider = _user("admin@globex.test")
    globex = db_module.create_organisation("Globex", outsider)["id"]

    acme_transcript = db_module.save_transcript("acme.txt", CONVERSATION, FAKE_RESULT, organisation_id=acme)["id"]
    globex_transcript = db_module.save_transcript("globex.txt", CONVERSATION, FAKE_RESULT, organisation_id=globex)["id"]
    return {
        "acme": acme, "globex": globex, "admin": signed_in("admin@acme.test"),
        "acme_transcript": acme_transcript, "globex_transcript": globex_transcript, "classified": classified,
    }


def create_key(world, scopes=ALL_SCOPES, organisation="acme", client=None, **extra):
    client = client or world["admin"]
    response = client.post(
        f"/api/organisations/{world[organisation]}/api-keys",
        json={"name": "Collector", "scopes": scopes, **extra},
    )
    assert response.status_code == 201, response.text
    return response.json()


def upload(client, name="chat.txt", body=b"User: hello\nAI: hi there"):
    return client.post("/api/transcripts", files={"file": (name, body, "text/plain")})


def _set_key_column(key_id, column, value):
    conn = db_module.get_conn()
    conn.execute(f"UPDATE api_keys SET {column} = ? WHERE id = ?", (value, key_id))
    conn.commit()
    conn.close()


def _past():
    return (datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(minutes=1)).isoformat()


# --- creating and storing keys ---------------------------------------------

def test_a_key_is_returned_once_with_a_visible_prefix(world):
    created = create_key(world)
    key = created["key"]
    assert key.startswith("sl_live_") and len(key) > 40
    assert created["prefix"] == key[:14]
    assert created["scopes"] == ALL_SCOPES
    assert created["created_by_name"] == "admin"
    listed = world["admin"].get(f"/api/organisations/{world['acme']}/api-keys").json()
    assert [k["id"] for k in listed] == [created["id"]]
    assert "key" not in listed[0] and "key_hash" not in listed[0]


def test_the_plain_key_is_never_stored(world, tmp_path):
    key = create_key(world)["key"]
    with_key(key).get("/api/transcripts")
    dump = "\n".join(sqlite3.connect(db_module.DB_PATH).iterdump())
    assert key not in dump
    assert key[14:] not in dump


def test_the_plain_key_is_never_logged(world, caplog):
    caplog.set_level(logging.DEBUG)
    key = create_key(world)["key"]
    client = with_key(key)
    client.get("/api/transcripts")
    upload(client)
    with_key(key + "x").get("/api/transcripts")
    assert key not in caplog.text
    assert key[14:] not in caplog.text


@pytest.mark.parametrize("body, message", [
    ({"name": "  ", "scopes": ALL_SCOPES}, "name"),
    ({"name": "x" * 61, "scopes": ALL_SCOPES}, "name"),
    ({"name": "Collector", "scopes": []}, "scope"),
    ({"name": "Collector", "scopes": ["members:manage"]}, "scope"),
    ({"name": "Collector", "scopes": ALL_SCOPES, "expires_in_days": 0}, "Expiry"),
    ({"name": "Collector", "scopes": ALL_SCOPES, "expires_in_days": 366}, "Expiry"),
])
def test_invalid_key_requests_are_refused(world, body, message):
    response = world["admin"].post(f"/api/organisations/{world['acme']}/api-keys", json=body)
    assert response.status_code == 422
    assert message.lower() in response.text.lower()


def test_expiry_is_optional_and_scopes_are_normalised(world):
    never = create_key(world, scopes=["transcripts:write", "transcripts:read", "transcripts:write"])
    assert never["expires_at"] is None and never["scopes"] == ALL_SCOPES
    soon = create_key(world, expires_in_days=30)
    expires = datetime.datetime.fromisoformat(soon["expires_at"])
    assert datetime.timedelta(days=29) < expires - datetime.datetime.now(datetime.timezone.utc) <= datetime.timedelta(days=30)


# --- who can manage keys -----------------------------------------------------

def test_only_admins_with_a_session_manage_keys(world):
    url = f"/api/organisations/{world['acme']}/api-keys"
    manager = signed_in("manager@acme.test")
    assert manager.get(url).status_code == 403
    assert manager.post(url, json={"name": "x", "scopes": ALL_SCOPES}).status_code == 403
    assert TestClient(app).get(url).status_code == 401
    keyed = with_key(create_key(world)["key"])
    assert keyed.get(url).status_code == 403
    assert keyed.post(url, json={"name": "x", "scopes": ALL_SCOPES}).status_code == 403


def test_another_organisations_keys_are_not_found(world):
    globex_key = create_key(world, organisation="globex", client=signed_in("admin@globex.test"))
    acme_admin = world["admin"]
    assert acme_admin.get(f"/api/organisations/{world['globex']}/api-keys").status_code == 404
    assert acme_admin.delete(f"/api/organisations/{world['acme']}/api-keys/{globex_key['id']}").status_code == 404
    assert acme_admin.delete(f"/api/organisations/{world['globex']}/api-keys/{globex_key['id']}").status_code == 404
    assert with_key(globex_key["key"]).get("/api/transcripts").status_code == 200


# --- authenticating with a key -----------------------------------------------

def test_a_key_lists_and_reads_its_organisations_findings_only(world):
    client = with_key(create_key(world, scopes=["transcripts:read"])["key"])
    listed = client.get("/api/transcripts")
    assert listed.status_code == 200
    assert [t["id"] for t in listed.json()] == [world["acme_transcript"]]
    one = client.get(f"/api/transcripts/{world['acme_transcript']}").json()
    assert one["privacy_leak_flag"] == 1 and one["level"] is not None
    assert one["content_restricted"] is True
    assert one["content"] is None and one["parsed_entries"] == [] and one["raw_result"] is None
    assert "4111" not in listed.text and "4111" not in str(one)


def test_a_key_cannot_reach_another_organisation(world):
    client = with_key(create_key(world)["key"])
    assert client.get(f"/api/transcripts/{world['globex_transcript']}").status_code == 404
    assert client.get("/api/transcripts", headers={"X-Organisation-Id": str(world["globex"])}).status_code == 403
    response = client.post(
        "/api/transcripts", data={"organisation_id": str(world["globex"])},
        files={"file": ("chat.txt", b"User: hello", "text/plain")},
    )
    assert response.status_code == 403
    assert world["classified"] == []


def test_a_write_key_uploads_into_its_organisation(world):
    created = create_key(world, scopes=["transcripts:write"])
    client = with_key(created["key"])
    assert client.get("/api/upload-limits").status_code == 200
    response = upload(client)
    assert response.status_code == 200, response.text
    record = db_module.get_transcript(response.json()["id"])
    assert record["organisation_id"] == world["acme"]
    assert record["uploaded_by_user_id"] is None
    assert record["uploaded_by_api_key_id"] == created["id"]
    bulk = client.post("/api/transcripts/bulk", files=[("files", ("a.txt", b"User: a", "text/plain"))])
    assert bulk.status_code == 200 and len(bulk.json()["uploaded"]) == 1


def test_scopes_are_enforced(world):
    write_only = with_key(create_key(world, scopes=["transcripts:write"])["key"])
    read_only = with_key(create_key(world, scopes=["transcripts:read"])["key"])
    assert write_only.get("/api/transcripts").status_code == 403
    assert write_only.get(f"/api/transcripts/{world['acme_transcript']}").status_code == 403
    assert "transcripts:read" in write_only.get("/api/transcripts").json()["detail"]
    assert upload(read_only).status_code == 403
    assert read_only.post("/api/transcripts/bulk", files=[("files", ("a.txt", b"User: a", "text/plain"))]).status_code == 403
    assert world["classified"] == []


@pytest.mark.parametrize("method, path", [
    ("get", "/api/auth/me"),
    ("get", "/api/organisations"),
    ("get", "/api/organisations/{acme}"),
    ("patch", "/api/organisations/{acme}"),
    ("delete", "/api/organisations/{acme}"),
    ("get", "/api/organisations/{acme}/members"),
    ("get", "/api/organisations/{acme}/invitations"),
    ("post", "/api/organisations/{acme}/invitations"),
    ("get", "/api/organisations/{acme}/api-keys"),
    ("delete", "/api/organisations/{acme}/api-keys/1"),
    ("get", "/api/retention"),
    ("post", "/api/retention/purge"),
    ("put", "/api/transcripts/{transcript}/verdict"),
    ("delete", "/api/transcripts/{transcript}"),
    ("get", "/api/transcripts/{transcript}/report.pdf"),
    ("get", "/api/reports/findings.pdf"),
    ("get", "/api/trends/usage-quality"),
    ("post", "/api/invitations/accept"),
])
def test_a_key_cannot_use_any_other_route(world, method, path):
    client = with_key(create_key(world)["key"])
    url = path.format(acme=world["acme"], transcript=world["acme_transcript"])
    response = getattr(client, method)(url)
    assert response.status_code == 403, (url, response.status_code)
    assert "API keys can only upload and read transcripts" in response.json()["detail"]
    assert db_module.get_transcript(world["acme_transcript"]) is not None
    assert db_module.get_organisation(world["acme"]) is not None


def test_a_key_ignores_the_session_cookie(world):
    # Signed in as the admin, but the request carries a read-only key: the key wins.
    client = world["admin"]
    key = create_key(world, scopes=["transcripts:read"])["key"]
    client.headers["Authorization"] = f"Bearer {key}"
    assert client.get("/api/auth/me").status_code == 403
    assert client.get(f"/api/transcripts/{world['acme_transcript']}").json()["content"] is None


@pytest.mark.parametrize("header", [
    "Bearer sl_live_unknownunknownunknownunknownunknown",
    "Bearer sl_live_",
    "bearer sl_live_short",
])
def test_unknown_keys_get_the_same_401(world, header):
    response = TestClient(app, headers={"Authorization": header}).get("/api/transcripts")
    assert response.status_code == 401
    assert response.json()["detail"] == "Invalid or expired API key"


@pytest.mark.parametrize("header", ["Basic YWRtaW46cGFzcw==", "Bearer eyJhbGciOi.proxy-token", "Bearer "])
def test_other_authorization_headers_leave_the_session_alone(world, header):
    # A proxy, SSO gateway or HTTP Basic auth in front of the dashboard adds
    # its own Authorization header: that must not sign the user out.
    client = world["admin"]
    client.headers["Authorization"] = header
    assert client.get("/api/organisations").status_code == 200
    anonymous = TestClient(app, headers={"Authorization": header}).get("/api/transcripts")
    assert anonymous.status_code == 401 and anonymous.json()["detail"] == "Not signed in"


def test_revoked_and_expired_keys_are_rejected_immediately(world):
    revoked = create_key(world)
    client = with_key(revoked["key"])
    assert client.get("/api/transcripts").status_code == 200
    assert world["admin"].delete(f"/api/organisations/{world['acme']}/api-keys/{revoked['id']}").status_code == 204
    assert client.get("/api/transcripts").status_code == 401
    assert world["admin"].delete(f"/api/organisations/{world['acme']}/api-keys/{revoked['id']}").status_code == 404

    expired = create_key(world, expires_in_days=1)
    _set_key_column(expired["id"], "expires_at", _past())
    assert with_key(expired["key"]).get("/api/transcripts").status_code == 401
    listed = world["admin"].get(f"/api/organisations/{world['acme']}/api-keys").json()
    assert listed == []


def test_keys_go_when_their_organisation_is_deleted(world):
    key = create_key(world)["key"]
    assert world["admin"].delete(f"/api/organisations/{world['acme']}").status_code in (200, 204)
    assert with_key(key).get("/api/transcripts").status_code == 401


def test_key_uploads_name_the_key_as_uploader(world):
    client = with_key(create_key(world)["key"])
    uploaded = upload(client).json()
    assert db_module.get_transcript(uploaded["id"])["uploaded_by_name"] == "API key Collector"
    listed = {t["id"]: t for t in world["admin"].get("/api/transcripts").json()}
    assert listed[uploaded["id"]]["uploaded_by_name"] == "API key Collector"


def test_last_used_is_written_at_most_once_a_minute(world):
    created = create_key(world)
    client = with_key(created["key"])
    recent = (datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(seconds=10)).isoformat()
    _set_key_column(created["id"], "last_used_at", recent)
    client.get("/api/transcripts")
    assert _key_row(created["id"])["last_used_at"] == recent
    old = (datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(minutes=5)).isoformat()
    _set_key_column(created["id"], "last_used_at", old)
    client.get("/api/transcripts")
    assert _key_row(created["id"])["last_used_at"] > old


def _key_row(key_id):
    conn = db_module.get_conn()
    row = conn.execute("SELECT last_used_at FROM api_keys WHERE id = ?", (key_id,)).fetchone()
    conn.close()
    return {"last_used_at": row[0]}


def test_last_used_is_updated_on_use(world):
    created = create_key(world)
    assert created["last_used_at"] is None
    with_key(created["key"]).get("/api/transcripts")
    listed = world["admin"].get(f"/api/organisations/{world['acme']}/api-keys").json()
    assert listed[0]["last_used_at"] is not None


# --- rate limit ---------------------------------------------------------------

def test_each_key_is_rate_limited(world, monkeypatch):
    monkeypatch.setattr(api_keys, "RATE_LIMIT_PER_MINUTE", 3)
    first = with_key(create_key(world)["key"])
    second = with_key(create_key(world)["key"])
    assert [first.get("/api/transcripts").status_code for _ in range(3)] == [200, 200, 200]
    limited = first.get("/api/transcripts")
    assert limited.status_code == 429
    assert 1 <= int(limited.headers["Retry-After"]) <= 60
    assert second.get("/api/transcripts").status_code == 200


def test_rate_limit_setting_falls_back_on_bad_values(monkeypatch):
    for value, expected in [("120", 120), ("0", 60), ("-5", 60), ("lots", 60)]:
        monkeypatch.setenv("SHADOWLENS_API_KEY_RATE_LIMIT", value)
        assert api_keys.rate_limit_from_env() == expected
