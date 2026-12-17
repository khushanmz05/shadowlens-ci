# Permissions

Issue #59 (built on #18, #55, #56). Who can do what in ShadowLens. The code is in `backend/app/access.py`; `tests/test_permissions.py` checks that this page and the code agree.

## Roles and permissions

Each member has a role in each organisation. **Admins** have every permission. **Managers** start with the defaults below, and an admin can switch some of them on or off for one manager (Organisation page → Members → *Permissions*).

| Permission | What it allows | Admin | Manager by default | Can be switched for a manager |
|---|---|---|---|---|
| `read_findings` | findings, levels, Needs attention, Incidents, Usage trends | yes | yes | no |
| `export_reports` | the findings report and per-transcript PDFs (findings only, never conversation text) | yes | yes | yes |
| `upload` | upload and bulk upload | yes | yes | yes |
| `read_content` | raw conversation text and verdict notes (a note can quote the conversation) | yes | no | yes, after a confirmation |
| `review` | give and change verdicts | yes | no | yes |
| `delete` | delete transcripts | yes | no | yes |
| `all_teams` | every team's transcripts, not only their own team's | yes | no | yes |
| `manage_members` | roles, removing members, invitations, members' teams and permissions, users' retention presets, the conversation access log | yes | no | no |
| `manage_settings` | the name, teams, retention, API keys, running the purge | yes | no | no |
| `manage_organisation` | deleting the organisation | yes | no | no |

The management permissions stay with admins: to give someone those, make them an admin. An organisation always keeps at least one admin.

Every switch is recorded: who changed which permission for whom, when, and whether it was switched on or off. Only differences from the defaults are stored, so a manager whose switches are all back at the defaults has none.

Following `docs/legal_consent.md` (R3), managers do not read conversations by default; turning `read_content` on for one is a deliberate, recorded decision, and every view is logged (below).

## Evaluators

The evaluation data (#94, `docs/evaluation.md`) is ShadowLens's own: test transcripts and how the classifiers did on them, never an organisation's data. It is open only to **evaluators**. That is not an organisation permission: an admin does not have it and cannot give it, and API keys are always refused. Someone with access to the server gives it to an existing account, from `backend/`:

```
python -m app.evaluators --add someone@example.com     # or --remove, --list
```

## Team scope

Without `all_teams`, a member sees:
- the transcripts of **their team** (`transcripts.team_id`, the uploader's team at upload, see `docs/filters.md`);
- the transcripts **they uploaded themselves**.

Transcripts with no team that they did not upload (for example, sent by an API key without `employee_email`) are outside it. Everything else in the organisation is "not found", exactly like another organisation's data: in the transcript list, Needs attention, Incidents, the transcript page, Usage trends, the findings report and the PDFs. A manager with no team sees only their own uploads.

The transcript counts on the Organisation page and in Teams count only what they see, the Team filter offers only their team, and an ingestion retry with another team's `external_id` answers 409 without the id.

Managers who existed before #59 were given `all_teams` on upgrade, so what they see did not change; an admin can switch it off. Managers added later, including those accepting an invitation sent before the upgrade, start without it. Demoting an admin to manager also limits them to their team unless they are given `all_teams`. API keys work for the whole organisation (their scopes decide what they can do, see the README).

## Conversation access log

Each time a person is shown a transcript's conversation text (the transcript page, with text that has not been purged, by someone with `read_content`) it is recorded: who, which transcript, when. Repeat views by the same person within 10 minutes count once, so reloading does not flood the log. If the database is too busy to record a view, the page still opens and the miss is logged on the server. Saving a verdict returns the transcript with its text, so it counts as a view too.

- Admins (`manage_members`) see the log on the Organisation page (*Conversation access*, the latest 100) and, for one transcript, in its margin.
- Entries keep the file name and the person's name, so they stay readable after the transcript or the account is deleted. They are deleted with the organisation.
- Views by API keys are not possible: keys never receive conversation text.

## Every endpoint

Each route declares what it needs. `member` means any member of the organisation in the path, `signed_in` any signed-in user (the data is still limited to their organisations and teams), `public` no sign-in, `evaluator` someone who works on ShadowLens itself (below). A test fails if a new route is not listed here.

| Endpoint | Needs |
|---|---|
| `POST /api/transcripts` | `upload` |
| `POST /api/transcripts/bulk` | `upload` |
| `POST /api/v1/ingest/transcripts` | `upload` |
| `GET /api/upload-limits` | `signed_in` |
| `GET /api/transcripts` | `read_findings` |
| `GET /api/transcripts/{transcript_id}` | `read_findings` |
| `PUT /api/transcripts/{transcript_id}/verdict` | `review` |
| `DELETE /api/transcripts/{transcript_id}` | `delete` |
| `GET /api/transcripts/{transcript_id}/report.pdf` | `export_reports` |
| `GET /api/reports/findings.pdf` | `export_reports` |
| `GET /api/trends/usage-quality` | `read_findings` |
| `GET /api/teams` | `signed_in` |
| `GET /api/organisations` | `signed_in` |
| `POST /api/organisations` | `signed_in` |
| `GET /api/organisations/{organisation_id}` | `member` |
| `PATCH /api/organisations/{organisation_id}` | `manage_settings` |
| `DELETE /api/organisations/{organisation_id}` | `manage_organisation` |
| `GET /api/organisations/{organisation_id}/members` | `member` |
| `PUT /api/organisations/{organisation_id}/members/{member_id}` | `manage_members` |
| `DELETE /api/organisations/{organisation_id}/members/{member_id}` | `manage_members` |
| `PUT /api/organisations/{organisation_id}/members/{member_id}/team` | `manage_members` |
| `GET /api/organisations/{organisation_id}/members/{member_id}/team/preview` | `manage_members` |
| `GET /api/organisations/{organisation_id}/members/{member_id}/permissions` | `manage_members` |
| `PUT /api/organisations/{organisation_id}/members/{member_id}/permissions` | `manage_members` |
| `GET /api/organisations/{organisation_id}/content-views` | `manage_members` |
| `GET /api/organisations/{organisation_id}/teams` | `member` |
| `POST /api/organisations/{organisation_id}/teams` | `manage_settings` |
| `PATCH /api/organisations/{organisation_id}/teams/{team_id}` | `manage_settings` |
| `DELETE /api/organisations/{organisation_id}/teams/{team_id}` | `manage_settings` |
| `GET /api/organisations/{organisation_id}/teams/{team_id}/retention/preview` | `manage_settings` |
| `PUT /api/organisations/{organisation_id}/teams/{team_id}/retention` | `manage_settings` |
| `GET /api/organisations/{organisation_id}/retention` | `member` |
| `GET /api/organisations/{organisation_id}/retention/preview` | `manage_settings` |
| `PUT /api/organisations/{organisation_id}/retention` | `manage_settings` |
| `POST /api/organisations/{organisation_id}/invitations` | `manage_members` |
| `GET /api/organisations/{organisation_id}/invitations` | `manage_members` |
| `DELETE /api/organisations/{organisation_id}/invitations/{invitation_id}` | `manage_members` |
| `GET /api/organisations/{organisation_id}/api-keys` | `manage_settings` |
| `POST /api/organisations/{organisation_id}/api-keys` | `manage_settings` |
| `DELETE /api/organisations/{organisation_id}/api-keys/{key_id}` | `manage_settings` |
| `GET /api/retention` | `signed_in` |
| `POST /api/retention/purge` | `manage_settings` |
| `PUT /api/users/{user_id}/retention` | `manage_members` |
| `GET /api/evaluation/options` | `evaluator` |
| `GET /api/evaluation/plan` | `evaluator` |
| `GET /api/evaluation/runs` | `evaluator` |
| `POST /api/evaluation/runs` | `evaluator` |
| `GET /api/evaluation/runs/{run_id}` | `evaluator` |
| `GET /api/evaluation/runs/{run_id}/disagreements` | `evaluator` |
| `GET /api/evaluation/runs/{run_id}/confusion/{field}` | `evaluator` |
| `GET /api/evaluation/runs/{run_id}/thresholds` | `evaluator` |
| `GET /api/evaluation/runs/{run_id}/samples/{name}` | `evaluator` |
| `GET /api/evaluation/compare` | `evaluator` |
| `POST /api/invitations/lookup` | `public` |
| `POST /api/invitations/accept` | `signed_in` |
| `POST /api/invitations/register` | `public` |
| `POST /api/auth/login` | `public` |
| `POST /api/auth/logout` | `public` |
| `GET /api/auth/me` | `signed_in` |
| `GET /api/health` | `public` |
