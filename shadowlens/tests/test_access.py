"""Issue #18: organisation isolation and admin vs. manager permissions,
exercised with real accounts and sessions (no test-user override)."""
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
    "usage_quality": {"label": "weak", "notes": "pasted a card number"},
    "_classifier_used": "fake",
}


def _user(email, memberships):
    """memberships: list of (organisation_id, role)."""
    user_id = db_module.upsert_user_with_password(email, email.split("@")[0], auth.hash_password(PASSWORD))
    conn = db_module.get_conn()
    for organisation_id, role in memberships:
        conn.execute(
            "INSERT INTO organisation_memberships (user_id, organisation_id, role) VALUES (?, ?, ?)",
            (user_id, organisation_id, role),
        )
        if role == "manager":
            # These tests are about organisations and roles, not team scope
            # (#59, tests/test_permissions.py): managers see every team.
            conn.execute(
                "INSERT INTO member_permissions VALUES (?, ?, 'all_teams', 1)", (user_id, organisation_id)
            )
    conn.commit()
    conn.close()
    return user_id


def _org(name):
    conn = db_module.get_conn()
    org_id = conn.execute(
        "INSERT INTO organisations (name, created_at) VALUES (?, 'x')", (name,)
    ).lastrowid
    conn.commit()
    conn.close()
    return org_id


def _transcript(org_id, filename):
    return db_module.save_transcript(
        filename, "User: my card is 4111\nAI: noted", FLAGGED,
        entries=[{"role": "User", "content": "my card is 4111"}, {"role": "AI", "content": "noted"}],
        organisation_id=org_id,
    )["id"]


@pytest.fixture
def world(tmp_path, monkeypatch):
    monkeypatch.setattr(db_module, "DB_PATH", str(tmp_path / "test.db"))
    # Cheaper scrypt for speed; each hash records its own cost, so login
    # verification is unaffected. Real cost is covered in test_auth.py.
    monkeypatch.setattr(auth, "_SCRYPT_N", 2**10)
    db_module.init_db()
    auth._failed_logins.clear()
    classify_calls = []
    monkeypatch.setattr(
        classify_module, "classify_transcript",
        lambda text: classify_calls.append(text) or FLAGGED,
    )
    acme, globex = _org("Acme"), _org("Globex")
    users = {
        "acme_admin": _user("admin@acme.test", [(acme, "admin")]),
        "acme_manager": _user("manager@acme.test", [(acme, "manager")]),
        "globex_admin": _user("admin@globex.test", [(globex, "admin")]),
        "both": _user("both@test.test", [(acme, "manager"), (globex, "admin")]),
        "nobody": _user("nobody@test.test", []),
    }
    transcripts = {"acme": _transcript(acme, "acme.txt"), "globex": _transcript(globex, "globex.txt")}
    return {"acme": acme, "globex": globex, "users": users, "t": transcripts, "classify_calls": classify_calls}


def client_for(email):
    client = TestClient(app)
    assert client.post("/api/auth/login", json={"email": email, "password": PASSWORD}).status_code == 200
    return client


def _names(response):
    return sorted(record["filename"] for record in response.json())


# --- isolation -------------------------------------------------------------

def test_lists_only_show_own_organisation(world):
    acme = client_for("admin@acme.test")
    globex = client_for("admin@globex.test")

    assert _names(acme.get("/api/transcripts")) == ["acme.txt"]
    assert _names(globex.get("/api/transcripts")) == ["globex.txt"]
    assert [o["name"] for o in acme.get("/api/organisations").json()] == ["Acme"]


def test_member_of_two_organisations_sees_both(world):
    both = client_for("both@test.test")
    assert _names(both.get("/api/transcripts")) == ["acme.txt", "globex.txt"]


def test_user_without_organisation_sees_nothing(world):
    nobody = client_for("nobody@test.test")
    assert nobody.get("/api/transcripts").json() == []
    assert nobody.get("/api/organisations").json() == []


def test_team_filter_cannot_reach_another_organisation(world):
    acme = client_for("admin@acme.test")
    # Teams are inside organisations (#56): an id that is not a team in view is 404.
    assert acme.get(f"/api/transcripts?team={world['globex']}").status_code == 404


def test_trends_only_count_own_organisation(world):
    acme = client_for("admin@acme.test")
    body = acme.get("/api/trends/usage-quality?bucket=month&group_by=organisation").json()
    assert "Globex" not in str(body)
    assert "Acme" in str(body)


@pytest.mark.parametrize("method, path", [
    ("GET", "/api/transcripts/{id}"),
    ("GET", "/api/transcripts/{id}/report.pdf"),
    ("DELETE", "/api/transcripts/{id}"),
])
def test_other_organisations_transcript_is_not_found(world, method, path):
    acme = client_for("admin@acme.test")
    response = acme.request(method, path.format(id=world["t"]["globex"]))
    assert response.status_code == 404
    # Indistinguishable from a transcript that does not exist at all.
    assert response.json() == acme.request(method, path.format(id=99999)).json()


def test_confirmed_incidents_are_scoped(world):
    """Incidents read /api/transcripts?verdict=confirmed: another organisation's never show."""
    db_module.set_verdict(world["t"]["globex"], "confirmed", None, world["users"]["globex_admin"])
    assert _names(client_for("admin@acme.test").get("/api/transcripts?verdict=confirmed")) == []
    assert _names(client_for("admin@globex.test").get("/api/transcripts?verdict=confirmed")) == ["globex.txt"]


def test_pdfs_never_contain_conversation_text_or_verdict_notes(world):
    db_module.set_verdict(world["t"]["acme"], "confirmed", "IBAN DE89 noted", world["users"]["acme_admin"])
    admin = client_for("admin@acme.test")
    for path in ("/api/reports/findings.pdf", f"/api/transcripts/{world['t']['acme']}/report.pdf"):
        pdf = admin.get(path).content  # report_pdf writes uncompressed text (Tj)
        assert pdf.startswith(b"%PDF") and b"4111" not in pdf and b"IBAN" not in pdf


def test_findings_report_is_scoped(world, monkeypatch):
    seen = {}
    from app import report_pdf
    monkeypatch.setattr(
        report_pdf, "build_findings_pdf",
        lambda transcripts: seen.update(t=transcripts) or b"%PDF",
    )
    client_for("admin@acme.test").get("/api/reports/findings.pdf")
    assert [t["filename"] for t in seen["t"]] == ["acme.txt"]


# --- admin vs. manager -----------------------------------------------------

def test_admin_reads_raw_content(world):
    body = client_for("admin@acme.test").get(f"/api/transcripts/{world['t']['acme']}").json()
    assert "4111" in body["content"]
    assert len(body["parsed_entries"]) == 2
    assert body["content_restricted"] is False
    assert body["permissions"]["read_content"] and body["permissions"]["delete"]


def test_manager_sees_findings_but_not_content(world):
    body = client_for("manager@acme.test").get(f"/api/transcripts/{world['t']['acme']}").json()
    assert body["privacy_leak_flag"] == 1 and body["usage_quality_label"] == "weak"
    assert body["content"] is None and body["parsed_entries"] == [] and body["raw_result"] is None
    assert body["content_restricted"] is True
    assert "4111" not in str(body)  # not leaked through any other field either
    assert body["permissions"] == {
        "read_findings": True, "export_reports": True, "upload": True,
        "read_content": False, "review": False, "delete": False,
        "all_teams": True,  # given by this fixture, see _user
        "manage_members": False, "manage_settings": False, "manage_organisation": False,
    }


def test_role_is_per_organisation(world):
    both = client_for("both@test.test")  # manager in Acme, admin in Globex
    assert both.get(f"/api/transcripts/{world['t']['acme']}").json()["content"] is None
    assert "4111" in both.get(f"/api/transcripts/{world['t']['globex']}").json()["content"]
    assert both.delete(f"/api/transcripts/{world['t']['acme']}").status_code == 403
    assert both.delete(f"/api/transcripts/{world['t']['globex']}").status_code == 204


def test_manager_can_export_transcript_pdf(world):
    response = client_for("manager@acme.test").get(f"/api/transcripts/{world['t']['acme']}/report.pdf")
    assert response.status_code == 200


def test_only_admins_delete(world):
    manager = client_for("manager@acme.test")
    assert manager.delete(f"/api/transcripts/{world['t']['acme']}").status_code == 403
    admin = client_for("admin@acme.test")
    assert admin.delete(f"/api/transcripts/{world['t']['acme']}").status_code == 204
    assert admin.get(f"/api/transcripts/{world['t']['acme']}").status_code == 404


def test_only_admins_run_purge(world):
    assert client_for("manager@acme.test").post("/api/retention/purge").status_code == 403
    assert client_for("admin@acme.test").post("/api/retention/purge").status_code == 200


def test_retention_preset_only_by_admin_of_users_organisation(world):
    target = world["users"]["acme_manager"]
    body = {"preset": "1_week"}
    assert client_for("admin@globex.test").put(f"/api/users/{target}/retention", json=body).status_code == 404
    assert client_for("manager@acme.test").put(f"/api/users/{target}/retention", json=body).status_code == 404
    response = client_for("admin@acme.test").put(f"/api/users/{target}/retention", json=body)
    assert response.status_code == 200 and response.json()["retention_preset"] == "1_week"


# --- uploads ---------------------------------------------------------------

FILE = {"file": ("chat.txt", b"User: hi\nAI: hello", "text/plain")}


def test_manager_upload_goes_to_their_organisation(world):
    manager = client_for("manager@acme.test")
    saved = manager.post("/api/transcripts", files=FILE).json()
    record = db_module.get_transcript(saved["id"])
    assert record["organisation_id"] == world["acme"]
    assert record["uploaded_by_user_id"] == world["users"]["acme_manager"]


def test_user_without_organisation_cannot_upload(world):
    response = client_for("nobody@test.test").post("/api/transcripts", files=FILE)
    assert response.status_code == 403
    assert world["classify_calls"] == []  # refused before any classifier call


def test_member_of_several_organisations_must_choose(world):
    both = client_for("both@test.test")
    assert both.post("/api/transcripts", files=FILE).status_code == 400
    saved = both.post("/api/transcripts", files=FILE, data={"organisation_id": str(world["globex"])}).json()
    assert db_module.get_transcript(saved["id"])["organisation_id"] == world["globex"]


def test_cannot_upload_into_foreign_organisation(world):
    acme = client_for("admin@acme.test")
    response = acme.post("/api/transcripts", files=FILE, data={"organisation_id": str(world["globex"])})
    assert response.status_code == 403
    bulk = acme.post(
        "/api/transcripts/bulk",
        files=[("files", FILE["file"])],
        data={"organisation_id": str(world["globex"])},
    )
    assert bulk.status_code == 403
    assert world["classify_calls"] == []


# --- migration -------------------------------------------------------------

def test_unowned_transcripts_assigned_once_only(world):
    conn = db_module.get_conn()
    conn.execute("UPDATE transcripts SET organisation_id = NULL WHERE id = ?", (world["t"]["acme"],))
    conn.commit()
    conn.close()

    db_module.init_db()  # the migration already ran when the DB was created

    assert db_module.get_transcript(world["t"]["acme"])["organisation_id"] is None
