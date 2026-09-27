from fastapi.testclient import TestClient
from app.main import app
from app import db as db_module
from app import classify as classify_module


def _fresh_db(tmp_path, monkeypatch):
    monkeypatch.setattr(db_module, "DB_PATH", str(tmp_path / "test.db"))
    db_module.init_db()


def test_health(tmp_path, monkeypatch):
    _fresh_db(tmp_path, monkeypatch)
    client = TestClient(app)
    resp = client.get("/api/health")
    assert resp.status_code == 200
    assert resp.json() == {"status": "ok"}


def test_upload_and_list(tmp_path, monkeypatch):
    _fresh_db(tmp_path, monkeypatch)

    fake_result = {
        "privacy_leak": {"flag": False, "probability": 0.05},
        "illegal_request": {"category": "none", "probability": 0.02},
        "usage_quality": {"label": "adequate", "notes": ""},
        "_classifier_used": "fake",
    }
    monkeypatch.setattr(classify_module, "classify_transcript", lambda text: fake_result)

    client = TestClient(app)
    resp = client.post(
        "/api/transcripts",
        files={"file": ("test.txt", b"User: hello\nAI: hi there", "text/plain")},
    )
    assert resp.status_code == 200
    assert resp.json()["usage_quality"]["label"] == "adequate"

    resp2 = client.get("/api/transcripts")
    assert resp2.status_code == 200
    assert len(resp2.json()) == 1


def test_upload_empty_file_rejected(tmp_path, monkeypatch):
    _fresh_db(tmp_path, monkeypatch)
    client = TestClient(app)
    resp = client.post(
        "/api/transcripts",
        files={"file": ("empty.txt", b"   ", "text/plain")},
    )
    assert resp.status_code == 400