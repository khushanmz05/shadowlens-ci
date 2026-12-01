"""Issue #61: the transcript ingestion API (POST /api/v1/ingest/transcripts)."""
import json

import pytest
from fastapi.testclient import TestClient

from app import api_keys, auth, validation
from app import classify as classify_module
from app import db as db_module
from app.main import app

pytestmark = pytest.mark.real_auth

URL = "/api/v1/ingest/transcripts"
PASSWORD = "a long enough password"
FAKE_RESULT = {
    "privacy_leak": {"flag": False, "probability": 0.05},
    "illegal_request": {"category": "none", "probability": 0.02},
    "usage_quality": {"label": "good", "notes": ""},
    "_classifier_used": "fake",
}
MESSAGES = [
    {"role": "user", "content": "Summarise this contract", "timestamp": "2026-12-01T09:14:00Z"},
    {"role": "assistant", "content": "Here is a summary."},
]
EXPORT = {"mapping": {
    "r": {"parent": None, "children": ["u"], "message": None},
    "u": {"parent": "r", "children": ["a"], "message": {"author": {"role": "user"}, "content": {"parts": ["Summarise this contract"]}}},
    "a": {"parent": "u", "children": [], "message": {"author": {"role": "assistant"}, "content": {"parts": ["Here is a summary."]}}},
}}


def _user(email, name=None):
    return db_module.upsert_user_with_password(email, name or email.split("@")[0], auth.hash_password(PASSWORD))


def signed_in(email):
    client = TestClient(app)
    assert client.post("/api/auth/login", json={"email": email, "password": PASSWORD}).status_code == 200
    return client


def _member(user_id, organisation_id, role="manager"):
    conn = db_module.get_conn()
    conn.execute("INSERT INTO organisation_memberships VALUES (?, ?, ?)", (user_id, organisation_id, role))
    conn.commit()
    conn.close()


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
    ana = _user("Ana@Acme.test", "Ana")
    _member(ana, acme)
    outsider = _user("bob@globex.test", "Bob")
    globex = db_module.create_organisation("Globex", outsider)["id"]
    admin_client = signed_in("admin@acme.test")

    def key(scopes=("transcripts:write",), organisation=acme, client=admin_client):
        response = client.post(f"/api/organisations/{organisation}/api-keys", json={"name": "Collector", "scopes": list(scopes)})
        assert response.status_code == 201, response.text
        return TestClient(app, headers={"Authorization": f"Bearer {response.json()['key']}"})

    return {
        "acme": acme, "globex": globex, "ana": ana, "admin": admin_client, "key": key,
        "globex_admin": signed_in("bob@globex.test"), "classified": classified,
    }


def send(client, **body):
    return client.post(URL, json=body)


def _rows():
    conn = db_module.get_conn()
    try:
        return conn.execute("SELECT id, organisation_id, external_id, source FROM transcripts ORDER BY id").fetchall()
    finally:
        conn.close()


# --- authentication and scope -----------------------------------------------

def test_a_write_key_ingests_into_its_organisation(world):
    response = send(world["key"](), external_id="c-1", source="chatgpt-enterprise", title="Contract summary", messages=MESSAGES)
    assert response.status_code == 201, response.text
    body = response.json()
    assert body["duplicate"] is False and body["external_id"] == "c-1"
    assert body["level"] is not None
    record = db_module.get_transcript(body["id"])
    assert record["organisation_id"] == world["acme"]
    assert record["filename"] == "Contract summary"
    assert _rows() == [(body["id"], world["acme"], "c-1", "chatgpt-enterprise")]


def test_no_key_or_a_read_only_key_is_refused(world):
    assert send(TestClient(app), messages=MESSAGES).status_code == 401
    read_only = send(world["key"](scopes=("transcripts:read",)), messages=MESSAGES)
    assert read_only.status_code == 403 and "transcripts:write" in read_only.json()["detail"]
    assert world["classified"] == [] and _rows() == []


def test_a_signed_in_uploader_can_ingest_into_the_active_organisation(world):
    response = world["admin"].post(URL, json={"messages": MESSAGES}, headers={"X-Organisation-Id": str(world["acme"])})
    assert response.status_code == 201, response.text
    assert db_module.get_transcript(response.json()["id"])["organisation_id"] == world["acme"]


def test_the_ingested_transcript_is_in_the_organisations_dashboard(world):
    created = send(world["key"](), title="Contract summary", messages=MESSAGES).json()
    listed = {t["id"]: t for t in world["admin"].get("/api/transcripts").json()}
    assert listed[created["id"]]["filename"] == "Contract summary"
    assert listed[created["id"]]["level"] is not None
    assert world["globex_admin"].get(f"/api/transcripts/{created['id']}").status_code == 404


# --- payloads ----------------------------------------------------------------

def test_messages_become_entries_and_classifier_text(world):
    body = send(world["key"](), messages=MESSAGES + [{"role": "system", "content": "Be brief"}, {"role": "tool", "content": "search results"}]).json()
    entries = [(e["role"], e["content"]) for e in db_module.list_parsed_entries(body["id"])]
    assert entries == [("User", "Summarise this contract"), ("AI", "Here is a summary."), ("system", "Be brief"), ("tool", "search results")]
    assert world["classified"] == ["User: Summarise this contract\nAI: Here is a summary.\nsystem: Be brief\ntool: search results"]
    assert db_module.get_transcript(body["id"])["usage_metrics"] is not None


def test_a_chatgpt_export_is_read_like_an_uploaded_export(world):
    key = world["key"]()
    ingested = send(key, chatgpt_export=EXPORT).json()
    uploaded = key.post("/api/transcripts", files={"file": ("chat.json", json.dumps(EXPORT).encode(), "application/json")}).json()
    assert world["classified"][0] == world["classified"][1]
    assert [(e["role"], e["content"]) for e in db_module.list_parsed_entries(ingested["id"])] == \
        [(e["role"], e["content"]) for e in db_module.list_parsed_entries(uploaded["id"])]
    assert send(key, chatgpt_export=[EXPORT]).status_code == 201


def test_the_default_title_names_the_source_and_id(world):
    body = send(world["key"](), external_id="c-9", source="copilot", messages=MESSAGES).json()
    assert db_module.get_transcript(body["id"])["filename"] == "copilot c-9"
    body = send(world["key"](), messages=MESSAGES).json()
    assert db_module.get_transcript(body["id"])["filename"].startswith("ingested ")


# --- validation --------------------------------------------------------------

@pytest.mark.parametrize("body, status, words", [
    ({}, 422, "messages or chatgpt_export"),
    ({"messages": MESSAGES, "chatgpt_export": EXPORT}, 422, "messages or chatgpt_export"),
    ({"messages": [{"role": "robot", "content": "hi"}]}, 422, "role"),
    ({"messages": [{"content": "hi"}]}, 422, "role"),
    ({"messages": "hello"}, 422, "messages"),
    ({"messages": MESSAGES, "external_id": "x" * 201}, 422, "external_id"),
    ({"messages": MESSAGES, "external_id": ""}, 422, "external_id"),
    ({"messages": MESSAGES, "source": "s" * 101}, 422, "source"),
    ({"messages": MESSAGES, "employee_email": 5}, 422, "employee_email"),
    ({"messages": MESSAGES, "surprise": 1}, 422, "surprise"),
    ({"messages": [{"role": "user", "content": "hi", "timestamp": "yesterday"}]}, 422, "timestamp"),
    ({"messages": []}, 400, "no readable messages"),
    ({"messages": [{"role": "user", "content": "   "}]}, 400, "no readable messages"),
    ({"chatgpt_export": {"title": "not an export"}}, 400, "ChatGPT export"),
])
def test_invalid_payloads_get_clear_errors_and_are_not_classified(world, body, status, words):
    response = send(world["key"](), **body)
    assert response.status_code == status, response.text
    detail = response.json()["detail"]
    assert isinstance(detail, str) and words.lower() in detail.lower()
    assert world["classified"] == [] and _rows() == []


def test_a_body_that_is_not_json_is_refused(world):
    response = world["key"]().post(URL, content=b"User: hello", headers={"Content-Type": "application/json"})
    assert response.status_code == 400 and "JSON" in response.json()["detail"]
    response = world["key"]().post(URL, content=b"[1, 2]", headers={"Content-Type": "application/json"})
    assert response.status_code == 422


def test_a_body_over_the_size_limit_is_refused(world, monkeypatch):
    monkeypatch.setattr(validation, "MAX_FILE_BYTES", 200)
    response = send(world["key"](), messages=[{"role": "user", "content": "x" * 300}])
    assert response.status_code == 413
    assert world["classified"] == []


# --- idempotency ---------------------------------------------------------------

def test_a_resend_with_the_same_external_id_returns_the_first(world):
    key = world["key"]()
    first = send(key, external_id="c-1", messages=MESSAGES)
    again = send(key, external_id="c-1", messages=[{"role": "user", "content": "something else"}])
    assert first.status_code == 201 and again.status_code == 200
    assert again.json()["duplicate"] is True and again.json()["id"] == first.json()["id"]
    assert len(world["classified"]) == 1 and len(_rows()) == 1
    assert [e["content"] for e in db_module.list_parsed_entries(first.json()["id"])][0] == "Summarise this contract"


def test_the_same_external_id_in_another_organisation_is_its_own(world):
    acme = send(world["key"](), external_id="c-1", messages=MESSAGES).json()
    globex_key = world["key"](organisation=world["globex"], client=world["globex_admin"])
    globex = send(globex_key, external_id="c-1", messages=MESSAGES)
    assert globex.status_code == 201 and globex.json()["id"] != acme["id"]
    assert len(_rows()) == 2


def test_transcripts_without_an_external_id_are_never_duplicates(world):
    key = world["key"]()
    assert send(key, messages=MESSAGES).status_code == 201
    assert send(key, messages=MESSAGES).status_code == 201
    assert len(_rows()) == 2


def test_a_simultaneous_resend_returns_the_existing_one(world, monkeypatch):
    key = world["key"]()
    first = send(key, external_id="c-1", messages=MESSAGES).json()
    # The other request checked before this one stored its row: the unique index decides.
    monkeypatch.setattr(db_module, "find_transcript_by_external_id", lambda organisation_id, external_id: None)
    again = send(key, external_id="c-1", messages=MESSAGES)
    assert again.status_code == 200
    assert again.json()["duplicate"] is True and again.json()["id"] == first["id"]
    assert len(_rows()) == 1


# --- linking the employee ------------------------------------------------------

def test_a_members_email_links_the_transcript_to_them(world):
    body = send(world["key"](), employee_email="  ana@ACME.test ", messages=MESSAGES).json()
    record = db_module.get_transcript(body["id"])
    assert record["uploaded_by_user_id"] == world["ana"]
    assert record["uploaded_by_name"] == "Ana"


@pytest.mark.parametrize("email", ["bob@globex.test", "nobody@acme.test", "not an email"])
def test_other_emails_are_not_linked_or_stored(world, email):
    body = send(world["key"](), employee_email=email, messages=MESSAGES).json()
    record = db_module.get_transcript(body["id"])
    assert record["uploaded_by_user_id"] is None
    assert record["uploaded_by_name"] == "API key Collector"
    conn = db_module.get_conn()
    stored = "\n".join(
        "\n".join(map(str, row))
        for table in ("transcripts", "parsed_entries")
        for row in conn.execute(f"SELECT * FROM {table}").fetchall()
    )
    conn.close()
    assert email not in stored


# --- review fixes ----------------------------------------------------------------

@pytest.mark.parametrize("raw", [
    b'{"messages": [{"role": "user", "content": "hi \\ud800"}]}',
    b'{"title": "\\udfff", "messages": [{"role": "user", "content": "hi"}]}',
])
def test_text_that_is_not_valid_unicode_is_refused_before_classifying(world, raw):
    response = world["key"]().post(URL, content=raw, headers={"Content-Type": "application/json"})
    assert response.status_code == 400 and "Unicode" in response.json()["detail"]
    assert world["classified"] == [] and _rows() == []


def test_a_chunked_body_over_the_limit_is_refused(world, monkeypatch):
    monkeypatch.setattr(validation, "MAX_FILE_BYTES", 200)
    body = json.dumps({"messages": [{"role": "user", "content": "x" * 5000}]}).encode()

    def chunks():
        for start in range(0, len(body), 100):
            yield body[start:start + 100]

    response = world["key"]().post(URL, content=chunks(), headers={"Content-Type": "application/json"})
    assert response.status_code == 413
    assert world["classified"] == []


def test_a_signed_in_caller_is_the_uploader_and_cannot_name_someone_else(world):
    response = world["admin"].post(
        URL, json={"employee_email": "ana@acme.test", "messages": MESSAGES},
        headers={"X-Organisation-Id": str(world["acme"])},
    )
    record = db_module.get_transcript(response.json()["id"])
    assert record["uploaded_by_name"] == "admin"
    assert record["uploaded_by_user_id"] != world["ana"]


@pytest.mark.parametrize("field, value", [
    ("title", "a\nb"), ("title", "a\x00b"), ("source", "s\r\nx"), ("external_id", "x\ty"),
    ("external_id", "   "), ("title", "  "), ("source", ""),
])
def test_control_characters_and_blank_values_are_refused(world, field, value):
    response = send(world["key"](), messages=MESSAGES, **{field: value})
    assert response.status_code == 422, response.text
    assert field in response.json()["detail"]
    assert world["classified"] == []


def test_ids_and_names_are_trimmed(world):
    key = world["key"]()
    first = send(key, external_id=" c-1 ", source=" chatgpt ", title=" Contract ", messages=MESSAGES).json()
    assert send(key, external_id="c-1", messages=MESSAGES).json()["duplicate"] is True
    assert db_module.get_transcript(first["id"])["filename"] == "Contract"
    assert _rows()[0][2:] == ("c-1", "chatgpt")


def test_the_openapi_description_lists_the_answers():
    responses = app.openapi()["paths"][URL]["post"]["responses"]
    assert {"200", "201", "400", "413", "422"} <= set(responses)
