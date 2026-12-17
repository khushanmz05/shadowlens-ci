"""Issue #59: granular permissions, team scope for managers, conversation access log."""
import datetime
import pathlib
import re

import pytest
from fastapi.testclient import TestClient

from app import access, api_keys, auth
from app import db as db_module
from app.main import app

pytestmark = pytest.mark.real_auth

PASSWORD = "a long enough password"
RESULT = {
    "privacy_leak": {"flag": True, "probability": 0.95},
    "illegal_request": {"category": "none", "probability": 0.02},
    "usage_quality": {"label": "good", "notes": ""},
    "_classifier_used": "fake",
}
DOCS = pathlib.Path(__file__).resolve().parents[1] / "docs" / "permissions.md"


def _user(email):
    return db_module.upsert_user_with_password(email, email.split("@")[0], auth.hash_password(PASSWORD))


def _member(user_id, organisation_id, role="manager"):
    conn = db_module.get_conn()
    conn.execute("INSERT INTO organisation_memberships VALUES (?, ?, ?)", (user_id, organisation_id, role))
    conn.commit()
    conn.close()


def signed_in(email):
    client = TestClient(app)
    assert client.post("/api/auth/login", json={"email": email, "password": PASSWORD}).status_code == 200
    return client


def transcript(organisation_id, user_id=None, filename="t.txt"):
    return db_module.save_transcript(
        filename, "User: my card is 4111\nAI: ok", RESULT,
        entries=[{"role": "User", "content": "my card is 4111"}, {"role": "AI", "content": "ok"}],
        organisation_id=organisation_id, uploaded_by_user_id=user_id,
    )["id"]


@pytest.fixture
def world(tmp_path, monkeypatch):
    monkeypatch.setattr(db_module, "DB_PATH", str(tmp_path / "test.db"))
    monkeypatch.setattr(auth, "_SCRYPT_N", 2**10)
    db_module.init_db()
    auth._failed_logins.clear()
    api_keys.reset_rate_limits()
    admin = _user("admin@acme.test")
    acme = db_module.create_organisation("Acme", admin)["id"]
    ana, ben, carl = _user("ana@acme.test"), _user("ben@acme.test"), _user("carl@acme.test")
    for person in (ana, ben, carl):
        _member(person, acme)
    sales = db_module.create_team(acme, "Sales")["id"]
    support = db_module.create_team(acme, "Support")["id"]
    db_module.set_member_team(acme, ana, sales)
    db_module.set_member_team(acme, ben, support)
    other = _user("admin@globex.test")
    globex = db_module.create_organisation("Globex", other)["id"]
    t = {
        "ana": transcript(acme, ana, "ana.txt"),
        "ben": transcript(acme, ben, "ben.txt"),
        "carl": transcript(acme, carl, "carl.txt"),
        "admin": transcript(acme, admin, "admin.txt"),
        "keyed": transcript(acme, None, "keyed.txt"),
    }
    return {
        "acme": acme, "globex": globex, "admin_id": admin, "ana_id": ana, "ben_id": ben, "carl_id": carl,
        "sales": sales, "support": support, "t": t,
        "admin": signed_in("admin@acme.test"), "ana": signed_in("ana@acme.test"),
        "ben": signed_in("ben@acme.test"), "carl": signed_in("carl@acme.test"),
        "globex_admin": signed_in("admin@globex.test"),
    }


def perms_url(world, who, organisation="acme"):
    return f"/api/organisations/{world[organisation]}/members/{world[who + '_id']}/permissions"


def switch(world, who, permission, granted, client=None):
    return (client or world["admin"]).put(perms_url(world, who), json={"permission": permission, "granted": granted})


def names(response):
    return sorted(r["filename"] for r in response.json())


# --- every route declares its permission -------------------------------------------------

def test_every_api_route_declares_a_permission():
    routes = {
        (method, route.path)
        for route in app.routes if getattr(route, "methods", None) and route.path.startswith("/api")
        for method in route.methods - {"HEAD"}
    }
    assert routes == set(access.ROUTE_PERMISSIONS)
    kinds = set(access.ALL_PERMISSIONS) | {"public", "signed_in", "member", "evaluator"}
    assert set(access.ROUTE_PERMISSIONS.values()) <= kinds


def test_the_permission_doc_matches_the_code():
    rows = re.findall(r"^\| `(GET|POST|PUT|PATCH|DELETE) (/api[^`]*)` \| `([a-z_]+)` \|", DOCS.read_text(), re.M)
    assert {(m, p): k for m, p, k in rows} == access.ROUTE_PERMISSIONS


# --- defaults and switches ---------------------------------------------------------------

def test_admins_have_everything_and_managers_the_defaults(world):
    me = world["ana"].get("/api/auth/me").json()
    membership = next(m for m in me["memberships"] if m["organisation_id"] == world["acme"])
    assert sorted(membership["permissions"]) == sorted(access.MANAGER_DEFAULTS)
    assert (membership["team_id"], membership["team_name"]) == (world["sales"], "Sales")
    admin = world["admin"].get("/api/auth/me").json()["memberships"][0]
    assert sorted(admin["permissions"]) == sorted(access.ALL_PERMISSIONS)


@pytest.mark.parametrize("permission, request_it", [
    ("read_content", lambda w: w["ana"].get(f"/api/transcripts/{w['t']['ana']}").json()["content_restricted"] is False),
    ("review", lambda w: w["ana"].put(f"/api/transcripts/{w['t']['ana']}/verdict", json={"verdict": "confirmed"}).status_code == 200),
    ("delete", lambda w: w["ana"].delete(f"/api/transcripts/{w['t']['ana']}").status_code == 204),
])
def test_a_switched_on_permission_works_and_off_again_does_not(world, permission, request_it):
    assert not request_it(world)
    assert switch(world, "ana", permission, True).status_code == 200
    assert request_it(world)
    assert switch(world, "ana", permission, False).status_code == 200
    if permission != "delete":
        assert not request_it(world)


def test_default_permissions_can_be_switched_off(world):
    assert world["ana"].get("/api/reports/findings.pdf").status_code == 200
    switch(world, "ana", "export_reports", False)
    assert world["ana"].get("/api/reports/findings.pdf").status_code == 403
    assert world["ana"].get(f"/api/transcripts/{world['t']['ana']}/report.pdf").status_code == 403
    switch(world, "ana", "upload", False)
    assert world["ana"].post("/api/transcripts", files={"file": ("a.txt", b"User: hi\nAI: hello")}).status_code == 403


@pytest.mark.parametrize("permission", ["manage_members", "manage_settings", "manage_organisation", "made_up"])
def test_management_permissions_cannot_be_given_to_a_manager(world, permission):
    assert switch(world, "ana", permission, True).status_code == 422


def test_only_admins_change_permissions_and_only_for_managers(world):
    assert switch(world, "ben", "read_content", True, world["ana"]).status_code == 403
    assert world["globex_admin"].put(perms_url(world, "ana"), json={"permission": "review", "granted": True}).status_code == 404
    assert world["admin"].put(f"/api/organisations/{world['acme']}/members/{world['admin_id']}/permissions",
                              json={"permission": "review", "granted": False}).status_code == 409
    assert world["admin"].put(f"/api/organisations/{world['acme']}/members/99999/permissions",
                              json={"permission": "review", "granted": True}).status_code == 404


def test_permission_changes_are_recorded(world):
    switch(world, "ana", "read_content", True)
    switch(world, "ana", "read_content", True)      # no change: not recorded
    switch(world, "ana", "read_content", False)
    body = world["admin"].get(perms_url(world, "ana")).json()
    assert body["permissions"]["read_content"] is False
    assert body["grantable"] == list(access.GRANTABLE)
    assert [(h["permission"], h["granted"], h["changed_by_name"]) for h in body["history"]] == [
        ("read_content", False, "admin"), ("read_content", True, "admin")]


def test_becoming_an_admin_and_back_resets_nothing_unexpected(world):
    switch(world, "ana", "review", True)
    world["admin"].put(f"/api/organisations/{world['acme']}/members/{world['ana_id']}", json={"role": "admin"})
    assert sorted(world["ana"].get("/api/auth/me").json()["memberships"][0]["permissions"]) == sorted(access.ALL_PERMISSIONS)
    world["admin"].put(f"/api/organisations/{world['acme']}/members/{world['ana_id']}", json={"role": "manager"})
    assert "review" in world["ana"].get("/api/auth/me").json()["memberships"][0]["permissions"]


# --- team scope ---------------------------------------------------------------------------

def test_a_manager_sees_their_team_and_their_own_uploads(world):
    assert names(world["ana"].get("/api/transcripts")) == ["ana.txt"]
    db_module.save_transcript("bob.txt", "User: hi\nAI: hi", RESULT, organisation_id=world["acme"],
                              uploaded_by_user_id=world["ben_id"])
    assert names(world["ben"].get("/api/transcripts")) == ["ben.txt", "bob.txt"]
    assert names(world["carl"].get("/api/transcripts")) == ["carl.txt"]   # no team: only their own
    assert len(world["admin"].get("/api/transcripts").json()) == 6


def test_other_teams_are_not_found_everywhere(world):
    ana = world["ana"]
    assert ana.get(f"/api/transcripts/{world['t']['ben']}").status_code == 404
    assert ana.get(f"/api/transcripts/{world['t']['ben']}/report.pdf").status_code == 404
    assert ana.get("/api/transcripts?needs_attention=true").json()[0]["filename"] == "ana.txt"
    assert ana.get("/api/trends/usage-quality").json()["summary"]["total_transcripts"] == 1
    assert ana.get(f"/api/transcripts?team={world['support']}").json() == []


def test_all_teams_restores_the_whole_organisation(world):
    switch(world, "ana", "all_teams", True)
    assert len(world["ana"].get("/api/transcripts").json()) == 5
    assert world["ana"].get(f"/api/transcripts/{world['t']['ben']}").status_code == 200


def test_existing_managers_keep_all_teams_on_upgrade(tmp_path, monkeypatch):
    monkeypatch.setattr(db_module, "DB_PATH", str(tmp_path / "old.db"))
    db_module.init_db()
    admin = _user("a@x.test")
    org = db_module.create_organisation("X", admin)["id"]
    manager = _user("m@x.test")
    _member(manager, org)
    conn = db_module.get_conn()
    conn.execute("DELETE FROM schema_migrations WHERE name = 'managers_keep_all_teams'")
    conn.commit()
    conn.close()
    db_module.init_db()                                   # the upgrade
    assert "all_teams" in db_module.get_user_profile(manager)["memberships"][0]["permissions"]
    later = _user("later@x.test")
    _member(later, org)
    db_module.init_db()                                   # runs once only
    assert "all_teams" not in db_module.get_user_profile(later)["memberships"][0]["permissions"]


def test_api_keys_see_the_whole_organisation(world):
    created = world["admin"].post(f"/api/organisations/{world['acme']}/api-keys",
                                  json={"name": "k", "scopes": ["transcripts:read"]}).json()
    keyed = TestClient(app, headers={"Authorization": f"Bearer {created['key']}"})
    assert len(keyed.get("/api/transcripts").json()) == 5
    assert keyed.get(perms_url(world, "ana")).status_code == 403


# --- conversation access log ----------------------------------------------------------------

def views(world, client=None):
    return (client or world["admin"]).get(f"/api/organisations/{world['acme']}/content-views")


def test_reading_a_conversation_is_recorded(world):
    world["admin"].get(f"/api/transcripts/{world['t']['ana']}")
    world["ana"].get(f"/api/transcripts/{world['t']['ana']}")        # no read_content: not recorded
    body = views(world).json()
    assert [(v["filename"], v["user_name"]) for v in body] == [("ana.txt", "admin")]
    assert body[0]["transcript_id"] == world["t"]["ana"] and body[0]["viewed_at"]
    detail = world["admin"].get(f"/api/transcripts/{world['t']['ana']}").json()
    assert [v["user_name"] for v in detail["content_views"]] == ["admin"]
    assert "content_views" not in world["ana"].get(f"/api/transcripts/{world['t']['ana']}").json()


def test_repeat_views_within_ten_minutes_count_once(world, monkeypatch):
    now = datetime.datetime(2026, 12, 2, 10, 0, tzinfo=datetime.timezone.utc)
    monkeypatch.setattr(db_module, "_utc_now_iso", lambda: now.isoformat())
    for _ in range(3):
        world["admin"].get(f"/api/transcripts/{world['t']['ana']}")
    now += datetime.timedelta(minutes=11)
    world["admin"].get(f"/api/transcripts/{world['t']['ana']}")
    assert len(views(world).json()) == 2


def test_purged_conversations_are_not_recorded(world):
    conn = db_module.get_conn()
    conn.execute("UPDATE transcripts SET content = NULL, content_purged_at = ? WHERE id = ?",
                 ("2026-12-01T00:00:00+00:00", world["t"]["ana"]))
    conn.commit()
    conn.close()
    world["admin"].get(f"/api/transcripts/{world['t']['ana']}")
    assert views(world).json() == []


def test_the_log_outlives_the_transcript_and_the_reader_and_goes_with_the_organisation(world):
    switch(world, "ana", "read_content", True)
    world["ana"].get(f"/api/transcripts/{world['t']['ana']}")
    world["admin"].delete(f"/api/transcripts/{world['t']['ana']}")
    conn = db_module.get_conn()
    conn.execute("DELETE FROM users WHERE id = ?", (world["ana_id"],))
    conn.commit()
    conn.close()
    [entry] = views(world).json()
    assert (entry["transcript_id"], entry["filename"], entry["user_name"]) == (None, "ana.txt", "ana")
    db_module.delete_organisation(world["acme"])
    conn = db_module.get_conn()
    assert conn.execute("SELECT COUNT(*) FROM content_views").fetchone()[0] == 0
    conn.close()


def test_only_admins_see_the_log(world):
    assert views(world, world["ana"]).status_code == 403
    assert world["globex_admin"].get(f"/api/organisations/{world['acme']}/content-views").status_code == 404


# --- after the review: counts, ingest duplicates, read_findings everywhere ---------------

def test_counts_only_cover_what_a_team_scoped_member_sees(world):
    assert world["ana"].get(f"/api/organisations/{world['acme']}").json()["transcript_count"] == 1
    assert world["admin"].get(f"/api/organisations/{world['acme']}").json()["transcript_count"] == 5
    teams = {t["name"]: t["transcript_count"] for t in world["ana"].get(f"/api/organisations/{world['acme']}/teams").json()}
    assert teams == {"Sales": 1, "Support": 0}
    # The filter offers only their own team.
    assert [t["name"] for t in world["ana"].get("/api/teams").json()] == ["Sales"]
    assert sorted(t["name"] for t in world["admin"].get("/api/teams").json()) == ["Sales", "Support"]


def test_an_ingest_retry_does_not_reveal_another_teams_transcript(world):
    conn = db_module.get_conn()
    conn.execute("UPDATE transcripts SET external_id = 'ext-1' WHERE id = ?", (world["t"]["ben"],))
    conn.commit()
    conn.close()
    body = {"external_id": "ext-1", "messages": [{"role": "user", "content": "hi"}]}
    refused = world["ana"].post("/api/v1/ingest/transcripts", json=body)
    assert refused.status_code == 409 and "id" not in refused.json()
    assert world["ben"].post("/api/v1/ingest/transcripts", json=body).json()["id"] == world["t"]["ben"]


def test_a_conversation_view_that_cannot_be_recorded_does_not_fail_the_page(world, monkeypatch):
    import sqlite3

    def busy(*args):
        raise sqlite3.OperationalError("database is locked")
    monkeypatch.setattr(db_module, "record_content_view", busy)
    response = world["admin"].get(f"/api/transcripts/{world['t']['ana']}")
    assert response.status_code == 200 and response.json()["content"]
