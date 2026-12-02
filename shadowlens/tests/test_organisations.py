"""Issue #55: creating, renaming and deleting organisations, managing members,
the last-admin rule, and the active organisation header."""
import pytest
from fastapi.testclient import TestClient

from app import auth
from app import classify as classify_module
from app import db as db_module
from app.main import app

pytestmark = pytest.mark.real_auth

PASSWORD = "a long enough password"
FLAGGED = {
    "privacy_leak": {"flag": True, "probability": 0.97},
    "illegal_request": {"category": "none", "probability": 0.02},
    "usage_quality": {"label": "weak", "notes": "n/a"},
    "_classifier_used": "fake",
}
FILE = {"file": ("chat.txt", b"User: hi\nAI: hello", "text/plain")}


def _user(email):
    return db_module.upsert_user_with_password(email, email.split("@")[0], auth.hash_password(PASSWORD))


def _join(user_id, organisation_id, role):
    conn = db_module.get_conn()
    conn.execute(
        "INSERT INTO organisation_memberships (user_id, organisation_id, role) VALUES (?, ?, ?)",
        (user_id, organisation_id, role),
    )
    if role == "manager":
        # Team scope is tested in test_permissions.py; these managers see every team.
        conn.execute("INSERT INTO member_permissions VALUES (?, ?, 'all_teams', 1)", (user_id, organisation_id))
    conn.commit()
    conn.close()


def client_for(email, organisation_id=None):
    client = TestClient(app)
    assert client.post("/api/auth/login", json={"email": email, "password": PASSWORD}).status_code == 200
    if organisation_id is not None:
        client.headers["X-Organisation-Id"] = str(organisation_id)
    return client


@pytest.fixture
def world(tmp_path, monkeypatch):
    monkeypatch.setattr(db_module, "DB_PATH", str(tmp_path / "test.db"))
    monkeypatch.setattr(auth, "_SCRYPT_N", 2**10)
    db_module.init_db()
    auth._failed_logins.clear()
    monkeypatch.setattr(classify_module, "classify_transcript", lambda text: FLAGGED)

    ids = {"admin": _user("admin@acme.test"), "manager": _user("manager@acme.test"),
           "outsider": _user("outsider@globex.test")}
    acme = db_module.create_organisation("Acme", ids["admin"])["id"]
    _join(ids["manager"], acme, "manager")
    globex = db_module.create_organisation("Globex", ids["outsider"])["id"]
    transcript = db_module.save_transcript(
        "acme.txt", "User: hi\nAI: hello", FLAGGED,
        entries=[{"role": "User", "content": "hi"}], organisation_id=acme,
    )["id"]
    return {**ids, "acme": acme, "globex": globex, "transcript": transcript}


def _member_roles(client, organisation_id):
    return {m["email"]: m["role"] for m in client.get(f"/api/organisations/{organisation_id}/members").json()}


# --- create ----------------------------------------------------------------

def test_any_user_can_create_an_organisation_and_becomes_admin(world):
    manager = client_for("manager@acme.test")
    response = manager.post("/api/organisations", json={"name": "  New   Co  "})
    assert response.status_code == 201
    created = response.json()
    assert created["name"] == "New Co"
    me = manager.get("/api/auth/me").json()
    assert (created["id"], "New Co", "admin") in [
        (m["organisation_id"], m["organisation_name"], m["role"]) for m in me["memberships"]
    ]


@pytest.mark.parametrize("name", ["", "   ", "x" * 101])
def test_organisation_name_is_validated(world, name):
    assert client_for("admin@acme.test").post("/api/organisations", json={"name": name}).status_code == 422


def test_duplicate_names_are_allowed(world):
    # Refusing would reveal that another tenant already uses the name.
    assert client_for("admin@acme.test").post("/api/organisations", json={"name": "Globex"}).status_code == 201


# --- view ------------------------------------------------------------------

def test_members_see_their_organisation_and_its_members(world):
    manager = client_for("manager@acme.test")
    details = manager.get(f"/api/organisations/{world['acme']}").json()
    assert details["name"] == "Acme" and details["role"] == "manager"
    assert details["member_count"] == 2 and details["transcript_count"] == 1
    assert details["permissions"]["manage_organisation"] is False
    assert _member_roles(manager, world["acme"]) == {"admin@acme.test": "admin", "manager@acme.test": "manager"}


@pytest.mark.parametrize("method, path, body", [
    ("GET", "/api/organisations/{org}", None),
    ("GET", "/api/organisations/{org}/members", None),
    ("PATCH", "/api/organisations/{org}", {"name": "Taken over"}),
    ("DELETE", "/api/organisations/{org}", None),
    ("PUT", "/api/organisations/{org}/members/{member}", {"role": "manager"}),
    ("DELETE", "/api/organisations/{org}/members/{member}", None),
])
def test_non_members_get_not_found(world, method, path, body):
    outsider = client_for("outsider@globex.test")
    url = path.format(org=world["acme"], member=world["admin"])
    response = outsider.request(method, url, json=body)
    assert response.status_code == 404
    missing = outsider.request(method, path.format(org=99999, member=world["admin"]), json=body)
    assert response.json() == missing.json()
    assert db_module.get_organisation(world["acme"])["name"] == "Acme"


# --- admin-only actions ----------------------------------------------------

@pytest.mark.parametrize("method, path, body", [
    ("PATCH", "/api/organisations/{org}", {"name": "Renamed"}),
    ("DELETE", "/api/organisations/{org}", None),
    ("PUT", "/api/organisations/{org}/members/{member}", {"role": "manager"}),
    ("DELETE", "/api/organisations/{org}/members/{member}", None),
])
def test_managers_cannot_manage_the_organisation(world, method, path, body):
    manager = client_for("manager@acme.test")
    url = path.format(org=world["acme"], member=world["admin"])
    assert manager.request(method, url, json=body).status_code == 403
    assert _member_roles(manager, world["acme"])["admin@acme.test"] == "admin"
    assert db_module.get_organisation(world["acme"])["name"] == "Acme"


def test_admin_renames_organisation(world):
    response = client_for("admin@acme.test").patch(f"/api/organisations/{world['acme']}", json={"name": "Acme Corp"})
    assert response.status_code == 200 and response.json()["name"] == "Acme Corp"
    me = client_for("manager@acme.test").get("/api/auth/me").json()
    assert me["memberships"][0]["organisation_name"] == "Acme Corp"


def test_admin_changes_role_and_removes_member(world):
    admin = client_for("admin@acme.test")
    url = f"/api/organisations/{world['acme']}/members/{world['manager']}"
    assert admin.put(url, json={"role": "admin"}).status_code == 200
    assert _member_roles(admin, world["acme"])["manager@acme.test"] == "admin"
    assert admin.delete(url).status_code == 204
    assert "manager@acme.test" not in _member_roles(admin, world["acme"])


def test_removed_member_loses_access_immediately(world):
    manager = client_for("manager@acme.test")
    assert manager.get(f"/api/transcripts/{world['transcript']}").status_code == 200
    client_for("admin@acme.test").delete(f"/api/organisations/{world['acme']}/members/{world['manager']}")
    assert manager.get(f"/api/transcripts/{world['transcript']}").status_code == 404
    assert manager.get("/api/transcripts").json() == []


def test_unknown_member_is_not_found(world):
    admin = client_for("admin@acme.test")
    outsider_url = f"/api/organisations/{world['acme']}/members/{world['outsider']}"
    assert admin.put(outsider_url, json={"role": "manager"}).status_code == 404
    assert admin.delete(outsider_url).status_code == 404


def test_invalid_role_is_rejected(world):
    url = f"/api/organisations/{world['acme']}/members/{world['manager']}"
    assert client_for("admin@acme.test").put(url, json={"role": "owner"}).status_code == 422


# --- last-admin rule -------------------------------------------------------

def test_last_admin_cannot_be_demoted_or_removed(world):
    admin = client_for("admin@acme.test")
    url = f"/api/organisations/{world['acme']}/members/{world['admin']}"
    demote = admin.put(url, json={"role": "manager"})
    assert demote.status_code == 409 and "at least one admin" in demote.json()["detail"]
    assert admin.delete(url).status_code == 409
    assert _member_roles(admin, world["acme"])["admin@acme.test"] == "admin"


def test_admin_can_step_down_once_another_admin_exists(world):
    admin = client_for("admin@acme.test")
    admin.put(f"/api/organisations/{world['acme']}/members/{world['manager']}", json={"role": "admin"})
    assert admin.put(f"/api/organisations/{world['acme']}/members/{world['admin']}", json={"role": "manager"}).status_code == 200
    # Now the other admin is the last one.
    other = client_for("manager@acme.test")
    assert other.delete(f"/api/organisations/{world['acme']}/members/{world['manager']}").status_code == 409


# --- delete ----------------------------------------------------------------

def test_deleting_an_organisation_deletes_its_transcripts(world):
    admin = client_for("admin@acme.test")
    response = admin.delete(f"/api/organisations/{world['acme']}")
    assert response.status_code == 200 and response.json() == {"deleted_transcripts": 1}
    assert db_module.get_transcript(world["transcript"]) is None
    assert db_module.get_organisation(world["acme"]) is None
    assert client_for("manager@acme.test").get("/api/auth/me").json()["memberships"] == []
    # Other organisations are untouched.
    assert db_module.get_organisation(world["globex"])["member_count"] == 1


# --- active organisation ---------------------------------------------------

def test_active_organisation_scopes_lists(world):
    admin = client_for("admin@acme.test")
    second = admin.post("/api/organisations", json={"name": "Second"}).json()["id"]
    db_module.save_transcript("second.txt", "User: x", FLAGGED, organisation_id=second)

    everything = sorted(t["filename"] for t in admin.get("/api/transcripts").json())
    assert everything == ["acme.txt", "second.txt"]

    admin.headers["X-Organisation-Id"] = str(second)
    assert [t["filename"] for t in admin.get("/api/transcripts").json()] == ["second.txt"]
    assert [o["name"] for o in admin.get("/api/organisations").json()] == ["Second"]
    # A transcript from another of the user's organisations is out of scope.
    assert admin.get(f"/api/transcripts/{world['transcript']}").status_code == 404


@pytest.mark.parametrize("header, status", [("not-a-number", 400), ("{globex}", 403), ("99999", 403)])
def test_active_organisation_must_be_a_membership(world, header, status):
    admin = client_for("admin@acme.test")
    admin.headers["X-Organisation-Id"] = header.format(globex=world["globex"])
    assert admin.get("/api/transcripts").status_code == status


def test_upload_goes_to_active_organisation(world):
    admin = client_for("admin@acme.test")
    second = admin.post("/api/organisations", json={"name": "Second"}).json()["id"]
    admin.headers["X-Organisation-Id"] = str(second)

    saved = admin.post("/api/transcripts", files=FILE).json()
    record = db_module.get_transcript(saved["id"])
    assert record["organisation_id"] == second
    assert record["uploaded_by_user_id"] == world["admin"]

    # Only the active organisation is in scope, so the form field cannot
    # point elsewhere, even at another of the user's organisations.
    mismatch = admin.post("/api/transcripts", files=FILE, data={"organisation_id": str(world["acme"])})
    assert mismatch.status_code == 403
