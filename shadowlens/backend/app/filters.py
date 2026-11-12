"""
Query filters for the transcript and incident listings (issue #13).

Filtering happens on the records as stored, using the same rules the rest
of the system already speaks:

  * Severity is a three-tier level using the thresholds from
    `docs/confidence_threshold.md` (flagged >= 0.6, needs_review >= 0.15,
    cleared below), applied to every hazard: the privacy-leak probability
    and the illegal-request probability (when the category is not `none`).
    The worst hazard sets the level (issue #69). It is derived from stored
    probabilities, never invented: a transcript with no known hazard
    probability belongs to no level and matches no severity filter.
  * Date bounds are inclusive and applied to `uploaded_at`. Records with a
    missing or unparseable upload date never match a date range, same rule
    as the trends view (missing data is not zero).
  * `team` is the transcript's organisation id. `category` filters the
    illegal-request classification, where `none` means "no illegal request".

The functions here are pure: records go in, a filtered list comes out, and
the API layer maps `ValueError` to a 422 response.
"""

import datetime

SEVERITIES = ("flagged", "needs_review", "cleared")
ILLEGAL_CATEGORIES = ("none", "fraud", "illegal_content", "policy_violation", "other")

# Zone boundaries from docs/confidence_threshold.md.
FLAG_THRESHOLD = 0.6
REVIEW_THRESHOLD = 0.15


LEVEL_RANK = {"cleared": 0, "needs_review": 1, "flagged": 2}


def _level(probability: float) -> str:
    if probability >= FLAG_THRESHOLD:
        return "flagged"
    if probability >= REVIEW_THRESHOLD:
        return "needs_review"
    return "cleared"


def assess(record: dict) -> dict | None:
    """Level of a transcript, and the hazard and probability that set it.

    Each hazard gets the same thresholds; the worst level wins and, on equal
    levels, privacy leak is reported first. The stored `privacy_leak_flag` is
    authoritative for flagged privacy, so rows flagged by an earlier
    calibration stay flagged. Usage quality is not a hazard. Returns None
    when no hazard probability is known; `hazard` and `confidence` are None
    for cleared transcripts.
    """
    candidates = []  # (level, hazard, probability), privacy first for ties
    privacy = record.get("privacy_leak_prob")
    if record.get("privacy_leak_flag") == 1:
        candidates.append(("flagged", "privacy_leak", privacy))
    elif privacy is not None:
        candidates.append((_level(privacy), "privacy_leak", privacy))

    category = record.get("illegal_request_category")
    illegal = record.get("illegal_request_prob")
    if category not in (None, "", "none") and illegal is not None:
        candidates.append((_level(illegal), str(category), illegal))

    if not candidates:
        return None
    level, hazard, confidence = max(candidates, key=lambda c: LEVEL_RANK[c[0]])
    if level == "cleared":
        return {"level": "cleared", "hazard": None, "confidence": None}
    return {"level": level, "hazard": hazard, "confidence": confidence}


def severity_zone(record: dict) -> str | None:
    """The transcript's level (see `assess`), or None when unknown."""
    assessment = assess(record)
    return assessment["level"] if assessment else None


def parse_date_bound(value, field: str) -> datetime.date | None:
    """Parse an inclusive date bound (`YYYY-MM-DD`) or None when unset."""
    if value is None:
        return None
    text = str(value).strip()
    if not text:
        return None
    try:
        return datetime.date.fromisoformat(text)
    except ValueError:
        raise ValueError(
            f"Invalid {field} date {value!r}. Expected YYYY-MM-DD."
        )


def parse_uploaded_at(value) -> datetime.date | None:
    """Return the calendar date a transcript was uploaded, or None if unknown.

    Tolerates full ISO timestamps (what uploads store) and legacy date-only
    values, mirroring `trends.parse_uploaded_at`.
    """
    if value is None:
        return None
    if isinstance(value, datetime.datetime):
        return value.date()
    text = str(value).strip()
    if not text:
        return None
    try:
        return datetime.datetime.fromisoformat(text.replace("Z", "+00:00")).date()
    except ValueError:
        return datetime.date.fromisoformat(text)


def normalise_category(value) -> str | None:
    """Return a known illegal-request category, or None when unset."""
    if value is None:
        return None
    category = str(value).strip().lower()
    return category if category in ILLEGAL_CATEGORIES else None


def normalise_team(value) -> int | str | None:
    """Accept an organisation id, or the literal 'none' for unassigned records.

    Transcripts stay unassigned until authentication (issue #18) populates the
    organisation link, so the UI needs a way to select that state explicitly.
    """
    if value is None:
        return None
    if isinstance(value, int):
        return value
    text = str(value).strip().lower()
    if not text:
        return None
    if text in ("none", "unassigned"):
        return "none"
    try:
        return int(text)
    except ValueError:
        raise ValueError(
            f"Unknown team {value!r}. Expected an organisation id or 'none'."
        )


def apply_filters(
    records: list[dict],
    from_date: datetime.date | str | None = None,
    to_date: datetime.date | str | None = None,
    severity: str | None = None,
    team: int | None = None,
    category: str | None = None,
) -> list[dict]:
    """Filter transcript records by date range, severity, team and category.

    All bounds are inclusive; unset filters are ignored, so an empty set of
    parameters returns every record unchanged.
    """
    from_bound = parse_date_bound(from_date, "from")
    to_bound = parse_date_bound(to_date, "to")
    if from_bound and to_bound and from_bound > to_bound:
        raise ValueError("The from date must not be after the to date.")

    if severity is not None:
        severity = str(severity).strip().lower()
        if severity not in SEVERITIES:
            raise ValueError(
                f"Unknown severity {severity!r}. Expected one of {SEVERITIES}."
            )

    category_value = normalise_category(category)
    if category is not None and category_value is None:
        raise ValueError(
            f"Unknown category {category!r}. Expected one of {ILLEGAL_CATEGORIES}."
        )

    team_value = normalise_team(team)

    filtered = []
    for record in records:
        if severity is not None and severity_zone(record) != severity:
            continue

        if category_value is not None:
            record_category = record.get("illegal_request_category")
            record_category = (
                str(record_category).strip().lower()
                if record_category is not None
                else None
            )
            if record_category != category_value:
                continue

        if team_value is not None:
            organisation_id = record.get("organisation_id")
            if team_value == "none":
                if organisation_id is not None:
                    continue
            elif organisation_id != team_value:
                continue

        if from_bound is not None or to_bound is not None:
            uploaded = parse_uploaded_at(record.get("uploaded_at"))
            if uploaded is None:
                continue
            if from_bound is not None and uploaded < from_bound:
                continue
            if to_bound is not None and uploaded > to_bound:
                continue

        filtered.append(record)

    return filtered
