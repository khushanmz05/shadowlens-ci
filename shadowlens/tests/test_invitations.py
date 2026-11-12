"""Issue #57: invitation links to join an organisation."""
import datetime
import logging

import pytest
from fastapi.testclient import TestClient

from app import auth
from app import db as db_module
from app.main import app

pytestmark = pytest.mark.real_auth

PASSWORD = "a long enough password"


def _user(email):
    return db_module.upsert_user_with_password(email, email.split("@")[0], auth.hash_password(PASSWORD))


def client_for(email=None):
    client = TestClient(app)
    if email:
        assert client.post("/api/auth/login", json={"email": email, "password": PASSWORD}).status_code == 200
    return client


@pytest.fixture
def world(tmp_path, monkeypatch):
    monkeypatch.setattr(db_module, "DB_PATH", str(tmp_path / "test.db"))
    monkeypatch.setattr(auth, "_SCRYPT_N", 2**10)
    db_module.init_db()
    auth._failed_logins.clear()
    admin = _user("admin@acme.test")
    acme = db_module.create_organisation("Acme", admin)["id"]
    manager = _user("manager@acme.test")
    conn = db_module.get_conn()
    conn.execute("INSERT INTO organisation_memberships VALUES (?, ?, 'manager')", (manager, acme))
    conn.commit()
    conn.close()
    outsider = _user("outsider@globex.test")
    globex = db_module.create_organisation("Globex", outsider)["id"]
    _user("existing@example.test")  # an account with no organisation
    return {"acme": acme, "globex": globex, "admin": admin}


def invite(world, **body):
    response = client_for("admin@acme.test").post(f"/api/organisations/{world['acme']}/invitations", json=body)
    assert response.status_code == 201, response.text
    return response.json()


def register(token, email="new@example.test", password=PASSWORD):
    client = TestClient(app)
    response = client.post("/api/invitations/register", json={
        "token": token, "email": email, "display_name": "New Person", "password": password,
    })
    return client, response


def memberships(client):
    return [(m["organisation_name"], m["role"]) for m in client.get("/api/auth/me").json()["memberships"]]


def _expire(invitation_id):
    conn = db_module.get_conn()
    past = (datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(minutes=1)).isoformat()
    conn.execute("UPDATE invitations SET expires_at = ? WHERE id = ?", (past, invitation_id))
    conn.commit()
    conn.close()


# --- creating --------------------------------------------------------------

def test_admin_creates_invitation_with_defaults(world):
    created = invite(world)
    assert created["role"] == "manager" and created["single_use"] is True and created["email"] is None
    assert created["emailed"] is False and len(created["token"]) >= 40
    expires = datetime.datetime.fromisoformat(created["expires_at"])
    days = (expires - datetime.datetime.now(datetime.timezone.utc)).total_seconds() / 86400
    assert 6.9 < days <= 7


def test_only_the_token_hash_is_stored(world):
    token = invite(world)["token"]
    conn = db_module.get_conn()
    rows = [list(row) for row in conn.execute("SELECT * FROM invitations")]
    conn.close()
    assert token not in str(rows)


def test_token_is_never_returned_again(world):
    invite(world)
    listed = client_for("admin@acme.test").get(f"/api/organisations/{world['acme']}/invitations").json()
    assert len(listed) == 1 and "token" not in listed[0] and "token_hash" not in listed[0]


def test_token_is_not_logged(world, caplog):
    caplog.set_level(logging.DEBUG)
    token = invite(world, email="someone@example.test")["token"]
    client, response = register(token, email="someone@example.test")
    assert response.status_code == 200
    assert token not in caplog.text


@pytest.mark.parametrize("body", [
    {"expires_in_days": 0}, {"expires_in_days": 31}, {"email": "not-an-email"}, {"role": "owner"},
])
def test_invalid_invitation_settings_are_rejected(world, body):
    response = client_for("admin@acme.test").post(f"/api/organisations/{world['acme']}/invitations", json=body)
    assert response.status_code == 422


# --- admin only ------------------------------------------------------------

@pytest.mark.parametrize("email, status", [("manager@acme.test", 403), ("outsider@globex.test", 404)])
def test_only_admins_of_the_organisation_manage_invitations(world, email, status):
    invitation_id = invite(world)["id"]
    client = client_for(email)
    base = f"/api/organisations/{world['acme']}/invitations"
    assert client.post(base, json={}).status_code == status
    assert client.get(base).status_code == status
    assert client.delete(f"{base}/{invitation_id}").status_code == status


# --- accepting -------------------------------------------------------------

def test_new_user_registers_and_joins_with_the_right_role(world):
    token = invite(world, role="admin")["token"]
    preview = TestClient(app).post("/api/invitations/lookup", json={"token": token}).json()
    assert preview["organisation_name"] == "Acme" and preview["role"] == "admin"
    assert preview["invited_by"] == "admin"

    client, response = register(token)
    assert response.status_code == 200
    assert auth.SESSION_COOKIE in response.headers["set-cookie"]  # signed in straight away
    assert memberships(client) == [("Acme", "admin")]


def test_signed_in_user_accepts(world):
    token = invite(world)["token"]
    client = client_for("existing@example.test")
    response = client.post("/api/invitations/accept", json={"token": token})
    assert response.status_code == 200 and response.json() == {"organisation_id": world["acme"], "role": "manager"}
    assert memberships(client) == [("Acme", "manager")]


def test_accept_requires_sign_in(world):
    token = invite(world)["token"]
    assert TestClient(app).post("/api/invitations/accept", json={"token": token}).status_code == 401


def test_register_with_existing_email_asks_to_sign_in(world):
    token = invite(world)["token"]
    _, response = register(token, email="EXISTING@example.test")
    assert response.status_code == 409 and response.json()["detail"]["reason"] == "account_exists"
    # The failed attempt did not use up the single-use link.
    assert client_for("existing@example.test").post("/api/invitations/accept", json={"token": token}).status_code == 200


def test_existing_member_cannot_accept_again(world):
    token = invite(world)["token"]
    response = client_for("manager@acme.test").post("/api/invitations/accept", json={"token": token})
    assert response.status_code == 409 and response.json()["detail"]["reason"] == "already_member"


def test_weak_password_is_rejected(world):
    token = invite(world)["token"]
    _, response = register(token, password="short")
    assert response.status_code == 422


# --- rejected tokens -------------------------------------------------------

def _reason(response):
    return response.status_code, response.json()["detail"]["reason"]


def test_single_use_token_cannot_be_reused(world):
    token = invite(world)["token"]
    assert register(token)[1].status_code == 200
    assert _reason(register(token, email="second@example.test")[1]) == (410, "used")
    assert _reason(TestClient(app).post("/api/invitations/lookup", json={"token": token})) == (410, "used")
    assert client_for("admin@acme.test").get(f"/api/organisations/{world['acme']}/invitations").json() == []


def test_multi_use_token_works_several_times(world):
    token = invite(world, single_use=False)["token"]
    assert register(token, email="one@example.test")[1].status_code == 200
    assert register(token, email="two@example.test")[1].status_code == 200
    listed = client_for("admin@acme.test").get(f"/api/organisations/{world['acme']}/invitations").json()
    assert listed[0]["use_count"] == 2


def test_expired_token_is_rejected(world):
    created = invite(world)
    _expire(created["id"])
    assert _reason(register(created["token"])[1]) == (410, "expired")
    assert _reason(client_for("existing@example.test").post(
        "/api/invitations/accept", json={"token": created["token"]})) == (410, "expired")


def test_revoked_token_is_rejected(world):
    created = invite(world)
    admin = client_for("admin@acme.test")
    assert admin.delete(f"/api/organisations/{world['acme']}/invitations/{created['id']}").status_code == 204
    assert admin.delete(f"/api/organisations/{world['acme']}/invitations/{created['id']}").status_code == 404
    assert _reason(register(created["token"])[1]) == (410, "revoked")
    assert admin.get(f"/api/organisations/{world['acme']}/invitations").json() == []


def test_unknown_token_is_rejected(world):
    assert _reason(TestClient(app).post("/api/invitations/lookup", json={"token": "made-up"})) == (404, "invalid")
    assert _reason(register("made-up")[1]) == (404, "invalid")


def test_email_restriction_is_enforced(world):
    token = invite(world, email="Invited@Example.test")["token"]
    assert _reason(register(token, email="other@example.test")[1]) == (403, "email_mismatch")
    assert _reason(client_for("existing@example.test").post(
        "/api/invitations/accept", json={"token": token})) == (403, "email_mismatch")
    client, response = register(token, email="invited@example.TEST")
    assert response.status_code == 200 and memberships(client) == [("Acme", "manager")]


def test_cannot_revoke_another_organisations_invitation(world):
    created = invite(world)
    outsider = client_for("outsider@globex.test")
    assert outsider.delete(f"/api/organisations/{world['globex']}/invitations/{created['id']}").status_code == 404
    assert TestClient(app).post("/api/invitations/lookup", json={"token": created["token"]}).status_code == 200


def test_deleting_the_organisation_deletes_its_invitations(world):
    token = invite(world)["token"]
    client_for("admin@acme.test").delete(f"/api/organisations/{world['acme']}")
    assert _reason(TestClient(app).post("/api/invitations/lookup", json={"token": token})) == (404, "invalid")
