# #59: Granular permissions per user

Issue #59 (part of #47, Epic 5). Today there are two fixed roles: an admin can do everything, and a manager sees findings, trends and reports and can upload. Three things are missing:
- a manager sees **every team's** data;
- there is no way to give one person a little more or less;
- nobody can tell **who read which conversation**.

This adds those, building on teams (#56).

## Global constraints
- Branch `59-permissions` from main at a06ea31 (#84 merged).
- TDD for every backend rule. The frontend uses the impeccable skill and `DESIGN.md`.
- Docker check with temporary accounts, an organisation and synthetic transcripts, deleted afterwards. No classifier calls.
- Commit locally; push only after you have tested.

## Decisions (the open ones are asked separately)
1. **Permission list**, in `access.py`, one place:

   | Permission | What it allows | Admin | Manager (default) |
   |---|---|---|---|
   | `read_findings` | findings, levels, trends, Needs attention, Incidents | yes | yes |
   | `export_reports` | findings report and per-transcript PDFs | yes | yes |
   | `upload` | upload and bulk upload | yes | yes |
   | `read_content` | raw conversation text, verdict notes | yes | no |
   | `review` | give verdicts | yes | no |
   | `delete` | delete transcripts | yes | no |
   | `all_teams` | see every team's transcripts, not only their own team's | yes | no |
   | `manage_members` | roles, removing members, invitations, members' teams, their permissions | yes | no |
   | `manage_settings` | rename, teams, retention, API keys | yes | no |
   | `manage_organisation` | delete the organisation | yes | no |

   The old `manage_organisation` and `manage_retention` checks move to the new names. Nothing an admin can do today changes.
2. **Per-person changes:** see the question. Recommended:
   - an admin can switch individual permissions on or off **for a manager**: `read_content`, `review`, `delete`, `export_reports`, `upload`, `all_teams`;
   - the `manage_*` permissions stay admin-only, which keeps the "at least one admin" rule meaningful;
   - admins always have everything;
   - changes are recorded (who, when, which permission, on or off), like retention changes.
3. **Managers see their own team:** see the question. Recommended:
   - a manager without `all_teams` sees the transcripts of **their team**, plus **those they uploaded themselves**;
   - this applies everywhere the data appears: lists, Needs attention, Incidents, detail, trends, findings report and PDFs;
   - a transcript outside that is "not found", as for another organisation;
   - existing managers get `all_teams` on upgrade, so nothing they see changes until an admin turns it off;
   - a new manager without a team sees only their own uploads, and the page says why.
4. **One check per endpoint:**
   - every `/api` route is listed in one table in `access.py` (`ROUTE_PERMISSIONS`) with the permission it needs, or "signed in" / "public";
   - a test fails if a route is missing from the table, so a new route can't forget;
   - the routes use a shared check; `docs/permissions.md` is the readable copy, and a test keeps it in step.
5. **Conversation access log:**
   - each time someone is shown a transcript's conversation text, it is recorded: who, which transcript, when. That covers the transcript page with text, not purged, by a person allowed to read it;
   - repeat views by the same person within 10 minutes count once, so reloads don't flood it;
   - the log keeps the file name and the person's name, so it still makes sense after the transcript or the account is deleted;
   - it is deleted with the organisation;
   - admins see it in an Organisation page section "Conversation access" (newest first, the last 100) and, for one transcript, in its margin.
6. **What the frontend gets:**
   - `GET /api/auth/me` returns each membership's permissions and team; the dashboard hides what can't be used (Reports, Upload, Organisation management sections);
   - the transcript page keeps using the transcript's own permissions.
7. **Organisation page:**
   - under Members, admins open a manager's **Permissions** to switch them on or off, with a short line per permission saying what it allows;
   - turning on `read_content` asks first, because it shows employees' conversations (legal note R3);
   - the "Conversation access" section, admins only.
8. **Docs:**
   - `docs/permissions.md`: the matrix, the per-person rules, team scoping and the access log;
   - README "Organisations and roles" is updated and links to it;
   - `docs/data_model.md`.

## Tests (TDD), `tests/test_permissions.py` (new)
- Every `/api` route is in `ROUTE_PERMISSIONS`, and `docs/permissions.md` lists the same.
- For each permission: allowed for an admin, refused for a default manager, allowed once granted, refused again once switched off.
- `manage_*` cannot be granted to a manager. Only admins change permissions, and other organisations get 404.
- Team scope: a manager sees their team's and their own transcripts, and not other teams' (list, detail 404, Needs attention, trends, reports). `all_teams` restores everything. Existing managers get `all_teams` on upgrade.
- Access log:
  - recorded for a reader who sees the text;
  - not for a manager without `read_content`, not for purged content;
  - repeat views within 10 minutes count once;
  - it survives the transcript and the account being deleted, and goes with the organisation;
  - admins only.
- `GET /api/auth/me` includes permissions and team.
- The existing access, organisation, retention, teams and API-key tests stay green (448 today), adjusted only where a permission was renamed.

## Tasks
1. `access.py`: the permission list, the defaults, grants, the team scope, `ROUTE_PERMISSIONS`.
2. `db.py`:
   - member permission grants and their history;
   - the access log;
   - `all_teams` for existing managers on upgrade;
   - memberships with permissions and team.
3. `main.py`: every route on the shared check; team scope on every read; the log on content views; the endpoints for grants and the log.
4. Frontend (impeccable): navigation and sections by permission; the member Permissions dialog; the Conversation access section; the transcript margin.
5. Docs.
6. Verify:
   - pytest, frontend tests, tsc, lint, contrast, the design detector;
   - Docker with temporary accounts: grant and revoke, team scoping as a manager, the access log after reading a conversation;
   - screenshots at desktop and phone width;
   - delete the temporary data.
7. Final review by a separate reviewer (opus), then commit.

## Amendments during the build
- Older tests that are about organisations and roles, not team scope, give their managers `all_teams`.
- Reports stays in the navigation for everyone (it also shows the findings summary); only its download needs `export_reports`.
- After the review:
  - organisation and team transcript counts cover only what a team-scoped member sees, and the Team filter offers only their team;
  - an ingestion retry with another team's `external_id` answers 409 without the id;
  - `read_findings` is checked with the team scope, so every read route enforces what the table declares;
  - a view that cannot be recorded (busy database) no longer fails the page, and repeats are found without a write lock;
  - the Permissions panel keeps focus while saving, can retry a failed load, and its heading levels are fixed.

## Left for later
- Custom named roles (if per-person switches turn out not to be enough).
- A reason required before reading a conversation (#19).
- Exporting the access log.
- Refreshing a member's session when an admin changes their permissions (today: on their next reload).
- Warning in the role dialog that demoting an admin limits them to their team.
- A note-taking manager with `review` but not `read_content` cannot read their own notes back.
