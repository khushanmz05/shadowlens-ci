"""Issue #92: the classification system and its prompts are versioned."""
import hashlib
import json
import pathlib

import pytest

from app import classifier_version as cv
from app import classify, filters
from app import db as db_module

ROOT = pathlib.Path(__file__).resolve().parents[1]
SNAPSHOT = json.loads((ROOT / "tests/fixtures/classifier_requests_2026-12.json").read_text(encoding="utf-8"))
ENV = ("SHADOWLENS_CLASSIFIER_VERSION", "SHADOWLENS_CLASSIFY_CHUNK_CHARS",
       "SHADOWLENS_MAX_CLASSIFY_CHUNKS", "SHADOWLENS_JUDGE_MAX_TOKENS")


@pytest.fixture(autouse=True)
def clean_env(monkeypatch):
    for name in ENV:
        monkeypatch.delenv(name, raising=False)


# --- prompt files ---------------------------------------------------------------------------

def test_every_prompt_file_matches_its_recorded_hash():
    recorded = json.loads((cv.PROMPTS_DIR / "HASHES.json").read_text(encoding="utf-8"))
    files = sorted(str(p.relative_to(cv.PROMPTS_DIR)) for p in cv.PROMPTS_DIR.rglob("v*.*"))
    assert sorted(recorded) == files
    for name, digest in recorded.items():
        actual = hashlib.sha256((cv.PROMPTS_DIR / name).read_bytes()).hexdigest()
        assert actual == digest, f"{name} changed: never edit a prompt version, add a new one (see docs/classifier_versions.md)"


def test_a_changed_prompt_is_caught(tmp_path, monkeypatch):
    for path in cv.PROMPTS_DIR.rglob("*"):
        if path.is_file():
            target = tmp_path / path.relative_to(cv.PROMPTS_DIR)
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(path.read_bytes())
    (tmp_path / "judge/v1.txt").write_text("Something else {transcript}", encoding="utf-8")
    monkeypatch.setattr(cv, "PROMPTS_DIR", tmp_path)
    with pytest.raises(cv.VersionError, match="judge/v1.txt"):
        cv.active()


# --- requests unchanged ---------------------------------------------------------------------

def _capture(monkeypatch):
    sent = {}

    class Stop(Exception):
        pass

    def post(url, **kwargs):
        sent[url] = kwargs["json"]
        raise Stop()
    monkeypatch.setattr(classify, "OPENROUTER_API_KEY", "k")
    monkeypatch.setattr(classify.requests, "post", post)
    for call in (classify.classify_with_jev, classify.classify_with_llm_judge):
        with pytest.raises(Stop):
            call("TRANSCRIPT_PLACEHOLDER")
    return sent


def test_the_requests_are_exactly_todays(monkeypatch):
    # Compared as JSON text, so key order counts too.
    sent = _capture(monkeypatch)
    assert json.dumps(sent[classify.OPENROUTER_CHAT_URL]) == json.dumps(SNAPSHOT["judge_request"])
    assert json.dumps(sent[classify.OPENROUTER_DECISIONS_URL]) == json.dumps(SNAPSHOT["jev_request"])


def test_braces_in_a_transcript_reach_the_judge_untouched(monkeypatch):
    sent = {}
    monkeypatch.setattr(classify, "OPENROUTER_API_KEY", "k")
    monkeypatch.setattr(classify.requests, "post", lambda url, **kw: sent.update(kw["json"]) or (_ for _ in ()).throw(RuntimeError()))
    with pytest.raises(RuntimeError):
        classify.classify_with_llm_judge("hello {x} }} {{ transcript")
    content = sent["messages"][0]["content"]
    assert "hello {x} }} {{ transcript" in content and '"privacy_leak": {"flag"' in content


def test_results_get_a_copy_of_the_configuration(monkeypatch):
    monkeypatch.setattr(classify, "classify_with_jev", _fake_jev)
    result = classify.classify_transcript("User: hi")
    result["_classifier_version"]["config"]["thresholds"]["flag"] = 0.99
    assert cv.active().config["thresholds"]["flag"] == 0.6


# --- the version id -------------------------------------------------------------------------

def test_the_latest_version_and_its_stable_id():
    version = cv.active()
    assert version.name == "2026-12-v1"
    assert version.id == cv.active().id and version.id.startswith("cv-") and len(version.id) == 15
    assert version.id == EXPECTED_ID
    assert version.config["thresholds"] == {"flag": 0.6, "review": 0.15}
    assert version.config["judge"]["model"] == "openai/gpt-4o-mini"
    assert version.config["jev"]["model"] == "typesafe/jev-1.13"


EXPECTED_ID = "cv-6fd96be8eaa5"  # 2026-12-v1; changes only if the configuration does


@pytest.mark.parametrize("name, value", [
    ("SHADOWLENS_CLASSIFY_CHUNK_CHARS", "3000"),
    ("SHADOWLENS_MAX_CLASSIFY_CHUNKS", "4"),
    ("SHADOWLENS_JUDGE_MAX_TOKENS", "500"),
])
def test_an_environment_override_changes_the_id_and_says_so(monkeypatch, name, value):
    base = cv.active()
    monkeypatch.setenv(name, value)
    changed = cv.active()
    assert changed.id != base.id
    assert changed.name == "2026-12-v1 + overrides"


def test_an_override_equal_to_the_default_changes_nothing(monkeypatch):
    base = cv.active()
    monkeypatch.setenv("SHADOWLENS_CLASSIFY_CHUNK_CHARS", "6000")
    assert cv.active().id == base.id and cv.active().name == "2026-12-v1"


def test_any_part_of_the_configuration_changes_the_id():
    base = cv.active()
    for path, value in ((("thresholds", "flag"), 0.7), (("judge", "model"), "x/y"), (("jev", "questions_sha256"), "0" * 64)):
        config = json.loads(json.dumps(base.config))
        config[path[0]][path[1]] = value
        assert cv.config_id(config) != base.id


def test_the_version_is_chosen_by_name_and_an_unknown_name_stops_start_up(monkeypatch):
    monkeypatch.setenv("SHADOWLENS_CLASSIFIER_VERSION", "2026-12-v1")
    assert cv.active().name == "2026-12-v1"
    monkeypatch.setenv("SHADOWLENS_CLASSIFIER_VERSION", "nope")
    with pytest.raises(cv.VersionError, match="nope"):
        cv.check_at_start_up()


def test_filters_use_the_versions_thresholds(monkeypatch):
    assert filters.severity_zone({"privacy_leak_prob": 0.6, "privacy_leak_flag": 0}) == "flagged"
    assert filters.severity_zone({"privacy_leak_prob": 0.15, "privacy_leak_flag": 0}) == "needs_review"
    monkeypatch.setattr(cv, "active", lambda: type("V", (), {"config": {"thresholds": {"flag": 0.9, "review": 0.5}}})())
    assert filters.severity_zone({"privacy_leak_prob": 0.6, "privacy_leak_flag": 0}) == "needs_review"


# --- classification and storage -------------------------------------------------------------

def _fake_jev(chunk):
    return {
        "privacy_leak": {"flag": False, "zone": "cleared", "probability": 0.02},
        "illegal_request": {"category": "none", "probability": 0.9},
        "usage_quality": {"label": "good", "notes": ""},
        "_classifier_used": "jev",
    }


def test_a_classification_carries_its_version(monkeypatch):
    monkeypatch.setattr(classify, "classify_with_jev", _fake_jev)
    result = classify.classify_transcript("User: hi\nAI: hello")
    version = cv.active()
    assert result["_classifier_version"]["id"] == version.id
    assert result["_classifier_version"]["name"] == "2026-12-v1"


@pytest.fixture
def database(tmp_path, monkeypatch):
    monkeypatch.setattr(db_module, "DB_PATH", str(tmp_path / "test.db"))
    db_module.init_db()
    conn = db_module.get_conn()
    conn.execute("INSERT INTO organisations (id, name, created_at) VALUES (1, 'Acme', 'x')")
    conn.commit()
    conn.close()


def test_transcripts_store_their_version_and_the_version_is_recorded_once(database, monkeypatch):
    monkeypatch.setattr(classify, "classify_with_jev", _fake_jev)
    version = cv.active()
    ids = [db_module.save_transcript(f"t{i}.txt", "User: hi", classify.classify_transcript("User: hi"), organisation_id=1)["id"]
           for i in range(2)]
    record = db_module.get_transcript(ids[0])
    assert (record["classifier_version"], record["classifier_version_name"]) == (version.id, "2026-12-v1")
    listed = {r["id"]: r for r in db_module.list_transcripts()}
    assert listed[ids[1]]["classifier_version_name"] == "2026-12-v1"
    conn = db_module.get_conn()
    rows = conn.execute("SELECT id, name, config FROM classifier_versions WHERE id = ?", (version.id,)).fetchall()
    conn.close()
    assert len(rows) == 1 and json.loads(rows[0][2]) == version.config


def test_existing_transcripts_become_legacy_once(database):
    conn = db_module.get_conn()
    conn.execute("INSERT INTO transcripts (filename, content, uploaded_at, organisation_id) VALUES ('old.txt', 'x', 'y', 1)")
    conn.execute("DELETE FROM schema_migrations WHERE name = 'legacy_classifier_version'")
    conn.commit()
    conn.close()
    db_module.init_db()
    old = next(r for r in db_module.list_transcripts() if r["filename"] == "old.txt")
    assert old["classifier_version"] == "legacy"
    assert old["classifier_version_name"] == "legacy (before versioning)"
    conn = db_module.get_conn()
    config = json.loads(conn.execute("SELECT config FROM classifier_versions WHERE id = 'legacy'").fetchone()[0])
    conn.close()
    assert "6,000" in config["note"]


def test_the_backend_refuses_to_start_with_an_unknown_version(monkeypatch, tmp_path):
    from fastapi.testclient import TestClient
    from app.main import app
    monkeypatch.setattr(db_module, "DB_PATH", str(tmp_path / "start.db"))
    monkeypatch.setenv("SHADOWLENS_CLASSIFIER_VERSION", "nope")
    with pytest.raises(cv.VersionError):
        with TestClient(app):
            pass
