# Usage-Quality Trends

The usage-quality trends view shows how stored `usage_quality` classifications
change over time, and optionally breaks the same data down by team or user.

It reads only data that is already stored on each transcript. No value is
estimated, inferred, or back-filled.

## API

```
GET /api/trends/usage-quality?bucket=month&group_by=team
```

| Parameter | Values | Default | Meaning |
|---|---|---|---|
| `bucket` | `day`, `week`, `month` | `month` | Time bucket size. Weeks start on Monday. |
| `group_by` | `none`, `team`, `organisation`, `user` | `none` | Optional breakdown: by team inside the organisation (#56), by organisation (useful when several are in view), or by uploader. |

An unknown value returns `422`.

## Source data

| Column | Use |
|---|---|
| `transcripts.uploaded_at` | Places a transcript in a time bucket |
| `transcripts.usage_quality_label` | The stored classification (`poor` … `excellent`) |
| `transcripts.team_id` | Team breakdown (the uploader's team at upload, #56) |
| `transcripts.organisation_id` | Organisation breakdown |
| `transcripts.uploaded_by_user_id` | User breakdown |

Labels are mapped to a 1–5 score: `poor` 1, `weak` 2, `adequate` 3, `good` 4,
`excellent` 5.

## Response

```jsonc
{
  "bucket": "month",
  "group_by": "team",              // "team", "organisation", "user", or null
  "quality_levels": ["poor", "weak", "adequate", "good", "excellent"],
  "score_scale": { "min": 1, "max": 5, "levels": { "poor": 1, "...": 0 } },
  "summary": {
    "total_transcripts": 14,
    "classified_transcripts": 13,
    "missing_quality": 1,
    "undated_transcripts": 1,
    "average_score": 3.23,          // null when nothing is classified
    "first_period": "2026-05",
    "last_period": "2026-09",
    "data_status": "partial"        // empty | no_classifications | partial | complete
  },
  "periods": [
    {
      "period": "2026-08",
      "label": "August 2026",
      "total_transcripts": 3,
      "classified_transcripts": 2,
      "missing_quality": 1,
      "average_score": 4.5,
      "distribution": { "poor": 0, "weak": 0, "adequate": 0, "good": 1, "excellent": 1 },
      "data_status": "partial"
    }
  ],
  "breakdown": {
    "group_by": "team",
    "available": true,
    "reason": null,                 // explanation when available is false
    "unassigned_transcripts": 1,
    "groups": [
      {
        "key": "1",
        "label": "Support",
        "total_transcripts": 7,
        "classified_transcripts": 7,
        "missing_quality": 0,
        "average_score": 3.14,
        "data_status": "complete",
        "distribution": { "poor": 1, "weak": 1, "adequate": 1, "good": 1, "excellent": 2 },
        "periods": [ /* same shape as top-level periods */ ]
      }
    ]
  }
}
```

`breakdown` is `null` when `group_by=none`.

## Missing data is not zero

This is the rule the view is built around:

| Situation | Reported as |
|---|---|
| No stored label on a transcript | `missing_quality += 1`; `classified_transcripts` unchanged |
| Month/group with no classified transcripts | `average_score: null`, `data_status: "no_classifications"` |
| Month/group where `poor` genuinely has no occurrences | `distribution.poor == 0` |
| Upload date missing or unparseable | `summary.undated_transcripts += 1`, excluded from periods |

So a genuine zero appears as `0` in `distribution`, while unavailable data
appears as `null`/`"Not available"`. A transcript without a classification is
never scored as `poor` and never drags an average down.

## Breakdown availability

Breakdowns depend on the `team_id`, `organisation_id` and
`uploaded_by_user_id` links from the data model. All are nullable (a
transcript has no team until its uploader is in one), so:

* `available: false` and a `reason` string when no transcript carries that
  link, or
* `available: true` with the linked records grouped, plus
  `unassigned_transcripts` for records that have no link.

Unlinked transcripts are still included in the overall trend and summary; they
are only excluded from the grouped breakdown.

## Frontend

`frontend/src/pages/UsageTrends.tsx`, reachable from the sidebar
(**Usage trends**) and from the overview dashboard.

The page offers bucket and breakdown controls, summary cards, a stacked bar
chart per period, a period detail table, and the grouped breakdown table. In
the chart, the hatched grey segment marks transcripts with no classification so
missing data is visible rather than implied.

## Tests

`tests/test_usage_quality_trends.py` covers bucket boundaries, missing versus
zero values, empty datasets, undated transcripts, breakdown availability, team
and user grouping, and the API endpoint.
