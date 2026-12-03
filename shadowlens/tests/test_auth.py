import datetime
import io
import re

import pytest
from fastapi.routing import APIRoute
from fastapi.testclient import TestClient

from app import auth, create_admin
from app import db as db_module
from app.main import app

pytestmark = pytest.mark.real_auth

PASSWORD = "correct horse battery"


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(db_module, "DB_PATH", str(tmp_path / "test.db"))
    db_module.init_db()
    auth._failed_logins.clear()
    yield TestClient(app)
    auth._failed_logins.clear()


@pytest.fixture
def admin(client):
    user_id = db_module.upsert_user_with_password(
        "Admin@Example.com", "Admin", auth.hash_password(PASSWORD)
    )
    db_module.ensure_admin_membership(user_id, "Acme")
    return user_id


def _login(client, email="admin@example.com", password=PASSWORD):
    return client.post("/api/auth/login", json={"email": email, "password": password})


# --- passwords -------------------------------------------------------------

def test_password_hash_roundtrip():
    stored = auth.hash_password(PASSWORD)
    assert PASSWORD not in stored and stored.startswith("scrypt$")
    assert auth.verify_password(PASSWORD, stored)
    assert not auth.verify_password("wrong password!", stored)


def test_password_hashes_are_salted():
    assert auth.hash_password(PASSWORD) != auth.hash_password(PASSWORD)


@pytest.mark.parametrize("stored", [None, "", "garbage", "bcrypt$1$2$3$4$5", "scrypt$x$8$1$aa$bb"])
def test_verify_rejects_missing_or_malformed_hashes(stored):
    assert not auth.verify_password(PASSWORD, stored)


def test_password_strength():
    auth.check_password_strength("x" * auth.MIN_PASSWORD_LENGTH)
    with pytest.raises(ValueError):
        auth.check_password_strength("short")


# --- guard -----------------------------------------------------------------

def _concrete_path(path: str) -> str:
    return re.sub(r"\{[^}]+\}", "1", path)


def test_every_non_public_route_requires_sign_in(client):
    checked = 0
    for route in app.routes:
        if not isinstance(route, APIRoute) or route.path in auth.PUBLIC_PATHS:
            continue
        for method in route.methods:
            response = client.request(method, _concrete_path(route.path))
            assert response.status_code == 401, f"{method} {route.path} -> {response.status_code}"
            checked += 1
    assert checked >= 15  # sanity check that routes were actually found


def test_health_is_public(client):
    assert client.get("/api/health").status_code == 200


def test_invalid_cookie_is_rejected(client):
    client.cookies.set(auth.SESSION_COOKIE, "not-a-real-token")
    assert client.get("/api/auth/me").status_code == 401


# --- login / me / logout ---------------------------------------------------

def test_login_sets_secure_cookie_and_returns_profile(client, admin):
    response = _login(client)

    assert response.status_code == 200
    body = response.json()
    assert body["email"] == "Admin@Example.com"
    [membership] = body["memberships"]
    assert (membership["organisation_id"], membership["organisation_name"], membership["role"]) == (1, "Acme", "admin")
    assert "password" not in str(body).lower()

    cookie = response.headers["set-cookie"].lower()
    assert cookie.startswith(f"{auth.SESSION_COOKIE}=")
    assert "httponly" in cookie and "samesite=lax" in cookie and "path=/" in cookie


def test_session_gives_access(client, admin):
    _login(client)
    assert client.get("/api/auth/me").json()["id"] == admin
    assert client.get("/api/transcripts").status_code == 200


def test_email_is_case_insensitive(client, admin):
    assert _login(client, email="  ADMIN@example.COM ").status_code == 200


def test_wrong_password_and_unknown_email_look_the_same(client, admin):
    wrong = _login(client, password="not the password")
    unknown = _login(client, email="nobody@example.com")
    assert wrong.status_code == unknown.status_code == 401
    assert wrong.json() == unknown.json() == {"detail": "Invalid email or password"}
    assert "set-cookie" not in wrong.headers


def test_user_without_password_cannot_sign_in(client):
    conn = db_module.get_conn()
    conn.execute("INSERT INTO users (email, created_at) VALUES ('legacy@example.com', 'x')")
    conn.commit()
    conn.close()
    assert _login(client, email="legacy@example.com", password="").status_code == 401


def test_logout_ends_the_session(client, admin):
    _login(client)
    token = client.cookies.get(auth.SESSION_COOKIE)

    assert client.post("/api/auth/logout").status_code == 204
    assert client.get("/api/auth/me").status_code == 401

    client.cookies.set(auth.SESSION_COOKIE, token)  # replaying the old token fails too
    assert client.get("/api/auth/me").status_code == 401


def test_logout_without_session_is_harmless(client):
    assert client.post("/api/auth/logout").status_code == 204


def test_expired_session_is_rejected(client, admin):
    _login(client)
    conn = db_module.get_conn()
    past = (datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(minutes=1)).isoformat()
    conn.execute("UPDATE sessions SET expires_at = ?", (past,))
    conn.commit()
    conn.close()
    assert client.get("/api/auth/me").status_code == 401


def test_database_stores_only_token_hashes(client, admin):
    _login(client)
    token = client.cookies.get(auth.SESSION_COOKIE)
    conn = db_module.get_conn()
    stored = [row[0] for row in conn.execute("SELECT token_hash FROM sessions")]
    password_hash = conn.execute("SELECT password_hash FROM users").fetchone()[0]
    conn.close()
    assert stored and token not in stored
    assert PASSWORD not in password_hash


def test_repeated_failures_are_throttled(client, admin):
    for _ in range(auth.MAX_FAILED_LOGINS):
        assert _login(client, password="wrong password").status_code == 401
    # Even the right password is refused while throttled.
    assert _login(client).status_code == 429


def test_success_resets_failure_count(client, admin):
    for _ in range(auth.MAX_FAILED_LOGINS - 1):
        _login(client, password="wrong password")
    assert _login(client).status_code == 200
    for _ in range(auth.MAX_FAILED_LOGINS - 1):
        _login(client, password="wrong password")
    assert _login(client).status_code == 200


# --- create_admin CLI ------------------------------------------------------

def test_create_admin_cli(client, monkeypatch, capsys):
    monkeypatch.setattr("sys.stdin", io.StringIO(PASSWORD + "\n"))
    code = create_admin.main(["--email", "boss@example.com", "--name", "Boss", "--password-stdin"])

    assert code == 0
    assert "admin of 'ShadowLens'" in capsys.readouterr().out
    body = _login(client, email="boss@example.com").json()
    assert body["memberships"][0]["role"] == "admin"


def test_create_admin_rerun_resets_password_and_sessions(client, admin, monkeypatch):
    _login(client)
    monkeypatch.setattr("sys.stdin", io.StringIO("a brand new password\n"))
    assert create_admin.main(["--email", "admin@example.com", "--password-stdin"]) == 0

    assert client.get("/api/auth/me").status_code == 401  # signed out everywhere
    assert _login(client).status_code == 401
    assert _login(client, password="a brand new password").status_code == 200


@pytest.mark.parametrize("args, stdin", [
    (["--email", "x@example.com", "--password-stdin"], "short\n"),
    (["--email", "not-an-email", "--password-stdin"], PASSWORD + "\n"),
])
def test_create_admin_rejects_bad_input(client, monkeypatch, args, stdin):
    monkeypatch.setattr("sys.stdin", io.StringIO(stdin))
    assert create_admin.main(args) == 2
