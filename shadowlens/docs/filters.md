# Transcript & Incident Filters

Issue #13. The transcripts and incidents listings can be filtered by date
range, team, severity, and illegal-request category, both at the API and in
the dashboard.

## API

Both endpoints accept the same five optional query parameters:

```
GET /api/transcripts?from=2026-05-01&to=2026-05-31&severity=flagged&team=none&category=fraud
GET /api/incidents?...same parameters...
```

| Parameter | Values | Meaning |
|---|---|---|
| `from` | `YYYY-MM-DD` | Inclusive lower bound on `uploaded_at` |
| `to` | `YYYY-MM-DD` | Inclusive upper bound on `uploaded_at` |
| `severity` | `flagged`, `needs_review`, `cleared` | Privacy-leak confidence zone |
| `team` | organisation id, or `none` | Team link; `none` selects unassigned transcripts |
| `category` | `none`, `fraud`, `illegal_content`, `policy_violation`, `other` | Illegal-request classification |

Invalid values return `422`: an unknown severity or category, a date that is
not `YYYY-MM-DD`, a non-numeric team id, or a `from` date after the `to`
date. Unset parameters are ignored, so an empty query returns everything.

A related endpoint lists all known teams for the dashboard's dropdown:

```
GET /api/organisations   →  [{"id": 1, "name": "Support"}, ...]
```

## Severity is the privacy zone

Severity reuses the three-tier decision from `docs/confidence_threshold.md`
rather than inventing a new scale:

| Zone | Rule | Derived from |
|---|---|---|
| `flagged` | stored `privacy_leak_flag = 1`, or probability ≥ 0.6 | The flag column is authoritative |
| `needs_review` | probability 0.15 – 0.6 and not flagged | Stored probability |
| `cleared` | probability < 0.15 and not flagged | Stored probability |

A transcript with no stored probability belongs to no zone and matches no
severity filter — it is unknown, not clear. On the incidents feed every row
is `flagged` or `needs_review` by construction, so `severity=cleared` there
matches nothing.

## Team filtering before authentication

Transcripts only get an `organisation_id` when the upload flow sets one,
and that does not happen until access control (issue #18) exists. The team
filter therefore degrades gracefully:

* Every transcript is currently "no team (unassigned)", so `team=none`
  selects all of them and a specific team id selects none.
* The dropdown always offers *No team (unassigned)*; real teams appear in
  the list as organisations are created.
* The UI shows a hint explaining this instead of looking broken.

This mirrors how the trends view (issue #12) reports breakdowns as
unavailable when the links are missing.

## Filtering is derived, not stored

`backend/app/filters.py` applies the filters to the stored rows in Python.
No filter column is added to the database and nothing is back-filled: the
same rule set (`SEVERITIES`, `ILLEGAL_CATEGORIES`, the 0.6 / 0.15
thresholds) is defined once in that module, next to the confidence
threshold documentation.

## Frontend

A shared `FilterBar` component (`frontend/src/components/FilterBar.tsx`)
renders date pickers, the severity/category/team selects, a "Clear (n)"
button, and the team hint. The Transcripts and Incidents pages re-fetch
from the API whenever a filter changes; the filename search on the
Transcripts page still runs client-side on top of the filtered result.

Empty results while filters are active show a dedicated "No records match
these filters" state with a clear button, so an over-narrow filter is never
confused with an empty database.

## Tests

`tests/test_filters.py` covers the zone boundaries (including the
authoritative flag column), inclusive date bounds, undated-record handling,
invalid/inverted date rejection, category and team selection (including
`none`), filter combinations, the `422` responses, the incidents feed's
`cleared` behaviour, and the organisations endpoint.
