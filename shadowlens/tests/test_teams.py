"""Issue #56: teams inside an organisation."""
import pytest
from fastapi.testclient import TestClient

from app import api_keys, auth, trends
from app import db as db_module
from app.main import app

pytestmark = pytest.mark.real_auth

PASSWORD = "a long enough password"
RESULT = {
    "privacy_leak": {"flag": False, "probability": 0.05},
    "illegal_request": {"category": "none", "probability": 0.02},
    "usage_quality": {"label": "good", "notes": ""},
    "_classifier_used": "fake",
}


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


def transcript(organisation_id, user_id=None, label="good"):
    result = {**RESULT, "usage_quality": {"label": label, "notes": ""}}
    return db_module.save_transcript(
        "t.txt", "User: hello\nAI: hi", result,
        entries=[{"role": "User", "content": "hello"}, {"role": "AI", "content": "hi"}],
        organisation_id=organisation_id, uploaded_by_user_id=user_id,
    )["id"]


def team_of(transcript_id):
    conn = db_module.get_conn()
    row = conn.execute("SELECT team_id FROM transcripts WHERE id = ?", (transcript_id,)).fetchone()
    conn.close()
    return row[0]


@pytest.fixture
def world(tmp_path, monkeypatch):
    monkeypatch.setattr(db_module, "DB_PATH", str(tmp_path / "test.db"))
    monkeypatch.setattr(auth, "_SCRYPT_N", 2**10)
    db_module.init_db()
    auth._failed_logins.clear()
    api_keys.reset_rate_limits()
    admin = _user("admin@acme.test")
    acme = db_module.create_organisation("Acme", admin)["id"]
    ana = _user("ana@acme.test")
    _member(ana, acme)
    ben = _user("ben@acme.test")
    _member(ben, acme)
    other = _user("admin@globex.test")
    globex = db_module.create_organisation("Globex", other)["id"]
    return {
        "acme": acme, "globex": globex, "admin_id": admin, "ana": ana, "ben": ben,
        "admin": signed_in("admin@acme.test"), "manager": signed_in("ana@acme.test"),
        "globex_admin": signed_in("admin@globex.test"),
    }


def teams_url(world, organisation="acme", tail=""):
    return f"/api/organisations/{world[organisation]}/teams{tail}"


def create(world, name, client=None, organisation="acme"):
    return (client or world["admin"]).post(teams_url(world, organisation), json={"name": name})


def assign(world, user_id, team_id, client=None):
    return (client or world["admin"]).put(
        f"/api/organisations/{world['acme']}/members/{user_id}/team", json={"team_id": team_id})


# --- teams -------------------------------------------------------------------------

def test_admins_create_rename_and_delete_teams(world):
    created = create(world, "  Sales   team ")
    assert created.status_code == 201
    team = created.json()
    assert team["name"] == "Sales team" and team["member_count"] == 0 and team["transcript_count"] == 0
    renamed = world["admin"].patch(teams_url(world, tail=f"/{team['id']}"), json={"name": "Sales"})
    assert renamed.status_code == 200 and renamed.json()["name"] == "Sales"
    assert [t["name"] for t in world["manager"].get(teams_url(world)).json()] == ["Sales"]
    assert world["admin"].delete(teams_url(world, tail=f"/{team['id']}")).status_code == 204
    assert world["admin"].get(teams_url(world)).json() == []


@pytest.mark.parametrize("name", ["", "   ", "x" * 61])
def test_team_names_are_1_to_60_characters(world, name):
    assert create(world, name).status_code == 422


def test_team_names_are_unique_per_organisation_ignoring_case(world):
    sales = create(world, "Sales").json()
    assert create(world, "sales").status_code == 409
    other = create(world, "Support").json()
    assert world["admin"].patch(teams_url(world, tail=f"/{other['id']}"), json={"name": "SALES"}).status_code == 409
    assert world["admin"].patch(teams_url(world, tail=f"/{sales['id']}"), json={"name": "SALES"}).status_code == 200
    assert create(world, "Sales", world["globex_admin"], "globex").status_code == 201


def test_only_admins_manage_teams(world):
    team = create(world, "Sales").json()
    assert create(world, "Ops", world["manager"]).status_code == 403
    assert world["manager"].patch(teams_url(world, tail=f"/{team['id']}"), json={"name": "x"}).status_code == 403
    assert world["manager"].delete(teams_url(world, tail=f"/{team['id']}")).status_code == 403
    assert assign(world, world["ben"], team["id"], world["manager"]).status_code == 403


def test_other_organisations_cannot_see_or_touch_teams(world):
    team = create(world, "Sales").json()
    globex = world["globex_admin"]
    assert globex.get(teams_url(world)).status_code == 404
    assert create(world, "x", globex).status_code == 404
    # Reaching Acme's team through Globex's own organisation path is a 404 too.
    assert globex.patch(teams_url(world, "globex", f"/{team['id']}"), json={"name": "x"}).status_code == 404
    assert globex.delete(teams_url(world, "globex", f"/{team['id']}")).status_code == 404
    assert world["admin"].get(teams_url(world)).json()[0]["name"] == "Sales"


def test_api_keys_cannot_reach_team_routes(world):
    created = world["admin"].post(f"/api/organisations/{world['acme']}/api-keys",
                                  json={"name": "k", "scopes": ["transcripts:read", "transcripts:write"]}).json()
    keyed = TestClient(app, headers={"Authorization": f"Bearer {created['key']}"})
    assert keyed.get(teams_url(world)).status_code == 403
    assert keyed.post(teams_url(world), json={"name": "x"}).status_code == 403
    assert keyed.get("/api/teams").status_code == 403


# --- members ---------------------------------------------------------------------------

def test_a_member_has_at_most_one_team(world):
    sales = create(world, "Sales").json()["id"]
    support = create(world, "Support").json()["id"]
    assert assign(world, world["ana"], sales).status_code == 200
    members = assign(world, world["ana"], support).json()
    ana = next(m for m in members if m["user_id"] == world["ana"])
    assert (ana["team_id"], ana["team_name"]) == (support, "Support")
    ben = next(m for m in members if m["user_id"] == world["ben"])
    assert ben["team_id"] is None and ben["team_name"] is None
    members = assign(world, world["ana"], None).json()
    assert next(m for m in members if m["user_id"] == world["ana"])["team_id"] is None


def test_assigning_checks_the_team_and_the_member(world):
    globex_team = create(world, "Sales", world["globex_admin"], "globex").json()["id"]
    assert assign(world, world["ana"], globex_team).status_code == 404
    sales = create(world, "Sales").json()["id"]
    stranger = _user("stranger@x.test")
    assert assign(world, stranger, sales).status_code == 404
    assert assign(world, world["ana"], 99999).status_code == 404


def test_a_first_team_takes_the_members_transcripts_without_one(world):
    sales = create(world, "Sales").json()["id"]
    support = create(world, "Support").json()["id"]
    ana_old = transcript(world["acme"], world["ana"])
    ben_old = transcript(world["acme"], world["ben"])
    assign(world, world["ana"], sales)
    assert team_of(ana_old) == sales and team_of(ben_old) is None
    # Moving later does not rewrite what was already assigned.
    assign(world, world["ana"], support)
    assert team_of(ana_old) == sales


def test_new_transcripts_take_the_uploaders_team_at_upload(world):
    sales = create(world, "Sales").json()["id"]
    support = create(world, "Support").json()["id"]
    assign(world, world["ana"], sales)
    during_sales = transcript(world["acme"], world["ana"])
    assign(world, world["ana"], support)
    during_support = transcript(world["acme"], world["ana"])
    assert team_of(during_sales) == sales and team_of(during_support) == support
    assert team_of(transcript(world["acme"])) is None          # no uploader (API key)
    assert team_of(transcript(world["globex"], world["ana"])) is None   # not her team's organisation


def test_deleting_a_team_or_the_member_leaves_no_team(world):
    sales = create(world, "Sales").json()["id"]
    assign(world, world["ana"], sales)
    assign(world, world["ben"], sales)
    t = transcript(world["acme"], world["ana"])
    assert world["admin"].get(teams_url(world)).json()[0]["member_count"] == 2
    assert world["admin"].get(teams_url(world)).json()[0]["transcript_count"] == 1
    assert world["admin"].delete(f"/api/organisations/{world['acme']}/members/{world['ben']}").status_code == 204
    assert world["admin"].get(teams_url(world)).json()[0]["member_count"] == 1
    world["admin"].delete(teams_url(world, tail=f"/{sales}"))
    assert team_of(t) is None
    members = world["admin"].get(f"/api/organisations/{world['acme']}/members").json()
    assert all(m["team_id"] is None for m in members)


def test_deleting_the_organisation_deletes_its_teams(world):
    create(world, "Sales")
    db_module.delete_organisation(world["acme"])
    conn = db_module.get_conn()
    assert conn.execute("SELECT COUNT(*) FROM teams").fetchone()[0] == 0
    conn.close()


# --- the filter ------------------------------------------------------------------------------

def test_the_team_filter_uses_real_teams(world):
    sales = create(world, "Sales").json()["id"]
    assign(world, world["ana"], sales)
    in_sales = transcript(world["acme"], world["ana"])
    no_team = transcript(world["acme"], world["ben"])
    admin = world["admin"]
    rows = admin.get(f"/api/transcripts?team={sales}").json()
    assert [r["id"] for r in rows] == [in_sales]
    assert (rows[0]["team_id"], rows[0]["team_name"]) == (sales, "Sales")
    assert [r["id"] for r in admin.get("/api/transcripts?team=none").json()] == [no_team]
    assert admin.get("/api/transcripts?team=sales").status_code == 422


def test_the_team_filter_never_reaches_another_organisation(world):
    globex_team = create(world, "Sales", world["globex_admin"], "globex").json()["id"]
    assert world["admin"].get(f"/api/transcripts?team={globex_team}").status_code == 404
    assert world["admin"].get("/api/transcripts?team=99999").status_code == 404


def test_the_team_list_follows_the_active_organisation(world):
    create(world, "Sales")
    create(world, "Ops", world["globex_admin"], "globex")
    both = _user("both@x.test")
    _member(both, world["globex"])
    _member(both, world["acme"])
    # About the active organisation, not team scope (#59): every team in view.
    conn = db_module.get_conn()
    conn.executemany("INSERT INTO member_permissions VALUES (?, ?, 'all_teams', 1)",
                     [(both, world["globex"]), (both, world["acme"])])
    conn.commit()
    conn.close()
    client = signed_in("both@x.test")
    assert sorted(t["name"] for t in client.get("/api/teams").json()) == ["Ops", "Sales"]
    active = client.get("/api/teams", headers={"X-Organisation-Id": str(world["acme"])}).json()
    assert [(t["name"], t["organisation_id"]) for t in active] == [("Sales", world["acme"])]


# --- trends -------------------------------------------------------------------------------------

def test_trends_break_down_by_real_teams(world):
    sales = create(world, "Sales").json()["id"]
    assign(world, world["ana"], sales)
    transcript(world["acme"], world["ana"], "good")
    transcript(world["acme"], world["ana"], "poor")
    transcript(world["acme"], world["ben"], "excellent")
    body = world["admin"].get("/api/trends/usage-quality?group_by=team").json()
    assert body["group_by"] == "team"
    breakdown = body["breakdown"]
    assert [(g["label"], g["total_transcripts"]) for g in breakdown["groups"]] == [("Sales", 2)]
    assert breakdown["unassigned_transcripts"] == 1


def test_organisation_is_its_own_grouping():
    records = [
        {"id": 1, "uploaded_at": "2026-01-05T10:00:00+00:00", "usage_quality_label": "good",
         "organisation_id": 1, "organisation_name": "Acme", "team_id": 7, "team_name": "Sales"},
    ]
    result = trends.compute_usage_quality_trends(records, group_by="organisation")
    assert result["group_by"] == "organisation"
    assert result["breakdown"]["groups"][0]["label"] == "Acme"
    result = trends.compute_usage_quality_trends(records, group_by="team")
    assert result["breakdown"]["groups"][0]["label"] == "Sales"


# --- after the review ------------------------------------------------------------------------------

def test_only_a_first_team_takes_old_transcripts(world):
    sales = create(world, "Sales").json()["id"]
    support = create(world, "Support").json()["id"]
    first = transcript(world["acme"], world["ana"])
    assign(world, world["ana"], sales)                     # first team: takes it
    assert team_of(first) == sales
    world["admin"].delete(teams_url(world, tail=f"/{sales}"))
    assert team_of(first) is None
    assign(world, world["ana"], support)                   # not her first team: history stays
    assert team_of(first) is None
    assign(world, world["ana"], None)
    during_no_team = transcript(world["acme"], world["ana"])
    assign(world, world["ana"], support)
    assert team_of(during_no_team) is None


def test_team_names_fold_case_beyond_ascii(world):
    assert create(world, "Équipe").status_code == 201
    assert create(world, "équipe").status_code == 409
    assert create(world, "STRASSE").status_code == 201
    assert create(world, "straße").status_code == 409


def test_a_team_of_another_organisation_is_refused_at_write_time(world):
    globex_team = create(world, "Sales", world["globex_admin"], "globex").json()["id"]
    with pytest.raises(db_module.TeamNotFound):
        db_module.set_member_team(world["acme"], world["ana"], globex_team)
    with pytest.raises(db_module.TeamNotFound):
        db_module.set_member_team(world["acme"], world["ana"], 99999)


def test_renaming_a_team_deleted_meanwhile_is_404(world, monkeypatch):
    sales = create(world, "Sales").json()["id"]
    real = db_module.rename_team

    def deleted_first(team_id, name):
        db_module.delete_team(team_id)
        return real(team_id, name)

    monkeypatch.setattr(db_module, "rename_team", deleted_first)
    assert world["admin"].patch(teams_url(world, tail=f"/{sales}"), json={"name": "x"}).status_code == 404


def test_team_columns_are_indexed(world):
    conn = db_module.get_conn()
    names = {row[1] for row in conn.execute("SELECT * FROM sqlite_master WHERE type = 'index'")}
    conn.close()
    assert {"transcripts_team", "team_memberships_team"} <= names


def test_teams_of_several_organisations_are_told_apart_in_trends():
    records = [
        {"id": 1, "uploaded_at": "2026-01-05T10:00:00+00:00", "usage_quality_label": "good",
         "organisation_id": 1, "organisation_name": "Acme", "team_id": 7, "team_name": "Sales"},
        {"id": 2, "uploaded_at": "2026-01-05T10:00:00+00:00", "usage_quality_label": "poor",
         "organisation_id": 2, "organisation_name": "Globex", "team_id": 8, "team_name": "Sales"},
    ]
    labels = {g["label"] for g in trends.compute_usage_quality_trends(records, group_by="team")["breakdown"]["groups"]}
    assert labels == {"Acme / Sales", "Globex / Sales"}
    one = trends.compute_usage_quality_trends(records[:1], group_by="team")["breakdown"]["groups"]
    assert one[0]["label"] == "Sales"
