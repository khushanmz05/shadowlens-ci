import sqlite3

import pytest
from fastapi.testclient import TestClient

from app import db as db_module
from app import trends as trends_module
from app.main import app


def _fresh_db(tmp_path, monkeypatch):
    db_path = tmp_path / "trends.db"
    monkeypatch.setattr(db_module, "DB_PATH", str(db_path))
    db_module.init_db()
    return db_path


def _insert_transcript(
    db_path,
    *,
    label="adequate",
    uploaded_at="2026-01-15T09:00:00+00:00",
    organisation_id=None,
    user_id=None,
    filename="transcript.txt",
):
    conn = sqlite3.connect(db_path)
    try:
        conn.execute(
            """
            INSERT INTO transcripts
                (filename, content, uploaded_at, usage_quality_label,
                 organisation_id, uploaded_by_user_id)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                filename,
                "User: hello\nAI: hi",
                uploaded_at,
                label,
                organisation_id,
                user_id,
            ),
        )
        conn.commit()
    finally:
        conn.close()


def _insert_organisation(db_path, name="Support"):
    conn = sqlite3.connect(db_path)
    try:
        cursor = conn.execute(
            "INSERT INTO organisations (name, created_at) VALUES (?, ?)",
            (name, "2026-01-01T00:00:00+00:00"),
        )
        conn.commit()
        return cursor.lastrowid
    finally:
        conn.close()


def _insert_user(db_path, email="ana@example.com", display_name="Ana"):
    conn = sqlite3.connect(db_path)
    try:
        cursor = conn.execute(
            "INSERT INTO users (email, display_name, created_at) VALUES (?, ?, ?)",
            (email, display_name, "2026-01-01T00:00:00+00:00"),
        )
        conn.commit()
        return cursor.lastrowid
    finally:
        conn.close()


def _records(*items):
    return [
        {
            "id": index,
            "uploaded_at": uploaded_at,
            "usage_quality_label": label,
            "organisation_id": None,
            "organisation_name": None,
            "uploaded_by_user_id": None,
            "user_display_name": None,
            "user_email": None,
        }
        for index, (uploaded_at, label) in enumerate(items, start=1)
    ]


def test_month_bucket_aggregates_stored_labels():
    result = trends_module.compute_usage_quality_trends(
        _records(
            ("2026-01-05T10:00:00+00:00", "good"),
            ("2026-01-28T10:00:00+00:00", "poor"),
            ("2026-02-02T10:00:00+00:00", "excellent"),
        ),
        bucket="month",
    )

    assert [period["period"] for period in result["periods"]] == [
        "2026-01",
        "2026-02",
    ]

    january = result["periods"][0]
    assert january["label"] == "January 2026"
    assert january["total_transcripts"] == 2
    assert january["classified_transcripts"] == 2
    assert january["distribution"]["good"] == 1
    assert january["distribution"]["poor"] == 1
    assert january["average_score"] == 2.5
    assert january["data_status"] == "complete"

    assert result["summary"]["total_transcripts"] == 3
    assert result["summary"]["average_score"] == 3.33
    assert result["summary"]["first_period"] == "2026-01"
    assert result["summary"]["last_period"] == "2026-02"


def test_missing_quality_is_not_scored_as_zero():
    result = trends_module.compute_usage_quality_trends(
        _records(
            ("2026-03-04T10:00:00+00:00", None),
            ("2026-03-05T10:00:00+00:00", "good"),
        ),
        bucket="month",
    )

    march = result["periods"][0]
    assert march["total_transcripts"] == 2
    assert march["classified_transcripts"] == 1
    assert march["missing_quality"] == 1
    assert march["average_score"] == 4.0
    assert march["distribution"]["good"] == 1
    assert march["data_status"] == "partial"

    # The unclassified transcript must not be counted as a "poor" result.
    assert march["distribution"]["poor"] == 0


def test_bucket_without_classifications_reports_no_average_not_zero():
    result = trends_module.compute_usage_quality_trends(
        _records(("2026-04-10T10:00:00+00:00", None)),
        bucket="month",
    )

    april = result["periods"][0]
    assert april["average_score"] is None
    assert april["classified_transcripts"] == 0
    assert april["missing_quality"] == 1
    assert april["data_status"] == "no_classifications"

    assert result["summary"]["average_score"] is None
    assert result["summary"]["data_status"] == "no_classifications"


def test_unclassified_labels_are_treated_as_missing_data():
    result = trends_module.compute_usage_quality_trends(
        _records(
            ("2026-04-11T10:00:00+00:00", "unrated"),
            ("2026-04-12T10:00:00+00:00", ""),
        ),
        bucket="month",
    )

    assert result["summary"]["classified_transcripts"] == 0
    assert result["summary"]["missing_quality"] == 2
    assert result["summary"]["average_score"] is None


def test_genuine_zero_distribution_values_are_reported_as_zero():
    result = trends_module.compute_usage_quality_trends(
        _records(
            ("2026-05-02T10:00:00+00:00", "poor"),
            ("2026-05-03T10:00:00+00:00", "poor"),
        ),
        bucket="month",
    )

    may = result["periods"][0]
    assert may["distribution"]["poor"] == 2
    assert may["distribution"]["excellent"] == 0
    assert may["average_score"] == 1.0
    assert may["data_status"] == "complete"


def test_empty_dataset_returns_an_explicit_empty_structure():
    result = trends_module.compute_usage_quality_trends([], bucket="month")

    assert result["periods"] == []
    assert result["summary"]["total_transcripts"] == 0
    assert result["summary"]["average_score"] is None
    assert result["summary"]["first_period"] is None
    assert result["summary"]["last_period"] is None
    assert result["summary"]["data_status"] == "empty"


def test_undated_transcripts_are_reported_but_not_bucketed():
    result = trends_module.compute_usage_quality_trends(
        _records(
            (None, "good"),
            ("not-a-date", "good"),
            ("2026-06-01T10:00:00+00:00", "weak"),
        ),
        bucket="month",
    )

    assert result["summary"]["total_transcripts"] == 3
    assert result["summary"]["undated_transcripts"] == 2
    assert result["summary"]["classified_transcripts"] == 3
    assert len(result["periods"]) == 1
    assert result["periods"][0]["period"] == "2026-06"


def test_week_bucket_starts_on_monday():
    result = trends_module.compute_usage_quality_trends(
        _records(
            ("2026-01-15T10:00:00+00:00", "good"),
            ("2026-01-18T10:00:00+00:00", "weak"),
        ),
        bucket="week",
    )

    assert len(result["periods"]) == 1
    week = result["periods"][0]
    assert week["period"] == "2026-01-12"
    assert week["label"] == "Week of 12 Jan 2026"
    assert week["total_transcripts"] == 2


def test_day_bucket_keeps_separate_days():
    result = trends_module.compute_usage_quality_trends(
        _records(
            ("2026-07-01T08:00:00+00:00", "good"),
            ("2026-07-01T20:00:00+00:00", "good"),
            ("2026-07-02T08:00:00+00:00", "poor"),
        ),
        bucket="day",
    )

    assert [period["period"] for period in result["periods"]] == [
        "2026-07-01",
        "2026-07-02",
    ]
    assert result["periods"][0]["total_transcripts"] == 2
    assert result["periods"][1]["average_score"] == 1.0


def test_team_breakdown_is_unavailable_without_teams():
    result = trends_module.compute_usage_quality_trends(
        _records(("2026-01-05T10:00:00+00:00", "good")),
        bucket="month",
        group_by="team",
    )

    breakdown = result["breakdown"]
    assert result["group_by"] == "team"
    assert breakdown["available"] is False
    assert breakdown["groups"] == []
    assert breakdown["unassigned_transcripts"] == 1
    assert "team" in breakdown["reason"]

    # The overall trend still works even though the breakdown does not.
    assert result["summary"]["total_transcripts"] == 1
    assert len(result["periods"]) == 1


def test_organisation_breakdown_groups_by_organisation_and_counts_unassigned(
    tmp_path, monkeypatch
):
    db_path = _fresh_db(tmp_path, monkeypatch)
    support = _insert_organisation(db_path, "Support")
    sales = _insert_organisation(db_path, "Sales")

    _insert_transcript(db_path, label="good", organisation_id=support)
    _insert_transcript(db_path, label="poor", organisation_id=support)
    _insert_transcript(db_path, label="excellent", organisation_id=sales)
    _insert_transcript(db_path, label="weak")

    result = trends_module.compute_usage_quality_trends(
        db_module.list_usage_trend_records(),
        bucket="month",
        group_by="organisation",
    )

    breakdown = result["breakdown"]
    assert breakdown["available"] is True
    assert breakdown["reason"] is None
    assert breakdown["unassigned_transcripts"] == 1

    groups = {group["label"]: group for group in breakdown["groups"]}
    assert set(groups) == {"Support", "Sales"}
    assert groups["Support"]["total_transcripts"] == 2
    assert groups["Support"]["average_score"] == 2.5
    assert groups["Sales"]["average_score"] == 5.0
    assert result["summary"]["total_transcripts"] == 4


def test_user_breakdown_groups_by_uploader(tmp_path, monkeypatch):
    db_path = _fresh_db(tmp_path, monkeypatch)
    ana = _insert_user(db_path, "ana@example.com", "Ana")
    ben = _insert_user(db_path, "ben@example.com", "Ben")

    _insert_transcript(db_path, label="good", user_id=ana)
    _insert_transcript(db_path, label="adequate", user_id=ana)
    _insert_transcript(db_path, label="poor", user_id=ben)

    result = trends_module.compute_usage_quality_trends(
        db_module.list_usage_trend_records(),
        bucket="month",
        group_by="user",
    )

    groups = {group["label"]: group for group in result["breakdown"]["groups"]}
    assert groups["Ana"]["total_transcripts"] == 2
    assert groups["Ana"]["average_score"] == 3.5
    assert groups["Ben"]["average_score"] == 1.0


def test_group_without_classifications_keeps_a_null_average(tmp_path, monkeypatch):
    db_path = _fresh_db(tmp_path, monkeypatch)
    support = _insert_organisation(db_path, "Support")

    _insert_transcript(db_path, label=None, organisation_id=support)
    _insert_transcript(db_path, label="good", organisation_id=support)

    result = trends_module.compute_usage_quality_trends(
        db_module.list_usage_trend_records(),
        bucket="month",
        group_by="organisation",
    )

    group = result["breakdown"]["groups"][0]
    assert group["missing_quality"] == 1
    assert group["classified_transcripts"] == 1
    assert group["average_score"] == 4.0
    assert group["data_status"] == "partial"


def test_organisation_is_its_own_grouping():
    result = trends_module.compute_usage_quality_trends(
        _records(("2026-01-05T10:00:00+00:00", "good")),
        bucket="month",
        group_by="organisation",
    )

    assert result["group_by"] == "organisation"


def test_unknown_bucket_is_rejected():
    with pytest.raises(ValueError):
        trends_module.compute_usage_quality_trends([], bucket="year")


def test_unknown_grouping_is_rejected():
    with pytest.raises(ValueError):
        trends_module.compute_usage_quality_trends([], group_by="department")


def test_trends_endpoint_returns_stored_results(tmp_path, monkeypatch):
    db_path = _fresh_db(tmp_path, monkeypatch)
    team = _insert_organisation(db_path, "Support")
    _insert_transcript(db_path, label="good", organisation_id=team)

    client = TestClient(app)
    response = client.get("/api/trends/usage-quality?bucket=month&group_by=organisation")

    assert response.status_code == 200
    body = response.json()
    assert body["bucket"] == "month"
    assert body["group_by"] == "organisation"
    assert body["quality_levels"] == list(trends_module.QUALITY_LEVELS)
    assert body["summary"]["total_transcripts"] == 1
    assert body["periods"][0]["distribution"]["good"] == 1
    assert body["breakdown"]["groups"][0]["label"] == "Support"


def test_trends_endpoint_handles_empty_database(tmp_path, monkeypatch):
    _fresh_db(tmp_path, monkeypatch)

    client = TestClient(app)
    response = client.get("/api/trends/usage-quality")

    assert response.status_code == 200
    body = response.json()
    assert body["periods"] == []
    assert body["summary"]["data_status"] == "empty"
    assert body["summary"]["average_score"] is None
    assert body["breakdown"] is None


def test_trends_endpoint_rejects_unknown_bucket(tmp_path, monkeypatch):
    _fresh_db(tmp_path, monkeypatch)

    client = TestClient(app)
    response = client.get("/api/trends/usage-quality?bucket=quarter")

    assert response.status_code == 422


def test_user_breakdown_distribution_includes_undated_transcripts():
    """Each uploader row must add up: the level columns cover every counted transcript (#67 PR 5)."""
    records = _records(("2026-05-03T10:00:00", "good"), (None, "good"), ("not a date", None))
    for record in records:
        record.update(uploaded_by_user_id=7, user_display_name="Ana")
    group = trends_module.compute_usage_quality_trends(records, bucket="month", group_by="user")["breakdown"]["groups"][0]
    assert group["total_transcripts"] == 3
    assert group["distribution"]["good"] == 2
    assert sum(group["distribution"].values()) + group["missing_quality"] == group["total_transcripts"]
