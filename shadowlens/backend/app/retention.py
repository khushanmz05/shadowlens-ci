"""Data-retention policy for uploaded transcripts (issue #17).

Two stages, following docs/legal_consent.md (most intrusive data goes first):

1. Content purge: once a transcript is older than its retention period, the
   raw conversation text, its parsed messages and the raw classifier response
   (whose notes may quote the conversation) are removed. Classification
   results and usage metrics are kept so trends and reports still work.
2. Full deletion: after SHADOWLENS_FINDINGS_RETENTION_DAYS (default 365) the
   whole transcript record is deleted.

Which content period applies (issue #58), see effective_period():
- An organisation can set its own period in days, within platform bounds
  (SHADOWLENS_ORG_RETENTION_MIN_DAYS to _MAX_DAYS, default 7 to 365).
- A user can have a personal preset (applied to transcripts linked to them
  through `uploaded_by_user_id`). It can only shorten the organisation's
  period: the organisation, as data controller, sets the maximum.
- With neither, SHADOWLENS_RETENTION_DEFAULT applies (default 1 month).
- A team can have its own period (issue #89). It only ever shortens the
  result of the rules above, the system default included.
"""
import datetime
import logging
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


def org_bounds_from_env() -> tuple[int, int]:
    """Allowed organisation periods; the defaults if the settings make no sense."""
    low = _positive_int_env("SHADOWLENS_ORG_RETENTION_MIN_DAYS", 7)
    high = _positive_int_env("SHADOWLENS_ORG_RETENTION_MAX_DAYS", 365)
    return (low, high) if low <= high else (7, 365)


DEFAULT_PRESET = _default_preset()
ORG_MIN_DAYS, ORG_MAX_DAYS = org_bounds_from_env()
if not ORG_MIN_DAYS <= PRESETS[DEFAULT_PRESET] <= ORG_MAX_DAYS:
    logging.getLogger(__name__).warning(
        "The system default retention (%s days) is outside the range organisations may choose (%s to %s days)",
        PRESETS[DEFAULT_PRESET], ORG_MIN_DAYS, ORG_MAX_DAYS,
    )
# The periods the Organisation page offers; the API takes any whole number in range.
ORG_CHOICES = (7, 14, 30, 90, 180, 365)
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


def default_days() -> int:
    return PRESETS[DEFAULT_PRESET]


def effective_period(
    user_preset: str | None, org_days: int | None, team_days: int | None = None,
) -> tuple[int, str]:
    """(days, source): the shorter of the user's preset and the organisation's
    setting; the system default when neither is set; the team's period when it
    is shorter still. Source is "user", "organisation", "default" or "team"."""
    days, source = _period_without_team(user_preset, org_days)
    return (team_days, "team") if team_days is not None and team_days < days else (days, source)


def _period_without_team(user_preset: str | None, org_days: int | None) -> tuple[int, str]:
    user_days = PRESETS.get(user_preset) if user_preset else None
    if user_days is not None and (org_days is None or user_days < org_days):
        return user_days, "user"
    if org_days is not None:
        return org_days, "organisation"
    return default_days(), "default"


def content_retention_days(
    user_preset: str | None, org_days: int | None = None, team_days: int | None = None,
) -> int:
    return effective_period(user_preset, org_days, team_days)[0]


def record_retention_days(
    user_preset: str | None, org_days: int | None = None, team_days: int | None = None,
) -> int:
    # A record is never deleted before its content would have been purged.
    return max(FINDINGS_RETENTION_DAYS, content_retention_days(user_preset, org_days, team_days))


def expiry_dates(
    uploaded_at: str | None, user_preset: str | None, org_days: int | None = None, team_days: int | None = None,
) -> dict:
    """Return when a transcript's content and whole record expire (ISO strings)."""
    uploaded = parse_timestamp(uploaded_at)
    if uploaded is None:
        return {"content_expires_at": None, "record_expires_at": None}
    return {
        "content_expires_at": (
            uploaded + datetime.timedelta(days=content_retention_days(user_preset, org_days, team_days))
        ).isoformat(),
        "record_expires_at": (
            uploaded + datetime.timedelta(days=record_retention_days(user_preset, org_days, team_days))
        ).isoformat(),
    }


def period_label(days: int) -> str:
    """"1 week", "2 weeks", "1 month", "3 months", "1 year", else "45 days"."""
    named = {7: "1 week", 14: "2 weeks", 30: "1 month", 90: "3 months", 180: "6 months", 365: "1 year"}
    return named.get(days, f"{days} days")


def org_choices() -> list[dict]:
    return [
        {"days": days, "label": period_label(days)}
        for days in ORG_CHOICES
        if ORG_MIN_DAYS <= days <= ORG_MAX_DAYS
    ]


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
