# ShadowLens

ShadowLens is an AI-usage audit platform for reviewing conversation
transcripts. It classifies transcripts for privacy leakage, illegal or
policy-violating requests, and usage quality, then presents the results in a
professional admin dashboard.

The project currently contains a FastAPI backend, a React/Vite frontend, and a
Docker Compose setup that runs the services separately.

## Run locally without Docker (Windows / PowerShell)

Open **PowerShell** (Start menu → type "PowerShell"). If `python` isn't
recognized, install it from [python.org](https://www.python.org/downloads/)
and make sure "Add python.exe to PATH" is checked during install.

Run the commands from the repository root. If the project virtual environment
does not exist yet:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

If that activation line errors with "running scripts is disabled on this
system", run this once (in the same PowerShell window) and then try again:
```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
```

```powershell
pip install -r backend\requirements.txt

Copy-Item .env.example .env
notepad .env    # add OPENROUTER_API_KEY if classification is enabled

python -m uvicorn backend.app.main:app --reload --port 8000
```

Leave the backend running. In a second PowerShell window:

```powershell
cd frontend
npm install
npm run dev
# open http://localhost:5173 in your browser
```

The Vite development server proxies `/api` requests to the backend on port
8000. `.env` is loaded automatically by `python-dotenv`.

### macOS / Linux (if you ever switch machines)

```bash
cd shadowlens
python3 -m venv venv
source venv/bin/activate
pip install -r backend/requirements.txt
cp .env.example .env   # then edit .env and paste your OpenRouter key
python -m uvicorn backend.app.main:app --reload --port 8000
```
```bash
cd frontend
npm install
npm run dev
```

## Current frontend capabilities

- Needs attention home: a 30-day awareness strip and the queue of transcripts awaiting a verdict
- Transcripts list with search, level, hazard, verdict and date filters, sortable columns and pages, all kept in the URL
- Transcript detail led by the classifier prediction and verdict, with the conversation, findings, metrics, verdict history and retention
- Character-based metrics such as transcript length, human/AI content, and share ratios
- Honest unavailable states for metrics that the backend does not provide
- Incidents: transcripts an admin confirmed, by period and hazard
- Usage trends: quality per day, week or month, with a breakdown by uploader
- Findings report with real verdict counts and predicted vs confirmed per hazard
- PDF export for the findings report and individual transcripts
- Single-file and bulk transcript upload
- Responsive navigation with Needs attention, Transcripts, Incidents, Usage trends, Reports and Organisation sections
- Resources section reserved for About, GDPR/privacy, and Settings features

Metrics such as token usage, estimated cost, tool calls, and external tool calls
are shown as unavailable when the backend has not supplied values. The
frontend does not invent or hardcode those values.

## Run backend and frontend separately with Docker

Docker Compose starts two independent services:

- Backend API: `http://localhost:8000`
- Frontend: `http://localhost:5173`

From the repository root, create a root `.env` file from `.env.example` and
add your `OPENROUTER_API_KEY` if classification is enabled:

```powershell
Copy-Item .env.example .env
notepad .env
```

Build and start both services:

```powershell
docker compose up --build
```

The frontend is served by Nginx. Requests to `/api` are proxied to the
backend container, so the browser only needs the frontend URL. The backend
database is stored in the `backend-data` Docker volume.

Useful commands:

```powershell
# Start in the background
docker compose up --build -d

# Follow logs for one service
docker compose logs -f backend
docker compose logs -f frontend

# Stop the services
docker compose down

# Stop services and remove the persisted database volume
docker compose down -v
```

To build or run one service independently:

```powershell
docker compose build backend
docker compose up backend

docker compose build frontend
docker compose up frontend
```

## Sign-in

Every page and API endpoint (except `GET /api/health`) requires a signed-in
user. Create the first admin account once, after the backend has started:

```bash
# Docker
docker compose exec backend python -m app.create_admin --email admin@example.com --name "Admin"

# Without Docker (from shadowlens/backend, with the virtual environment active)
python -m app.create_admin --email admin@example.com --name "Admin"
```

The command asks for a password (at least 10 characters) and makes the user an
admin of the `ShadowLens` organisation (`--organisation` to choose another).
Running it again for the same email resets the password and signs that user out
everywhere.

Sessions are stored in an HTTP-only cookie and last `SHADOWLENS_SESSION_HOURS`
(default 12). Set `SHADOWLENS_COOKIE_SECURE=true` when serving over HTTPS.
After 5 failed attempts for the same email and address, sign-in is blocked for
15 minutes.

### Organisations and roles

Each user is a member of one or more organisations, with a role in each. Users
only see transcripts, incidents, trends and reports of their own
organisations; another organisation's transcript is reported as not found.
Every rule is enforced in the backend (`backend/app/access.py`).

| Action | Admin | Manager by default |
|---|---|---|
| View findings, incidents and trends | ✅ | ✅ (their team's and their own uploads) |
| Export reports (findings PDFs) | ✅ | ✅ |
| Upload transcripts | ✅ | ✅ |
| Read raw conversation text | ✅ | ❌ |
| Give review verdicts | ✅ | ❌ |
| Delete transcripts | ✅ | ❌ |
| See every team's transcripts | ✅ | ❌ |
| See the organisation's members and teams | ✅ | ✅ |
| Manage members: roles, removal, invitations, teams, permissions, retention presets, the conversation access log | ✅ | ❌ |
| Manage settings: name, teams, retention, API keys, the purge | ✅ | ❌ |
| Delete the organisation | ✅ | ❌ |

An admin can switch exporting, uploading, reading conversations, verdicts,
deleting and seeing every team on or off for one manager (Organisation page →
Members → *Permissions*); every switch is recorded. Each time someone
opens a conversation's text it is recorded too, and admins see that log.
Every route declares the permission it needs. See `docs/permissions.md`.

Managers see findings but not conversations, following
`docs/legal_consent.md`. Transcripts uploaded before access control existed
were assigned to the `ShadowLens` organisation once, on upgrade.

**Review verdicts** (transcript page → *Review*):

- Each transcript gets a level from its worst hazard (privacy leak or illegal
  request): *flagged* from 60 % confidence, *needs review* from 15 %.
- An organisation admin reads the conversation and records a verdict:
  *Confirmed incident* or *False alarm*, with an optional note. The verdict
  can be changed later; every earlier verdict is kept with who gave it and
  when.
- *Verified incidents* in the findings report and PDFs counts transcripts
  whose current verdict is *Confirmed incident*.
- Managers see verdicts but not their notes, since a note can quote the
  conversation.
- Verdicts are findings: the retention purge of conversation text keeps them
  (but clears their notes, which can quote the conversation), and they are
  deleted with the transcript record.

**Managing organisations** (sidebar → *Organisation*):

- Any signed-in user can create an organisation and becomes its admin.
- The sidebar switcher picks the *active organisation*. The dashboard sends it
  as the `X-Organisation-Id` header, and the backend checks the membership and
  scopes all data and uploads to it. API clients that omit the header see all
  of their organisations.
- An organisation always keeps at least one admin: the last admin cannot be
  demoted or removed.
- Deleting an organisation permanently deletes all of its transcripts and
  findings and removes its members (their accounts are kept).
- **Organisation pages** (#90): each part has its own address under
  `/organisation` (`members`, `teams`, `retention`, `access-log`, `invitations`,
  `api-keys`, `settings`). `/organisation` is the overview, and the menu lists
  only the pages a member's permissions allow.
- **Teams** (Organisation page → *Teams*): groups of members inside the
  organisation, such as Sales. Each member is in at most one. A transcript
  keeps its uploader's team at upload; the Transcripts page filters by team
  and Usage trends break down by team. Details: `docs/filters.md`.
- **Inviting people** (Organisation page → *Invitations*, admins only):
  - Choose a role, optionally restrict the invitation to one email address,
    and set the expiry (1–30 days, default 7) and single or multiple use.
  - Copy the link and send it yourself: it is shown only once, and email
    sending is not built yet (`invitations.deliver()` is the hook for it).
  - The invitee opens the link and either creates an account or signs in to
    an existing one.
  - Pending invitations can be revoked. Expired, revoked and used links are
    refused with a clear message.
  - The token is in the URL fragment (`/invite#…`), which browsers never send
    to the server, so it never appears in access logs; the database stores
    only its SHA-256 hash.

## API endpoints

- `GET /api/health` — backend health check (public)
- `POST /api/auth/login` — sign in with `{"email", "password"}` (sets the session cookie)
- `POST /api/auth/logout` — sign out
- `GET /api/auth/me` — signed-in user and organisation memberships
- `GET /api/transcripts` — list analysed transcripts; each has `level`, `hazard`, `confidence`, `verdict` and `uploaded_by_name`. Filters: `needs_attention=true` (flagged or needs review, no verdict yet), `verdict=confirmed|false_alarm|none`
- `GET /api/transcripts/{id}` — inspect one transcript (with `verdict_history`, newest first)
- `PUT /api/transcripts/{id}/verdict` — give or change the review verdict, `{"verdict": "confirmed" | "false_alarm", "note"?}` (admin)
- `POST /api/transcripts` — upload one transcript
- `POST /api/transcripts/bulk` — upload multiple transcripts
- `POST /api/v1/ingest/transcripts` — receive a transcript from another system as JSON (API key with `transcripts:write`; see "Ingestion API")
- `GET /api/upload-limits` — current upload limits (size, file count, types)
- `POST /api/organisations` — create an organisation (you become its admin)
- `GET /api/organisations/{id}` — organisation details, your role, counts
- `PATCH /api/organisations/{id}` / `DELETE /api/organisations/{id}` — rename / delete (admin)
- `GET /api/organisations/{id}/members` — list members
- `PUT /api/organisations/{id}/members/{user_id}` / `DELETE …` — change role / remove (admin)
- `POST` / `GET /api/organisations/{id}/invitations`, `DELETE …/invitations/{id}` — create, list pending, revoke (admin)
- `POST` / `GET /api/organisations/{id}/api-keys`, `DELETE …/api-keys/{id}` — create, list active, revoke API keys (admin, signed-in session only)
- `POST /api/invitations/lookup` — what an invitation is for (public; token in the body)
- `POST /api/invitations/register` — create an account from an invitation and sign in (public)
- `POST /api/invitations/accept` — join with the signed-in account
- `DELETE /api/transcripts/{id}` — delete a transcript and its findings
- `GET /api/retention` — retention presets and periods
- `POST /api/retention/purge` — apply the retention policy now
- `GET …/teams/{team_id}/retention/preview?days=N`, `PUT /api/organisations/{id}/teams/{team_id}/retention` — a team's shorter period (admins change)
- `GET` / `PUT /api/organisations/{id}/retention`, `GET …/retention/preview?days=N` — the organisation's retention policy (members read, admins change; see `docs/retention.md`)
- `PUT /api/users/{id}/retention` — set a user's preset (`1_week`, `1_month`, `1_year`, or `null` for the default)
- `GET /api/transcripts/{id}/report.pdf` — download one transcript report
- `GET /api/reports/findings.pdf` — download the findings report

### Upload limits

Uploads are validated before parsing or classification:

| Check | Response |
|---|---|
| Empty file | `400` |
| File larger than `SHADOWLENS_MAX_FILE_MB` (default 2 MB) | `413` |
| More than `SHADOWLENS_MAX_BULK_FILES` files in one bulk upload (default 50) | `413` |
| Extension other than `.txt` / `.json`, binary content (PDF, image, archive), non-UTF-8 text, or invalid JSON | `415` |

In a bulk upload, rejected files are listed in `errors` with their status and
reason while the valid files are still analysed. Set the two variables in
`.env` to change the limits; with Docker, keep `client_max_body_size` in
`frontend/nginx.conf` at least `MAX_FILE_MB x MAX_BULK_FILES`.

### Long transcripts

The classifiers read a transcript in chunks of up to
`SHADOWLENS_CLASSIFY_CHUNK_CHARS` characters (default 6,000), cut at line
breaks, each repeating up to 500 characters of the previous one (mid-line when
a line is longer than that) so a passage across a boundary is read whole. At most `SHADOWLENS_MAX_CLASSIFY_CHUNKS` chunks are read
(default 10, about 60,000 characters); up to 4 are sent at once. The results
are combined: the highest privacy-leak probability, the most likely
illegal-request category (`none` only if every chunk says none), and the usage
quality averaged by chunk length.

**Cost:** one classifier call per chunk: 1 call up to 6,000 characters (the
same request as before), then about one more per 5,500 characters
(`1 + ceil((length - 6,000) / 5,500)`), at most the cap. If one part fails with
both classifiers, the parts not yet sent are cancelled and the upload fails as
before. Each part's answer is kept in the stored result. A transcript longer than the cap is
marked *Partially analysed* on its page and in the PDFs, with how many
characters were read (#53).

The LLM judge (the fallback when Jev fails) asks for at most
`SHADOWLENS_JUDGE_MAX_TOKENS` tokens (default 300; its answer is under 100).
Without a limit, OpenRouter reserves the model's whole default budget and
refuses the call with 402 when the account's credits are low (#87). An answer
cut by the limit fails with a clear error.

**Classifier versions (#92):** the prompts, models, thresholds and chunk
settings form a versioned configuration (`SHADOWLENS_CLASSIFIER_VERSION`, default
the latest). Every transcript records its version, shown on its page and in its
PDF. Prompts are files that are never edited in place. See
`docs/classifier_versions.md`.

### API keys

Other systems can send transcripts to an organisation with an API key instead
of a signed-in person. An organisation admin creates one on the Organisation
page under **API keys**: a name, what the key can do, and an expiry (30 days,
90 days, 1 year or never). The key is shown **once**; ShadowLens stores only a
hash of it and its first characters (`sl_live_ab12cd…`). If a key is lost or
leaked, revoke it and create a new one: a revoked or expired key is refused
from its next request.

| Scope | Allows |
|---|---|
| `transcripts:write` | `POST /api/transcripts`, `POST /api/transcripts/bulk`, `POST /api/v1/ingest/transcripts`, `GET /api/upload-limits` |
| `transcripts:read` | `GET /api/transcripts`, `GET /api/transcripts/{id}`: findings only, never the conversation text |

A key works only for its own organisation and only on the routes above; every
other route answers `403`. Each key may make `SHADOWLENS_API_KEY_RATE_LIMIT`
requests per minute (default 60); past that it gets `429` with `Retry-After`.
The limit is kept in memory per backend process (with several workers, each
counts separately), and a bulk upload counts as one request. Transcripts sent
with a key show "API key <name>" as their uploader and get the default
retention preset (presets belong to users).
Only `Authorization: Bearer sl_live_…` is treated as a key: another
Authorization header (for example from a proxy or HTTP Basic auth in front of
ShadowLens) leaves the normal sign-in alone.

```bash
# Upload a transcript with a key (keep the key out of shell history and scripts)
read -rs SHADOWLENS_KEY
curl -H "Authorization: Bearer $SHADOWLENS_KEY" \
     -F "file=@conversation.json" \
     http://localhost:5173/api/transcripts
```

### Ingestion API

Other systems push transcripts to `POST /api/v1/ingest/transcripts` with an
API key that has the `transcripts:write` scope. The transcript goes into the
key's organisation and through the same validation, parsing, classification
and storage as an upload. A signed-in user who may upload can call it too: it
uses their active organisation.

The body is JSON with **exactly one** of `messages` or `chatgpt_export`:

| Field | Type | |
|---|---|---|
| `messages` | list of `{role, content, timestamp?}` | `role` is `user`, `assistant`, `system` or `tool`; `timestamp` is ISO 8601 |
| `chatgpt_export` | object or list | a ChatGPT export (one conversation or several), read like an uploaded export |
| `external_id` | string, 1–200 characters, optional | your id for this conversation: resending it never creates a duplicate |
| `employee_email` | string, optional | linked to that person only if they are a member of the organisation; otherwise ignored and not stored |
| `source` | string, 1–100 characters, optional | where it came from, for example `chatgpt-enterprise` |
| `title` | string, 1–200 characters, optional | the name shown in the transcript list (default: `<source or "ingested"> <external_id or time>`) |

Unknown fields are refused, so a typo is caught rather than ignored.
`external_id`, `source` and `title` are trimmed, and may not be blank or
contain control characters (newlines, tabs). `timestamp` is checked but not
stored yet, and there is no team field until teams exist (#56).

Who the transcript belongs to: with an API key, it is the member named by
`employee_email` (their retention preset and trends apply), or nobody, shown
as "API key <name>". When a signed-in person calls it, they are the uploader
and `employee_email` is ignored, as for uploads.

Resends are matched against transcripts that still exist: once one is deleted
or purged by retention, sending the same `external_id` again stores it anew.
A sync job should therefore not re-read conversations older than the
organisation's retention period.

| Response | When |
|---|---|
| `201` with the findings (`id`, `level`, `hazard`, `confidence`, classification) and `"duplicate": false` | stored and classified |
| `200` with only `id`, `external_id` and `"duplicate": true` | this organisation already has a transcript with that `external_id`: nothing is analysed again and nothing changes (the first version wins) |
| `400` | not JSON, no readable messages, or `chatgpt_export` is not a ChatGPT export |
| `401` / `403` | no valid key, or a key without `transcripts:write` |
| `413` | body larger than the upload limit (`SHADOWLENS_MAX_FILE_MB`) |
| `422` | wrong shape, as one line naming the field, for example `messages.0.role: Field required` |
| `429` | the key's rate limit (see "API keys") |
| `502` | the classifier failed; resending with the same `external_id` is safe |

```bash
read -rs SHADOWLENS_API_KEY && export SHADOWLENS_API_KEY
curl -H "Authorization: Bearer $SHADOWLENS_API_KEY" -H "Content-Type: application/json" \
     -d '{"external_id": "conv-42", "source": "chatgpt-enterprise",
          "messages": [{"role": "user", "content": "Summarise this contract"},
                       {"role": "assistant", "content": "Here is a summary."}]}' \
     http://localhost:5173/api/v1/ingest/transcripts
```

`scripts/ingest_example.py` is a small client (standard library only) that
sends a JSON file or a built-in sample (`--dry-run` shows the payload without
sending it). The full schema is in the backend's OpenAPI description:
<http://localhost:8000/docs> or `/openapi.json` on the backend (port 8000 in
Docker). Which real sources could feed this endpoint next is compared in
[`docs/ingestion_sources.md`](docs/ingestion_sources.md).

### Data retention

Conversation content is deleted after a retention period. Each organisation
sets its own on the Organisation page (Data retention), within
`SHADOWLENS_ORG_RETENTION_MIN_DAYS` and `_MAX_DAYS` (default 7 to 365 days);
a team's period (Teams) or a user's personal preset can only shorten it, and without any the system
default applies (`SHADOWLENS_RETENTION_DEFAULT`, 1 month). Findings and
metrics are kept until `SHADOWLENS_FINDINGS_RETENTION_DAYS` (default 365),
then the whole record is deleted. The purge runs at startup and every
`SHADOWLENS_PURGE_INTERVAL_HOURS` (default 24). Every change to an
organisation's or team's period is recorded. Details: [`docs/retention.md`](docs/retention.md).

The interactive API documentation is available at
`http://localhost:8000/docs` when the backend is running.

## Project status

Implemented work includes the FastAPI classification backend, SQLite storage,
usage-metrics calculation, single and bulk uploads, transcript inspection,
incident and findings views, PDF reports, filterable listings, and sortable,
paginated tables, with separate Docker services.

Sign-in with password accounts and sessions, per-organisation data isolation
and admin/manager permissions are implemented. SQLite remains the
current storage backend for the project demonstration.

## Verification

Frontend build:

```powershell
cd frontend
npm run build
```

Backend tests:

```powershell
pytest
```

Evaluating the classifiers on the labelled gold set (answers are stored and
reused, so nothing is paid for twice; see `docs/evaluation.md`):

```powershell
python scripts\evaluate_classifiers.py --dry-run   # calls and cost, runs nothing
python scripts\evaluate_classifiers.py
```

`docs/glossary.md` defines the words the dashboard uses (prediction, finding,
levels, verdict, incident, needs attention, admin, manager).

See `docs/backlog.md` for the full breakdown into epics/issues, and
`docs/architecture.md` for the system diagram. `docs/legal_consent.md` covers
the legal and consent basis (GDPR, EU AI Act, French labour law) for reviewing
employee AI transcripts.
