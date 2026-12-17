"""Issue #89: a retention period per team."""
import sqlite3

import pytest
from fastapi.testclient import TestClient

from app import db as db_module
from app import retention
from app.main import app
from test_org_retention import NOW, _member, _user, purged, transcript, world  # noqa: F401

pytestmark = pytest.mark.real_auth


@pytest.fixture
def acme(world):  # noqa: F811
    """Acme with two teams; Sue is in Support, Dan in none."""
    sue, dan = _user("sue@acme.test"), _user("dan@acme.test")
    for user_id in (sue, dan):
        _member(user_id, world["acme"])
    support = db_module.create_team(world["acme"], "Support")["id"]
    sales = db_module.create_team(world["acme"], "Sales")["id"]
    db_module.set_member_team(world["acme"], sue, support)
    return {**world, "id": world["acme"], "support": support, "sales": sales, "sue": sue, "dan": dan}


def org_days(acme, days):
    response = acme["admin"].put(f"/api/organisations/{acme['id']}/retention", json={"retention_days": days})
    assert response.status_code == 200


def team_url(acme, team="support", tail="", organisation="acme"):
    return f"/api/organisations/{acme[organisation]}/teams/{acme[team]}/retention{tail}"


def set_team(acme, days, team="support", client=None):
    return (client or acme["admin"]).put(team_url(acme, team), json={"retention_days": days})


def preview(acme, days=None, team="support", client=None):
    query = "" if days is None else f"?days={days}"
    return (client or acme["admin"]).get(team_url(acme, team, "/preview" + query))


def history(acme):
    return acme["manager"].get(f"/api/organisations/{acme['id']}/retention").json()["history"]


def in_team(transcript_id, team_id):
    conn = db_module.get_conn()
    conn.execute("UPDATE transcripts SET team_id = ? WHERE id = ?", (team_id, transcript_id))
    conn.commit()
    conn.close()
    return transcript_id


# --- which period applies ----------------------------------------------------------

@pytest.mark.parametrize("preset, organisation, team, expected", [
    (None, 90, 7, (7, "team")),
    (None, 30, 90, (30, "organisation")),   # a team can only make it stricter
    (None, None, 7, (7, "team")),
    (None, None, 90, (30, "default")),      # also against the system default
    ("1_week", 90, 14, (7, "user")),
    ("1_year", None, 90, (90, "team")),
    ("1_year", 90, 14, (14, "team")),
    (None, 30, 30, (30, "organisation")),
    ("1_week", None, 7, (7, "user")),
])
def test_the_shortest_period_applies(world, preset, organisation, team, expected):  # noqa: F811
    assert retention.effective_period(preset, organisation, team) == expected


def test_the_purge_uses_the_team_period(acme):
    org_days(acme, 90)
    assert set_team(acme, 7).status_code == 200
    support = transcript(acme["id"], 10, acme["sue"])
    recent = transcript(acme["id"], 5, acme["sue"])
    no_team = transcript(acme["id"], 10, acme["dan"])
    by_key = in_team(transcript(acme["id"], 10), acme["support"])   # no uploader, as with an API key
    db_module.purge_expired(NOW)
    assert [purged(t) for t in (support, recent, no_team, by_key)] == [True, False, False, True]


def test_moving_a_member_does_not_change_stored_transcripts(acme):
    org_days(acme, 90)
    set_team(acme, 7)
    stored = transcript(acme["id"], 10, acme["sue"])
    db_module.set_member_team(acme["id"], acme["sue"], acme["sales"])
    db_module.purge_expired(NOW)
    assert purged(stored)


def test_a_longer_team_period_starts_to_apply_when_the_organisation_allows_it(acme):
    stored = transcript(acme["id"], 1, acme["sue"])
    set_team(acme, 60)
    org_days(acme, 30)
    assert db_module.get_transcript(stored)["retention_days"] == 30
    org_days(acme, 365)
    record = db_module.get_transcript(stored)
    assert (record["retention_days"], record["retention_source"]) == (60, "team")


def test_the_transcript_names_the_team(acme):
    set_team(acme, 7)
    stored = transcript(acme["id"], 1, acme["sue"])
    record = acme["admin"].get(f"/api/transcripts/{stored}").json()
    assert (record["retention_days"], record["retention_source"], record["team_name"]) == (7, "team", "Support")
    expires = retention.parse_timestamp(record["content_expires_at"])
    assert (expires - retention.parse_timestamp(record["uploaded_at"])).days == 7
    other = acme["admin"].get(f"/api/transcripts/{transcript(acme['id'], 1, acme['dan'])}").json()
    assert (other["retention_source"], other["team_name"]) == ("default", None)


def test_upgrade_keeps_periods_and_history(acme):
    org_days(acme, 90)
    conn = sqlite3.connect(db_module.DB_PATH)
    conn.execute("ALTER TABLE teams DROP COLUMN retention_days")
    conn.execute("ALTER TABLE retention_changes DROP COLUMN team_name")
    conn.commit()
    conn.close()
    db_module.init_db()
    db_module.init_db()
    assert db_module.get_organisation_retention(acme["id"]) == 90
    assert [(h["new_days"], h["team_name"]) for h in history(acme)] == [(90, None)]
    assert db_module.get_team(acme["support"])["retention_days"] is None


# --- setting it --------------------------------------------------------------------

def test_admins_set_change_and_clear_a_team_period(acme):
    org_days(acme, 90)
    for days, effective in ((7, 7), (14, 14), (None, 90)):
        response = set_team(acme, days)
        assert response.status_code == 200
        team = response.json()
        assert (team["name"], team["retention_days"], team["effective_retention_days"]) == ("Support", days, effective)


def test_managers_get_403_other_organisations_404_and_api_keys_403(acme):
    created = acme["admin"].post(f"/api/organisations/{acme['id']}/api-keys",
                                 json={"name": "k", "scopes": ["transcripts:read", "transcripts:write"]}).json()
    keyed = TestClient(app, headers={"Authorization": f"Bearer {created['key']}"})
    joining = f"/api/organisations/{acme['id']}/members/{acme['dan']}/team/preview?team_id={acme['support']}"
    for client, status in ((acme["manager"], 403), (acme["globex_admin"], 404), (keyed, 403)):
        assert set_team(acme, 7, client=client).status_code == status
        assert preview(acme, 7, client=client).status_code == status
        assert client.get(joining).status_code == status
    # Acme's team under Globex's own address.
    globex = acme["globex_admin"]
    assert globex.put(team_url(acme, organisation="globex"), json={"retention_days": 7}).status_code == 404
    assert globex.get(team_url(acme, organisation="globex", tail="/preview?days=7")).status_code == 404
    assert db_module.get_team(acme["support"])["retention_days"] is None


@pytest.mark.parametrize("value", [6, 366, 0, -7, "7", 7.5])
def test_out_of_range_is_422(acme, value):
    assert set_team(acme, value).status_code == 422
    assert preview(acme, 6).status_code == 422


def test_the_team_list_shows_the_periods(acme):
    org_days(acme, 30)
    db_module.create_team(acme["id"], "Zeta")
    set_team(acme, 7)
    set_team(acme, 90, "sales")
    teams = acme["manager"].get(f"/api/organisations/{acme['id']}/teams").json()
    assert [(t["name"], t["retention_days"], t["effective_retention_days"]) for t in teams] == [
        ("Sales", 90, 30), ("Support", 7, 7), ("Zeta", None, 30),
    ]


def test_a_team_deleted_meanwhile_is_404(acme, monkeypatch):
    real = db_module.get_team(acme["support"])
    db_module.delete_team(acme["support"], acme["admin_id"])
    assert set_team(acme, 7).status_code == 404
    monkeypatch.setattr("app.main._team_of", lambda organisation_id, team_id: real)   # deleted after the check
    assert set_team(acme, 7).status_code == 404


# --- previews ----------------------------------------------------------------------

def test_the_team_preview_counts_only_that_team(acme):
    for days_old in (3, 10, 20, 40):
        transcript(acme["id"], days_old, acme["sue"])
    transcript(acme["id"], 20, acme["dan"])
    db_module.purge_expired(NOW)            # the 40-day-old one goes now (30-day default)
    assert preview(acme, 7).json() == {"days": 7, "conversations_to_delete": 2}
    assert preview(acme, 14).json()["conversations_to_delete"] == 1
    assert preview(acme).json() == {"days": None, "conversations_to_delete": 0}
    assert preview(acme, 7, "sales").json()["conversations_to_delete"] == 0


def test_the_organisation_preview_respects_team_periods(acme):
    org_days(acme, 365)
    set_team(acme, 14)
    transcript(acme["id"], 20, acme["sue"])   # goes with any organisation period
    transcript(acme["id"], 20, acme["dan"])
    url = f"/api/organisations/{acme['id']}/retention/preview?days="
    assert acme["admin"].get(url + "90").json()["conversations_to_delete"] == 1
    assert acme["admin"].get(url + "7").json()["conversations_to_delete"] == 2


def test_previews_count_as_of_the_next_scheduled_purge(acme, monkeypatch):
    monkeypatch.setattr(retention, "PURGE_INTERVAL_HOURS", 24)
    db_module.record_scheduled_purge(NOW)
    transcript(acme["id"], 6.5, acme["sue"])
    assert preview(acme, 7).json()["conversations_to_delete"] == 1


def test_the_preview_equals_what_the_purge_then_deletes(acme):
    org_days(acme, 90)
    week = _user("week@acme.test", "1_week")
    _member(week, acme["id"])
    db_module.set_member_team(acme["id"], week, acme["support"])
    stored = [transcript(acme["id"], days_old, acme["sue"]) for days_old in (3, 10, 20, 80)]
    stored.append(transcript(acme["id"], 10, week))   # a personal preset of 1 week
    promised = preview(acme, 14).json()["conversations_to_delete"]
    set_team(acme, 14)
    db_module.purge_expired(retention.now())
    assert promised == sum(purged(t) for t in stored) == 3


def test_joining_a_first_team_previews_what_it_deletes(acme):
    members = f"/api/organisations/{acme['id']}/members"

    def joining(user, team="support"):
        return acme["admin"].get(f"{members}/{acme[user]}/team/preview?team_id={acme[team]}")

    set_team(acme, 7)
    for days_old in (3, 10, 20, 40):          # the 40-day-old one goes anyway
        transcript(acme["id"], days_old, acme["dan"])
    in_team(transcript(acme["id"], 10, acme["dan"]), acme["sales"])
    assert joining("dan").json() == {"conversations_to_delete": 2}
    assert joining("dan", "sales").json() == {"conversations_to_delete": 0}
    set_team(acme, 7, "sales")
    in_team(transcript(acme["id"], 10, acme["sue"]), None)
    assert joining("sue", "sales").json() == {"conversations_to_delete": 0}   # not their first team
    assert acme["admin"].get(f"{members}/9999/team/preview?team_id={acme['support']}").status_code == 404
    assert acme["admin"].get(f"{members}/{acme['dan']}/team/preview?team_id=9999").status_code == 404


# --- history -----------------------------------------------------------------------

def test_history_names_the_team(acme):
    set_team(acme, 7)
    set_team(acme, 7)                         # no change: not recorded
    org_days(acme, 90)
    acme["admin"].patch(f"/api/organisations/{acme['id']}/teams/{acme['support']}", json={"name": "Helpdesk"})
    set_team(acme, 14)
    entries = history(acme)
    assert [(h["team_name"], h["old_days"], h["new_days"]) for h in entries] == [
        ("Helpdesk", 7, 14), (None, None, 90), ("Support", None, 7),
    ]
    assert all(h["changed_by_name"] == "admin" for h in entries)


def test_deleting_a_team_lifts_its_period_and_records_it(acme):
    org_days(acme, 90)
    set_team(acme, 7)
    stored = transcript(acme["id"], 10, acme["sue"])
    for team in ("support", "sales"):
        assert acme["admin"].delete(f"/api/organisations/{acme['id']}/teams/{acme[team]}").status_code == 204
    latest = history(acme)[0]
    assert (latest["team_name"], latest["old_days"], latest["new_days"]) == ("Support", 7, None)
    assert latest["changed_by_name"] == "admin"
    assert len(history(acme)) == 3            # Sales had no period: nothing to record
    db_module.purge_expired(NOW)
    assert not purged(stored)
