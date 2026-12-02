# Data retention

How long ShadowLens keeps transcripts, and who decides (issues #17 and #58). The legal reasons are in [`legal_consent.md`](legal_consent.md), section 6: storage limitation, with the most intrusive data going first.

## Two stages

| Stage | What is removed | When |
|---|---|---|
| 1. Content purge | The conversation text, its parsed messages, the raw classifier response, and verdict notes (all of which can quote the conversation) | After the transcript's **retention period** (below), counted from the upload date |
| 2. Record deletion | The whole transcript: findings, metrics, verdicts | After `SHADOWLENS_FINDINGS_RETENTION_DAYS` (default 365), and never before stage 1 |

Findings and metrics outlive the text so that trends and reports keep working without keeping what people wrote.

## Which retention period applies

Each transcript gets the **shorter** of two settings:

1. **The organisation's period**, set by its admins on the Organisation page (Data retention), in days. The organisation is the data controller, so it sets the maximum.
2. **A personal preset** of the employee the transcript is linked to (`1_week`, `1_month` or `1_year`, set with `PUT /api/users/{id}/retention`). It can only shorten the organisation's period, never extend it.

With neither, the **system default** applies: `SHADOWLENS_RETENTION_DEFAULT` (default `1_month`).

| User preset | Organisation | Applies |
|---|---|---|
| none | none | system default |
| none | 90 days | 90 days |
| 1 week | 90 days | 1 week |
| 1 year | 90 days | 90 days |
| 1 year | none | 1 year |

Transcripts sent through the ingestion API without a matching employee (#61) have no preset, so the organisation's period or the default applies. The transcript page shows each transcript's period and where it comes from.

## Organisation settings

- **Who:** any member can see the policy, the next purge and the change history. Only organisation admins can change the period. API keys can do neither.
- **Allowed values:** whole days from `SHADOWLENS_ORG_RETENTION_MIN_DAYS` (default 7) to `SHADOWLENS_ORG_RETENTION_MAX_DAYS` (default 365), or the system default. The page offers 1 week, 2 weeks, 1 month, 3 months, 6 months and 1 year within those bounds.
- **Before a change deletes anything** the page shows how many conversations the next purge will delete, counted as of that purge, and asks for confirmation. This is not only about shortening: a member whose personal setting is longer than the new period (say 1 year, under a new 90-day period) loses text too. Lengthening the period does not bring back text that was already purged.
- **The system default** is always allowed, even if the platform bounds have been changed so that it falls outside them (the backend logs a warning at startup when it does).
- **History:** every change is recorded with who, when, and the old and new period (`retention_changes`). The last 20 are shown.

API:

| Endpoint | Who | |
|---|---|---|
| `GET /api/organisations/{id}/retention` | members | policy, bounds, choices, last and next purge, history |
| `GET /api/organisations/{id}/retention/preview?days=N` | admins | how many conversations the next scheduled purge would delete with N days; without `days`, with the system default |
| `PUT /api/organisations/{id}/retention` | admins | `{"retention_days": N}` or `null` for the system default |

## Schedule

The purge runs when the backend starts and then every `SHADOWLENS_PURGE_INTERVAL_HOURS` (default 24). The time of the last scheduled run is stored, so the page can show the next one (last run + interval). Before the first run it says "when ShadowLens next starts". The time is recorded even when a run fails. Admins can also run the purge at once with `POST /api/retention/purge` (for every organisation); that does not move the schedule, which is why the page says "by … at the latest".

## Settings

| Variable | Default | |
|---|---|---|
| `SHADOWLENS_RETENTION_DEFAULT` | `1_month` | system default period (`1_week`, `1_month`, `1_year`) |
| `SHADOWLENS_ORG_RETENTION_MIN_DAYS` | 7 | shortest period an organisation may choose |
| `SHADOWLENS_ORG_RETENTION_MAX_DAYS` | 365 | longest period an organisation may choose |
| `SHADOWLENS_FINDINGS_RETENTION_DAYS` | 365 | when whole records are deleted |
| `SHADOWLENS_PURGE_INTERVAL_HOURS` | 24 | how often the purge runs |

## Not yet

- Findings retention per organisation (stage 2 is platform-wide).
- Retention per team (with #56).
- A page for personal presets (API only).
