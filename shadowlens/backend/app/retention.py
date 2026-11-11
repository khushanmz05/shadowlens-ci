"""Data-retention policy for uploaded transcripts (issue #17).

Two stages, following docs/legal_consent.md (most intrusive data goes first):

1. Content purge: once a transcript is older than its retention period, the
   raw conversation text, its parsed messages and the raw classifier response
   (whose notes may quote the conversation) are removed. Classification
   results and usage metrics are kept so trends and reports still work.
2. Full deletion: after SHADOWLENS_FINDINGS_RETENTION_DAYS (default 365) the
   whole transcript record is deleted.

The retention period is one of three presets. Each user can have their own
preset (applied to transcripts linked to them through `uploaded_by_user_id`);
everyone else gets SHADOWLENS_RETENTION_DEFAULT (default 1 month).
"""
import datetime
import os

PRESETS = {
    "1_week": 7,
    "1_month": 30,
    "1_year": 365,
}
PRESET_LABELS = {
    "1_week": "1 week",
    "1_month": "1 month",
    "1_year": "1 year",
}


def _default_preset() -> str:
    value = os.environ.get("SHADOWLENS_RETENTION_DEFAULT", "1_month")
    return value if value in PRESETS else "1_month"


def _positive_int_env(name: str, default: int) -> int:
    try:
        value = int(os.environ.get(name, default))
    except ValueError:
        return default
    return value if value > 0 else default


DEFAULT_PRESET = _default_preset()
FINDINGS_RETENTION_DAYS = _positive_int_env("SHADOWLENS_FINDINGS_RETENTION_DAYS", 365)
PURGE_INTERVAL_HOURS = _positive_int_env("SHADOWLENS_PURGE_INTERVAL_HOURS", 24)


def now() -> datetime.datetime:
    return datetime.datetime.now(datetime.timezone.utc)


def parse_timestamp(value: str | None) -> datetime.datetime | None:
    if not value:
        return None
    try:
        parsed = datetime.datetime.fromisoformat(value)
    except ValueError:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=datetime.timezone.utc)
    return parsed


def effective_preset(user_preset: str | None) -> str:
    return user_preset if user_preset in PRESETS else DEFAULT_PRESET


def content_retention_days(user_preset: str | None) -> int:
    return PRESETS[effective_preset(user_preset)]


def record_retention_days(user_preset: str | None) -> int:
    # A record is never deleted before its content would have been purged.
    return max(FINDINGS_RETENTION_DAYS, content_retention_days(user_preset))


def expiry_dates(uploaded_at: str | None, user_preset: str | None) -> dict:
    """Return when a transcript's content and whole record expire (ISO strings)."""
    uploaded = parse_timestamp(uploaded_at)
    if uploaded is None:
        return {"content_expires_at": None, "record_expires_at": None}
    return {
        "content_expires_at": (
            uploaded + datetime.timedelta(days=content_retention_days(user_preset))
        ).isoformat(),
        "record_expires_at": (
            uploaded + datetime.timedelta(days=record_retention_days(user_preset))
        ).isoformat(),
    }


def policy() -> dict:
    return {
        "presets": [
            {"id": key, "label": PRESET_LABELS[key], "days": days}
            for key, days in PRESETS.items()
        ],
        "default_preset": DEFAULT_PRESET,
        "findings_retention_days": FINDINGS_RETENTION_DAYS,
        "purge_interval_hours": PURGE_INTERVAL_HOURS,
    }
