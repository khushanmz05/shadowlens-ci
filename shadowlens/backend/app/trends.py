"""
Usage-quality trends for the ShadowLens admin dashboard.

Aggregates the classification results that are already stored on each
transcript (`usage_quality_label` and `uploaded_at`) into buckets over time.

Two distinctions matter here and are modelled explicitly:

  * A transcript without a stored classification is *missing data*. It is
    counted in `missing_quality` and never treated as a low score.
  * A transcript that was classified as, say, `poor` contributes a genuine
    score of 1. A level with no transcripts is a genuine zero in
    `distribution` and is reported as 0, not as unavailable.

`average_score` is `None` (not 0) whenever a bucket or group contains no
classified transcript, so callers can tell "no data" from "bad data".
"""

import datetime

QUALITY_LEVELS = ("poor", "weak", "adequate", "good", "excellent")
QUALITY_SCORES = {"poor": 1, "weak": 2, "adequate": 3, "good": 4, "excellent": 5}

BUCKETS = ("day", "week", "month")
GROUPINGS = ("none", "team", "organisation", "user")

_MONTHS = (
    "January", "February", "March", "April", "May", "June",
    "July", "August", "September", "October", "November", "December",
)


def normalise_group_by(group_by: str | None) -> str | None:
    """Return the canonical grouping name, or None for no grouping.

    `team` groups by the teams inside an organisation (#56); `organisation`
    groups by organisation, which matters when several are in view.
    """
    if group_by is None:
        return None

    value = str(group_by).strip().lower()
    if value in ("", "none"):
        return None
    if value == "team":
        return "team"
    if value in ("organisation", "organization"):
        return "organisation"
    if value == "user":
        return "user"
    raise ValueError(
        f"Unknown group_by {group_by!r}. Expected one of {GROUPINGS}."
    )


def normalise_bucket(bucket: str) -> str:
    value = str(bucket).strip().lower()
    if value not in BUCKETS:
        raise ValueError(
            f"Unknown bucket {bucket!r}. Expected one of {BUCKETS}."
        )
    return value


def normalise_label(value) -> str | None:
    """Return a known quality level, or None when the label is missing/unknown."""
    if value is None:
        return None
    label = str(value).strip().lower()
    return label if label in QUALITY_SCORES else None


def parse_uploaded_at(value) -> datetime.datetime | None:
    """Parse a stored upload timestamp, tolerating legacy date-only values."""
    if value is None:
        return None
    if isinstance(value, datetime.datetime):
        moment = value
    else:
        text = str(value).strip()
        if not text:
            return None
        try:
            moment = datetime.datetime.fromisoformat(text.replace("Z", "+00:00"))
        except ValueError:
            return None

    if moment.tzinfo is not None:
        moment = moment.astimezone(datetime.timezone.utc)
    return moment


def bucket_key(moment: datetime.datetime, bucket: str) -> str:
    day = moment.date()
    if bucket == "day":
        return day.isoformat()
    if bucket == "week":
        monday = day - datetime.timedelta(days=day.weekday())
        return monday.isoformat()
    return f"{day.year:04d}-{day.month:02d}"


def bucket_label(key: str, bucket: str) -> str:
    if bucket == "month":
        year_text, month_text = key.split("-")
        return f"{_MONTHS[int(month_text) - 1]} {year_text}"

    day = datetime.date.fromisoformat(key)
    short_month = _MONTHS[day.month - 1][:3]
    if bucket == "day":
        return f"{day.day} {short_month} {day.year}"
    return f"Week of {day.day} {short_month} {day.year}"


def _empty_distribution() -> dict:
    return {level: 0 for level in QUALITY_LEVELS}


def _new_period() -> dict:
    return {
        "total_transcripts": 0,
        "classified_transcripts": 0,
        "missing_quality": 0,
        "score_total": 0,
        "distribution": _empty_distribution(),
    }


def _data_status(total: int, classified: int) -> str:
    """Explain what a bucket contains, so callers can avoid showing 0 as a score."""
    if total == 0:
        return "empty"
    if classified == 0:
        return "no_classifications"
    if classified < total:
        return "partial"
    return "complete"


def _finish_period(key: str, period: dict, bucket: str) -> dict:
    classified = period["classified_transcripts"]
    return {
        "period": key,
        "label": bucket_label(key, bucket),
        "total_transcripts": period["total_transcripts"],
        "classified_transcripts": classified,
        "missing_quality": period["missing_quality"],
        "average_score": (
            round(period["score_total"] / classified, 2)
            if classified
            else None
        ),
        "distribution": dict(period["distribution"]),
        "data_status": _data_status(period["total_transcripts"], classified),
    }


def _aggregate(records: list[dict], bucket: str) -> dict:
    periods: dict[str, dict] = {}
    summary = {
        "total_transcripts": 0,
        "classified_transcripts": 0,
        "missing_quality": 0,
        "undated_transcripts": 0,
        "score_total": 0,
        "distribution": _empty_distribution(),
    }

    for record in records:
        summary["total_transcripts"] += 1
        label = normalise_label(record.get("usage_quality_label"))
        moment = parse_uploaded_at(record.get("uploaded_at"))

        if label is None:
            summary["missing_quality"] += 1
        else:
            summary["classified_transcripts"] += 1
            summary["score_total"] += QUALITY_SCORES[label]
            summary["distribution"][label] += 1

        if moment is None:
            # Counted in the summary but never invented into a period.
            summary["undated_transcripts"] += 1
            continue

        key = bucket_key(moment, bucket)
        period = periods.setdefault(key, _new_period())
        period["total_transcripts"] += 1
        if label is None:
            period["missing_quality"] += 1
        else:
            period["classified_transcripts"] += 1
            period["score_total"] += QUALITY_SCORES[label]
            period["distribution"][label] += 1

    ordered_keys = sorted(periods)
    finished = [_finish_period(key, periods[key], bucket) for key in ordered_keys]

    classified = summary["classified_transcripts"]
    return {
        "periods": finished,
        # Every counted transcript, dated or not, so a group's level columns add up.
        "distribution": summary["distribution"],
        "summary": {
            "total_transcripts": summary["total_transcripts"],
            "classified_transcripts": classified,
            "missing_quality": summary["missing_quality"],
            "undated_transcripts": summary["undated_transcripts"],
            "average_score": (
                round(summary["score_total"] / classified, 2)
                if classified
                else None
            ),
            "first_period": ordered_keys[0] if ordered_keys else None,
            "last_period": ordered_keys[-1] if ordered_keys else None,
            "data_status": _data_status(
                summary["total_transcripts"], classified
            ),
        },
    }


def _group_identity(record: dict, group_by: str):
    if group_by == "team":
        group_id = record.get("team_id")
        return group_id, record.get("team_name") or (f"Team {group_id}" if group_id is not None else None)

    if group_by == "organisation":
        group_id = record.get("organisation_id")
        label = (
            record.get("organisation_name")
            or (f"Organisation {group_id}" if group_id is not None else None)
        )
        return group_id, label

    group_id = record.get("uploaded_by_user_id")
    label = (
        record.get("user_display_name")
        or record.get("user_email")
        or (f"User {group_id}" if group_id is not None else None)
    )
    return group_id, label


def _build_breakdown(records: list[dict], bucket: str, group_by: str) -> dict:
    if group_by == "team":
        id_field = "team_id"
        subject = "team"
    elif group_by == "organisation":
        id_field = "organisation_id"
        subject = "organisation"
    else:
        id_field = "uploaded_by_user_id"
        subject = "uploader"

    linked = [record for record in records if record.get(id_field) is not None]

    breakdown = {
        "group_by": group_by,
        "available": bool(linked),
        "reason": None,
        "unassigned_transcripts": len(records) - len(linked),
        "groups": [],
    }

    if not linked:
        article = "an" if subject[0] in "aeiou" else "a"
        breakdown["reason"] = (
            f"No transcript in this workspace is linked to {article} {subject}, "
            f"so {group_by} breakdowns are unavailable. Trends above still use "
            "every stored classification."
        )
        return breakdown

    # Teams of several organisations in view can share a name: say whose.
    several_organisations = group_by == "team" and len(
        {record.get("organisation_id") for record in linked}
    ) > 1

    buckets: dict[tuple, list[dict]] = {}
    labels: dict[tuple, str] = {}
    for record in linked:
        group_id, label = _group_identity(record, group_by)
        if several_organisations and label and record.get("organisation_name"):
            label = f"{record['organisation_name']} / {label}"
        key = (str(group_id), label or str(group_id))
        buckets.setdefault(key, []).append(record)
        labels.setdefault(key, label or str(group_id))

    groups = []
    for key, group_records in buckets.items():
        aggregate = _aggregate(group_records, bucket)
        groups.append({
            "key": key[0],
            "label": labels[key],
            "total_transcripts": aggregate["summary"]["total_transcripts"],
            "classified_transcripts": aggregate["summary"]["classified_transcripts"],
            "missing_quality": aggregate["summary"]["missing_quality"],
            "average_score": aggregate["summary"]["average_score"],
            "data_status": aggregate["summary"]["data_status"],
            "distribution": aggregate["distribution"],
            "periods": aggregate["periods"],
        })

    groups.sort(key=lambda group: (-group["total_transcripts"], group["label"].lower()))
    breakdown["groups"] = groups
    return breakdown


def compute_usage_quality_trends(
    records: list[dict],
    bucket: str = "month",
    group_by: str | None = "none",
) -> dict:
    """Aggregate stored usage-quality classifications into trends.

    `records` are transcript rows containing `uploaded_at` and
    `usage_quality_label`, plus the optional team/user link columns returned
    by `db.list_usage_trend_records()`.
    """
    bucket = normalise_bucket(bucket)
    grouping = normalise_group_by(group_by)

    aggregate = _aggregate(records, bucket)

    return {
        "bucket": bucket,
        "group_by": grouping,
        "quality_levels": list(QUALITY_LEVELS),
        "score_scale": {"min": 1, "max": 5, "levels": dict(QUALITY_SCORES)},
        "summary": aggregate["summary"],
        "periods": aggregate["periods"],
        "breakdown": (
            _build_breakdown(records, bucket, grouping)
            if grouping is not None
            else None
        ),
    }
