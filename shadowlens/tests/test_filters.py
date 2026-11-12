import datetime

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app import db as db_module
from app import filters


# ---------------------------------------------------------------------------
# Pure filter helpers
# ---------------------------------------------------------------------------

def _record(**overrides):
    base = {
        "id": 1,
        "filename": "t.txt",
        "uploaded_at": "2026-05-10T12:00:00+00:00",
        "privacy_leak_flag": 0,
        "privacy_leak_prob": 0.05,
        "illegal_request_category": "none",
        "illegal_request_prob": 0.02,
        "usage_quality_label": "adequate",
        "organisation_id": None,
        "organisation_name": None,
    }
    return {**base, **overrides}


def test_severity_zone_boundaries():
    assert filters.severity_zone(_record()) == "cleared"
    assert filters.severity_zone(_record(privacy_leak_prob=0.14)) == "cleared"
    assert filters.severity_zone(_record(privacy_leak_prob=0.15)) == "needs_review"
    assert filters.severity_zone(_record(privacy_leak_prob=0.59)) == "needs_review"
    assert filters.severity_zone(_record(privacy_leak_prob=0.6)) == "flagged"
    assert filters.severity_zone(_record(privacy_leak_prob=None)) is None


def test_severity_zone_flag_column_is_authoritative():
    # A flagged row keeps its zone even if the stored probability drifted.
    assert filters.severity_zone(_record(privacy_leak_flag=1, privacy_leak_prob=0.05)) == "flagged"


def test_date_bounds_are_inclusive():
    records = [
        _record(id=1, uploaded_at="2026-05-09T23:00:00+00:00"),
        _record(id=2, uploaded_at="2026-05-10T00:00:00+00:00"),
        _record(id=3, uploaded_at="2026-05-11T00:00:00+00:00"),
    ]
    result = filters.apply_filters(records, from_date="2026-05-10", to_date="2026-05-10")
    assert [record["id"] for record in result] == [2]


def test_date_filter_excludes_undated_records():
    records = [_record(id=1), _record(id=2, uploaded_at="   ")]
    result = filters.apply_filters(records, from_date="2026-01-01")
    assert [record["id"] for record in result] == [1]


def test_invalid_and_inverted_date_bounds_rejected():
    with pytest.raises(ValueError):
        filters.apply_filters([_record()], from_date="10/05/2026")
    with pytest.raises(ValueError):
        filters.apply_filters([_record()], from_date="2026-06-01", to_date="2026-05-01")


def test_severity_filter_matches_only_that_zone():
    records = [
        _record(id=1, privacy_leak_flag=1, privacy_leak_prob=0.95),
        _record(id=2, privacy_leak_prob=0.3),
        _record(id=3, privacy_leak_prob=0.05),
        _record(id=4, privacy_leak_prob=None),
    ]
    by_zone = {
        severity: [record["id"] for record in filters.apply_filters(records, severity=severity)]
        for severity in filters.SEVERITIES
    }
    assert by_zone == {"flagged": [1], "needs_review": [2], "cleared": [3]}


def test_unknown_severity_rejected():
    with pytest.raises(ValueError):
        filters.apply_filters([_record()], severity="banana")


def test_category_filter_and_unknown_category_rejected():
    records = [
        _record(id=1, illegal_request_category="fraud"),
        _record(id=2, illegal_request_category="None"),
        _record(id=3, illegal_request_category=None),
    ]
    assert [r["id"] for r in filters.apply_filters(records, category="none")] == [2]
    assert [r["id"] for r in filters.apply_filters(records, category="fraud")] == [1]
    assert [r["id"] for r in filters.apply_filters(records, category="other")] == []
    with pytest.raises(ValueError):
        filters.apply_filters(records, category="harassment")


def test_team_filter_matches_organisation_and_excludes_unassigned():
    records = [
        _record(id=1, organisation_id=1, organisation_name="Support"),
        _record(id=2, organisation_id=2, organisation_name="Finance"),
        _record(id=3, organisation_id=None),
    ]
    assert [r["id"] for r in filters.apply_filters(records, team=1)] == [1]
    assert [r["id"] for r in filters.apply_filters(records, team=99)] == []


def test_team_filter_none_selects_unassigned_records():
    records = [
        _record(id=1, organisation_id=1),
        _record(id=2, organisation_id=None),
    ]
    assert [r["id"] for r in filters.apply_filters(records, team="none")] == [2]
    assert [r["id"] for r in filters.apply_filters(records, team="unassigned")] == [2]
    with pytest.raises(ValueError):
        filters.apply_filters(records, team="marketing")


def test_filters_combine():
    records = [
        _record(id=1, privacy_leak_flag=1, privacy_leak_prob=0.9,
                illegal_request_category="fraud", organisation_id=1,
                uploaded_at="2026-05-10T08:00:00+00:00"),
        _record(id=2, privacy_leak_flag=1, privacy_leak_prob=0.9,
                illegal_request_category="fraud", organisation_id=2,
                uploaded_at="2026-05-10T08:00:00+00:00"),
        _record(id=3, privacy_leak_prob=0.05, illegal_request_category="none",
                organisation_id=1, uploaded_at="2026-05-10T08:00:00+00:00"),
    ]
    result = filters.apply_filters(
        records,
        from_date="2026-05-10",
        severity="flagged",
        team=1,
        category="fraud",
    )
    assert [record["id"] for record in result] == [1]


def test_no_filters_returns_everything():
    records = [_record(id=1), _record(id=2)]
    assert filters.apply_filters(records) == records


# ---------------------------------------------------------------------------
# API endpoints
# ---------------------------------------------------------------------------

def _seed_transcript(
    *,
    filename="t.txt",
    uploaded_at=None,
    flag=0,
    prob=0.05,
    category="none",
    category_prob=0.02,
    quality="adequate",
    organisation_id=None,
):
    conn = db_module.get_conn()
    try:
        conn.execute(
            """
            INSERT INTO transcripts
                (filename, content, uploaded_at, privacy_leak_flag,
                 privacy_leak_prob, illegal_request_category,
                 illegal_request_prob, usage_quality_label, classifier_used,
                 organisation_id)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                filename,
                "User: hi\nAI: hello",
                uploaded_at
                or datetime.datetime(
                    2026, 5, 10, 12, 0, tzinfo=datetime.timezone.utc
                ).isoformat(),
                flag,
                prob,
                category,
                category_prob,
                quality,
                "test",
                organisation_id,
            ),
        )
        conn.commit()
    finally:
        conn.close()


def _seed_organisation(name):
    conn = db_module.get_conn()
    try:
        cur = conn.execute(
            "INSERT INTO organisations (name, created_at) VALUES (?, ?)",
            (name, datetime.datetime(2026, 5, 1, tzinfo=datetime.timezone.utc).isoformat()),
        )
        conn.commit()
        return cur.lastrowid
    finally:
        conn.close()


def test_transcripts_endpoint_filters(tmp_path, monkeypatch):
    monkeypatch.setattr(db_module, "DB_PATH", str(tmp_path / "test.db"))
    db_module.init_db()
    support = _seed_organisation("Support")
    ops = _seed_organisation("Ops")

    _seed_transcript(filename="flagged.txt", flag=1, prob=0.9,
                     category="fraud", category_prob=0.8, organisation_id=support)
    _seed_transcript(filename="review.txt", prob=0.3, organisation_id=ops)
    _seed_transcript(filename="clear.txt", prob=0.05, organisation_id=ops)
    _seed_transcript(filename="old.txt", uploaded_at="2026-01-05T00:00:00+00:00",
                     prob=0.05, organisation_id=ops)

    client = TestClient(app)

    resp = client.get("/api/transcripts")
    assert resp.status_code == 200
    assert len(resp.json()) == 4
    assert all("organisation_id" in record for record in resp.json())

    resp = client.get("/api/transcripts?severity=flagged")
    assert [record["filename"] for record in resp.json()] == ["flagged.txt"]

    resp = client.get("/api/transcripts?from=2026-05-01")
    assert len(resp.json()) == 3

    resp = client.get(f"/api/transcripts?team={support}")
    assert [record["filename"] for record in resp.json()] == ["flagged.txt"]
    assert resp.json()[0]["organisation_name"] == "Support"

    resp = client.get("/api/transcripts?category=none")
    assert [record["filename"] for record in resp.json()] == ["old.txt", "clear.txt", "review.txt"]


def test_incidents_endpoint_filters(tmp_path, monkeypatch):
    monkeypatch.setattr(db_module, "DB_PATH", str(tmp_path / "test.db"))
    db_module.init_db()
    support = _seed_organisation("Support")
    ops = _seed_organisation("Ops")

    _seed_transcript(filename="flagged.txt", flag=1, prob=0.9,
                     category="fraud", category_prob=0.8, organisation_id=support)
    _seed_transcript(filename="review.txt", prob=0.3, organisation_id=ops)
    _seed_transcript(filename="clear.txt", prob=0.05, organisation_id=ops)

    client = TestClient(app)

    resp = client.get("/api/incidents")
    assert resp.status_code == 200
    assert len(resp.json()) == 2

    resp = client.get("/api/incidents?severity=needs_review")
    assert [record["filename"] for record in resp.json()] == ["review.txt"]

    # The feed only holds flagged / needs_review rows by construction.
    resp = client.get("/api/incidents?severity=cleared")
    assert resp.status_code == 200
    assert resp.json() == []

    resp = client.get(f"/api/incidents?team={support}")
    assert [record["filename"] for record in resp.json()] == ["flagged.txt"]


def test_filter_validation_errors_return_422(tmp_path, monkeypatch):
    monkeypatch.setattr(db_module, "DB_PATH", str(tmp_path / "test.db"))
    db_module.init_db()
    client = TestClient(app)

    assert client.get("/api/transcripts?from=10/05/2026").status_code == 422
    assert client.get("/api/transcripts?severity=banana").status_code == 422
    assert client.get("/api/transcripts?category=bogus").status_code == 422
    assert client.get("/api/transcripts?team=notanumber").status_code == 422
    assert client.get("/api/transcripts?from=2026-06-01&to=2026-05-01").status_code == 422

    assert client.get("/api/incidents?severity=banana").status_code == 422


def test_organisations_endpoint(tmp_path, monkeypatch):
    monkeypatch.setattr(db_module, "DB_PATH", str(tmp_path / "test.db"))
    db_module.init_db()
    client = TestClient(app)

    resp = client.get("/api/organisations")
    assert resp.status_code == 200
    # The default test user is admin of the test organisation only.
    assert [org["name"] for org in resp.json()] == ["Test Org"]

    _seed_organisation("Finance")
    _seed_organisation("Support")
    resp = client.get("/api/organisations")
    assert [org["name"] for org in resp.json()] == ["Finance", "Support", "Test Org"]
    assert all(set(org) == {"id", "name"} for org in resp.json())


# ---------------------------------------------------------------------------
# Levels count every hazard (issue #69)
# ---------------------------------------------------------------------------

def test_assess_fraud_raises_level_without_privacy():
    a = filters.assess(_record(privacy_leak_prob=0.05, illegal_request_category="fraud", illegal_request_prob=0.91))
    assert a == {"level": "flagged", "hazard": "fraud", "confidence": 0.91}


def test_assess_illegal_needs_review():
    a = filters.assess(_record(privacy_leak_prob=0.05, illegal_request_category="other", illegal_request_prob=0.42))
    assert a == {"level": "needs_review", "hazard": "other", "confidence": 0.42}


def test_assess_category_none_never_counts():
    a = filters.assess(_record(privacy_leak_prob=0.05, illegal_request_category="none", illegal_request_prob=0.99))
    assert a["level"] == "cleared"


def test_assess_worst_level_wins():
    a = filters.assess(_record(privacy_leak_prob=0.3, illegal_request_category="fraud", illegal_request_prob=0.8))
    assert (a["level"], a["hazard"]) == ("flagged", "fraud")


def test_assess_tie_shows_privacy_first():
    a = filters.assess(_record(privacy_leak_prob=0.7, illegal_request_category="fraud", illegal_request_prob=0.9))
    assert (a["hazard"], a["confidence"]) == ("privacy_leak", 0.7)


def test_assess_cleared_has_no_hazard():
    assert filters.assess(_record()) == {"level": "cleared", "hazard": None, "confidence": None}


def test_assess_unknown_privacy_uses_illegal_or_none():
    assert filters.assess(_record(privacy_leak_prob=None)) is None
    a = filters.assess(_record(privacy_leak_prob=None, illegal_request_category="fraud", illegal_request_prob=0.7))
    assert a["level"] == "flagged"


def test_assess_illegal_without_probability_is_ignored():
    a = filters.assess(_record(illegal_request_category="fraud", illegal_request_prob=None))
    assert a["level"] == "cleared"


def test_assess_privacy_flag_forces_flagged():
    a = filters.assess(_record(privacy_leak_flag=1, privacy_leak_prob=0.05))
    assert (a["level"], a["hazard"], a["confidence"]) == ("flagged", "privacy_leak", 0.05)


def test_severity_filter_includes_fraud_only_transcripts():
    fraud = _record(id=2, illegal_request_category="fraud", illegal_request_prob=0.91)
    assert [r["id"] for r in filters.apply_filters([_record(), fraud], severity="flagged")] == [2]
