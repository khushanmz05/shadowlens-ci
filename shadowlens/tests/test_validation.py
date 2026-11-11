import json

import pytest
from fastapi.testclient import TestClient

from app import classify as classify_module
from app import db as db_module
from app import validation
from app.main import app
from app.validation import UploadValidationError, validate_upload

FAKE_RESULT = {
    "privacy_leak": {"flag": False, "probability": 0.05},
    "illegal_request": {"category": "none", "probability": 0.02},
    "usage_quality": {"label": "adequate", "notes": ""},
    "_classifier_used": "fake",
}

CHATGPT_EXPORT = json.dumps({
    "mapping": {
        "a": {"message": {"author": {"role": "user"}, "content": {"parts": ["hello"]}}},
    }
}).encode()


def _status(filename, raw, **kwargs):
    with pytest.raises(UploadValidationError) as error:
        validate_upload(filename, raw, **kwargs)
    return error.value.status, error.value.message


# --- validate_upload -------------------------------------------------------

def test_plain_text_is_accepted():
    assert validate_upload("chat.txt", b"User: hi\nAI: hello") == "text"


def test_json_is_detected():
    assert validate_upload("export.JSON", b'{"mapping": {}}') == "json"


def test_utf8_bom_is_accepted():
    assert validate_upload("chat.txt", "﻿User: café".encode("utf-8-sig")) == "text"


@pytest.mark.parametrize("filename", ["notes.pdf", "chat.docx", "README", "", None, "chat.txt.exe"])
def test_unsupported_extension_rejected(filename):
    status, message = _status(filename, b"User: hi")
    assert status == 415
    assert ".txt or .json" in message


def test_empty_file_rejected_with_400():
    status, message = _status("empty.txt", b"  \n ")
    assert status == 400
    assert message == "File is empty or contained no readable messages"


def test_oversized_file_rejected(monkeypatch):
    monkeypatch.setattr(validation, "MAX_FILE_BYTES", 10)
    status, message = _status("big.txt", b"x" * 11, size=3 * 1024 * 1024)
    assert status == 413
    assert "3 MB" in message and "limit is 10 bytes" in message


def test_file_at_exact_limit_accepted(monkeypatch):
    monkeypatch.setattr(validation, "MAX_FILE_BYTES", 10)
    assert validate_upload("ok.txt", b"x" * 10) == "text"


@pytest.mark.parametrize("raw, label", [
    (b"%PDF-1.7 ...", "PDF"),
    (b"PK\x03\x04 rest", "ZIP"),
    (b"\x89PNG\r\n\x1a\n", "PNG"),
])
def test_binary_renamed_to_txt_rejected(raw, label):
    status, message = _status("renamed.txt", raw)
    assert status == 415
    assert label in message


def test_utf16_text_rejected():
    status, message = _status("chat.txt", "User: hi".encode("utf-16"))
    assert status == 415
    assert "UTF-16" in message


def test_non_utf8_text_rejected():
    status, message = _status("chat.txt", "User: café".encode("latin-1"))
    assert status == 415
    assert "UTF-8" in message


def test_invalid_json_rejected_with_position():
    status, message = _status("export.json", b'{"mapping": ')
    assert status == 415
    assert "not valid JSON" in message and "line 1" in message


def test_file_count_limit(monkeypatch):
    monkeypatch.setattr(validation, "MAX_BULK_FILES", 2)
    validation.check_file_count(2)
    with pytest.raises(UploadValidationError) as error:
        validation.check_file_count(3)
    assert error.value.status == 413


@pytest.mark.parametrize("value, expected", [("5", 5), ("0", 2), ("-1", 2), ("abc", 2)])
def test_env_limits_fall_back_on_bad_values(monkeypatch, value, expected):
    monkeypatch.setenv("SHADOWLENS_TEST_LIMIT", value)
    assert validation._positive_int_env("SHADOWLENS_TEST_LIMIT", 2) == expected


# --- API -------------------------------------------------------------------

@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(db_module, "DB_PATH", str(tmp_path / "test.db"))
    db_module.init_db()
    calls = []

    def fake_classify(text):
        calls.append(text)
        return FAKE_RESULT

    monkeypatch.setattr(classify_module, "classify_transcript", fake_classify)
    test_client = TestClient(app)
    test_client.classify_calls = calls
    return test_client


def test_upload_limits_endpoint(client):
    body = client.get("/api/upload-limits").json()
    assert body == {
        "max_file_bytes": validation.MAX_FILE_BYTES,
        "max_bulk_files": validation.MAX_BULK_FILES,
        "allowed_extensions": [".txt", ".json"],
    }


def test_single_upload_rejects_unsupported_type_before_classifying(client):
    response = client.post("/api/transcripts", files={"file": ("scan.pdf", b"%PDF-1.4", "application/pdf")})
    assert response.status_code == 415
    assert client.classify_calls == []


def test_single_upload_rejects_oversized_file(client, monkeypatch):
    monkeypatch.setattr(validation, "MAX_FILE_BYTES", 16)
    response = client.post("/api/transcripts", files={"file": ("big.txt", b"User: " + b"x" * 64, "text/plain")})
    assert response.status_code == 413
    assert "16 bytes" in response.json()["detail"]
    assert client.classify_calls == []


def test_valid_chatgpt_export_still_uploads(client):
    response = client.post("/api/transcripts", files={"file": ("export.json", CHATGPT_EXPORT, "application/json")})
    assert response.status_code == 200
    assert len(client.classify_calls) == 1


def test_bulk_upload_reports_validation_errors_per_file(client):
    response = client.post(
        "/api/transcripts/bulk",
        files=[
            ("files", ("good.txt", b"User: hi\nAI: hello", "text/plain")),
            ("files", ("photo.png", b"\x89PNG\r\n", "image/png")),
            ("files", ("broken.json", b"{oops", "application/json")),
        ],
    )
    assert response.status_code == 200
    body = response.json()
    assert [item["filename"] for item in body["uploaded"]] == ["good.txt"]
    assert [(e["filename"], e["status"]) for e in body["errors"]] == [
        ("photo.png", 415),
        ("broken.json", 415),
    ]
    assert len(client.classify_calls) == 1


def test_bulk_upload_rejects_too_many_files(client, monkeypatch):
    monkeypatch.setattr(validation, "MAX_BULK_FILES", 2)
    response = client.post(
        "/api/transcripts/bulk",
        files=[("files", (f"f{i}.txt", b"User: hi", "text/plain")) for i in range(3)],
    )
    assert response.status_code == 413
    assert "maximum is 2" in response.json()["detail"]
    assert client.classify_calls == []
