# Transcript & Incident Filters

Issue #13. The transcript listing can be filtered by date range, team,
severity, and illegal-request category. (The separate incidents feed,
`/api/incidents`, was removed in #67: confirmed incidents are
`GET /api/transcripts?verdict=confirmed`.)

## API

The endpoint accepts five optional query parameters:

```
GET /api/transcripts?from=2026-05-01&to=2026-05-31&severity=flagged&team=none&category=fraud
```

| Parameter | Values | Meaning |
|---|---|---|
| `from` | `YYYY-MM-DD` | Inclusive lower bound on `uploaded_at` |
| `to` | `YYYY-MM-DD` | Inclusive upper bound on `uploaded_at` |
| `severity` | `flagged`, `needs_review`, `cleared` | Privacy-leak confidence zone |
| `team` | team id, or `none` | The transcript's team (#56); `none` selects transcripts with no team |
| `category` | `none`, `fraud`, `illegal_content`, `policy_violation`, `other` | Illegal-request classification |

Invalid values return `422`: an unknown severity or category, a date that is
not `YYYY-MM-DD`, a non-numeric team id, or a `from` date after the `to`
date. A team id that is not a team of an organisation in view returns `404`,
so the filter never reaches or confirms another organisation's teams. Unset
parameters are ignored, so an empty query returns everything.

A related endpoint lists the teams of the organisations in view (the active
one) for the dropdown:

```
GET /api/teams   →  [{"id": 3, "organisation_id": 1, "name": "Sales", "member_count": 4, "transcript_count": 12, ...}]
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
severity filter — it is unknown, not clear.

## Teams (issue #56)

A team is a group of members inside an organisation (Sales, Engineering),
not an organisation. Before #56 the filter took an organisation id; with
organisations now separate customers, that would have meant "look at
another customer".

* Admins create teams on the Organisation page and put each member in at
  most one.
* A transcript keeps the team its uploader was in **at upload** (stored in
  `transcripts.team_id`), so moving someone later does not rewrite past
  data. A member's **first** team in the organisation also takes their
  earlier transcripts there that have no team, so existing data is grouped
  straight away. Later changes never touch stored transcripts: after a team
  is deleted, or while someone had no team, their transcripts stay without
  one even if they join another team.
* Team names are unique per organisation, ignoring case, including accents
  and other non-ASCII letters ("Équipe" and "équipe" are the same).
* When several organisations are in view (API clients without the
  `X-Organisation-Id` header), the trends breakdown labels each team with
  its organisation ("Acme / Sales").
* Transcripts without an uploader (API keys with no matched employee) and
  those uploaded before their uploader had a team have no team.
* Deleting a team leaves its members and transcripts with no team.

## Filtering is derived, not stored

`backend/app/filters.py` applies the filters to the stored rows in Python.
No filter column is added to the database and nothing is back-filled: the
same rule set (`SEVERITIES`, `ILLEGAL_CATEGORIES`, the 0.6 / 0.15
thresholds) is defined once in that module, next to the confidence
threshold documentation.

## Frontend

The Transcripts page filters the loaded list in the browser: search, level,
hazard, verdict, team and received dates, all kept in the URL
(`frontend/src/lib/transcriptList.ts`). The Team filter appears once the
organisation has teams. Each row shows the uploader's team at upload next to
their name.

Empty results while filters are active show a dedicated "No transcripts
match these filters" state with a clear button, so an over-narrow filter is
never confused with an empty database.

## Tests

`tests/test_filters.py` covers the zone boundaries (including the
authoritative flag column), inclusive date bounds, undated-record handling,
invalid/inverted date rejection, category and team selection (including
`none`), filter combinations, the `422` responses, and the organisations endpoint.
`tests/test_teams.py` covers teams, members' teams, the team at upload, the
`404` for teams outside the organisation in view, and the trends by team.
