# #89: Retention settings per team Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** An admin can give a team a shorter retention period than the rest of the organisation, seeing first what it would delete.

**Architecture:** One nullable column on `teams`, one more argument in `retention.effective_period()`, and the existing purge, preview and history extended to know about teams. The Teams section gets an inline editor; the change history stays in one place, under Data retention.

**Tech Stack:** FastAPI, SQLite, React 19, TypeScript, Tailwind v4 tokens, pytest, `node --test`. No new dependency.

**Spec:** issue #89, part of #47. Builds on #56 (teams) and #58 (`docs/retention.md`).

## Global Constraints
- Branch `89-team-retention` from main at 1f2b4c9 (#99 merged).
- TDD for every rule. The frontend uses the impeccable skill and `DESIGN.md`.
- Checks never purge real data: temporary databases only, synthetic transcripts, no classifier calls.
- Allowed periods: whole days from `SHADOWLENS_ORG_RETENTION_MIN_DAYS` (7) to `SHADOWLENS_ORG_RETENTION_MAX_DAYS` (365), or none.
- Backend: `.venv/Scripts/python.exe -m pytest tests -q` from `shadowlens/`. Frontend, from `frontend/`: `node --test "tests/*.test.ts"`, `npm run build`, `npx eslint` on the changed files.
- Known before starting: `test_every_prompt_file_matches_its_recorded_hash` fails on Windows only.
- No attribution lines in commits or pull requests.

## Decisions
1. **A team can only make retention stricter.** The period is today's (the user's preset, the organisation's, or the system default), unless the team's is shorter.
   - This also holds against the system default: with no organisation period (1 month), a team set to 90 days still gets 1 month. Otherwise setting a team period could keep data longer, which the issue rules out.
   - On a tie the existing source is named, not the team.
2. **The team is the transcript's `team_id`**, the uploader's team at upload. Moving a member later changes nothing for stored transcripts.
3. **A longer team period is accepted but has no effect**, and the page says so ("the organisation's 1 month applies"). Refusing it would break when the organisation's own period changes later.
4. **Deleting a team lifts its period**: its transcripts have no team, so the organisation's period applies again. The confirmation says so, and the history records it.
5. **Joining a first team can delete old conversations.** A member's first team also takes their earlier transcripts (#56), so a team with a short period would purge them at the next run. The Members section asks for confirmation first, with the count. The issue does not mention this case.
6. **One history.** Team changes go into `retention_changes` with the team's name at that time, so they survive renaming or deleting the team. They show in the Data retention section, which every member can read.
7. **Everyone in the organisation can read a team's period**, like the organisation's: employees should know how long their data is kept. Only `manage_settings` can change it. API keys can do neither.
8. **Source in words:** "Support team", without repeating "team" when the name already ends with it.

## Review Focus
- The organisation's preview must count with team periods included, or it would name the wrong number (Task 2).
- A team period longer than the organisation's, then the organisation's made longer: the team's starts to apply (Task 1).
- A team deleted or a period changed by another admin while the editor is open: a clear message, nothing half-saved (Tasks 2 and 3).
- A transcript with no uploader (API key) but in a team, or in no team at all (Task 1).
- Upgrading an existing database keeps its organisation periods and history (Task 1).

## API
| Endpoint | Who | |
|---|---|---|
| `GET /api/organisations/{id}/teams` (existing) | members | each team gains `retention_days` (or `null`) and `effective_retention_days` (the shorter of it and the organisation's or default period, before personal presets) |
| `PUT /api/organisations/{id}/teams/{team_id}/retention` | `manage_settings` | `{"retention_days": N}` or `null`; returns the team |
| `GET /api/organisations/{id}/teams/{team_id}/retention/preview?days=N` | `manage_settings` | `{"days", "conversations_to_delete"}`, as of the next scheduled purge; without `days`, with no team period |
| `GET /api/organisations/{id}/members/{member_id}/team/preview?team_id=N` | `manage_members` | `{"conversations_to_delete"}`: what joining this team would delete; 0 when it is not their first team |

---

### Task 1: The effective period, the purge and the transcript

**Files:** modify `backend/app/retention.py`, `backend/app/db.py`; create `tests/test_team_retention.py` (same fixtures as `tests/test_org_retention.py`).

**Interfaces, produces:**
```python
# retention.py: team_days is last and optional, so existing calls keep working
def effective_period(user_preset, org_days, team_days: int | None = None) -> tuple[int, str]   # source may be "team"
def content_retention_days(user_preset, org_days=None, team_days=None) -> int
def record_retention_days(user_preset, org_days=None, team_days=None) -> int
def expiry_dates(uploaded_at, user_preset, org_days=None, team_days=None) -> dict
```
Schema: `teams.retention_days INTEGER` and `retention_changes.team_name TEXT` (null for an organisation change), both added with `ALTER TABLE` when missing. `get_transcript` returns `team_name`, and `retention_source` can be `"team"`.

- [ ] **Step 1: Write the failing tests:**
  - `test_the_shortest_period_applies`, parametrised as (preset, organisation, team) → (days, source):

    | Preset | Organisation | Team | Expected |
    |---|---|---|---|
    | none | 90 | 7 | 7, team |
    | none | 30 | 90 | 30, organisation |
    | none | none | 7 | 7, team |
    | none | none | 90 | 30, default |
    | 1_week | 90 | 14 | 7, user |
    | 1_year | none | 90 | 90, team |
    | 1_year | 90 | 14 | 14, team |
    | none | 30 | 30 | 30, organisation |
  - `test_the_purge_uses_the_team_period`: organisation 90 days, Support 7; of two 10-day-old transcripts only Support's is purged; one in no team and one sent without an uploader but in Support behave the same way.
  - `test_moving_a_member_does_not_change_stored_transcripts`.
  - `test_a_longer_team_period_starts_to_apply_when_the_organisation_allows_it`: organisation 30, team 60 gives 30; organisation 365 gives 60.
  - `test_the_transcript_names_the_team`: `retention_days == 7`, `retention_source == "team"`, `team_name == "Support"`.
  - `test_upgrade_keeps_periods_and_history`: a database without the two columns, then `init_db()` twice.
- [ ] **Step 2:** Run `pytest tests/test_team_retention.py -q`. Expected: FAIL.
- [ ] **Step 3:** Implement. `purge_expired` and `get_transcript` join `teams` on `t.team_id`.
- [ ] **Step 4:** Run it with `tests/test_org_retention.py`, `tests/test_retention.py` and `tests/test_teams.py`. Expected: PASS.
- [ ] **Step 5:** Commit: `feat: a team's retention period can shorten its organisation's (#89)`.

### Task 2: Endpoints, previews and history

**Files:** modify `backend/app/db.py`, `backend/app/main.py`, `tests/test_team_retention.py`.

**Interfaces:**
- Consumes: Task 1.
- Produces:
```python
# db.py
def set_team_retention(team_id: int, days: int | None, user_id: int) -> dict | None   # the team; None if it is gone
def delete_team(team_id: int, user_id: int) -> None       # records a change when the team had a period
def count_content_purged_with(organisation_id, org_days, now=None) -> int             # now uses each transcript's team period
def count_team_content_purged_with(team_id: int, days: int | None, now=None) -> int
def count_first_team_content_purged(organisation_id: int, user_id: int, team_id: int, now=None) -> int
```
`retention_history` entries gain `team_name`. Setting the same value records nothing, as for organisations.

- [ ] **Step 1: Write the failing tests:**
  - `test_admins_set_change_and_clear_a_team_period`: 200 with the team; `null` clears it.
  - `test_managers_get_403_other_organisations_404_and_api_keys_403`, for the `PUT` and both previews; also a team of another organisation under your own organisation's URL gives 404.
  - `test_out_of_range_is_422`: 6, 366, `"7"` and 7.5.
  - `test_the_team_list_shows_the_periods`: `retention_days` and `effective_retention_days` (organisation 30 with team 7, 90 and none gives 7, 30 and 30), readable by a manager.
  - `test_the_team_preview_counts_only_that_team`, and leaves out what is already purged.
  - `test_the_organisation_preview_respects_team_periods`.
  - `test_previews_count_as_of_the_next_scheduled_purge`.
  - `test_the_preview_equals_what_the_purge_then_deletes`.
  - `test_history_names_the_team`: who, old, new, `team_name`; kept after the team is renamed and deleted; nothing recorded for no change.
  - `test_deleting_a_team_lifts_its_period_and_records_it`: the last entry goes from 7 to `null`.
  - `test_joining_a_first_team_previews_what_it_deletes`: the count for a first team, 0 for a second one, and 0 for transcripts that already had a team.
  - `test_a_team_deleted_meanwhile_is_404`.
- [ ] **Step 2:** Run. Expected: FAIL.
- [ ] **Step 3:** Implement, reusing `_check_retention_days`, `_team_of` and the "as of the next purge" rule of the organisation's preview (moved to a helper all three previews call).
- [ ] **Step 4:** Run the whole suite. Expected: PASS apart from the known Windows failure.
- [ ] **Step 5:** Commit: `feat: set, preview and record retention per team (#89)`.

### Task 3: The pages

**Files:** modify `frontend/src/lib/retention.ts`, `lib/teams.ts`, `lib/types.ts`, `lib/transcriptDetail.ts`, `components/organisation/TeamsSection.tsx`, `RetentionSection.tsx`, `MembersSection.tsx`, `pages/Organisation.tsx`; test in `frontend/tests/retention.test.ts`, `teams.test.ts`, `transcriptDetail.test.ts`.

**Interfaces, produces:**
```ts
// lib/retention.ts
teamSettingOptions(policy: OrganisationRetention, current: number | null): { value: string; label: string }[]
teamDeleteWarning(policy: OrganisationRetention, team: string, next: number | null, count: number): string
// lib/teams.ts
teamPeriodLine(team: Team): string
teamSource(name: string): string            // "Support team"
joinTeamWarning(member: string, team: Team, count: number): string
```

- [ ] **Step 1: Write the failing tests** for these exact texts:
  - `teamPeriodLine`: `Conversations kept for 1 week`; `Conversations kept for 1 month, like the organisation` with no team period; `Set to 3 months, but the organisation's 1 month applies` when longer.
  - `teamSource('Support')` is `Support team`; `teamSource('Data Team')` is `Data Team`.
  - The first option of `teamSettingOptions` is `Same as the organisation (1 month)`; a custom current value is listed.
  - `retentionLine` with source `team`: `Conversation kept until 12 Dec 2026 (1 week, Support team) · findings until 12 Nov 2027`.
  - `changeLine` for a team: `2 Dec 2026 · Ana: Support team: Same as the organisation → 1 week`.
  - `deleteTeamText` for a team with a period adds `Its conversations will be kept for the organisation's period instead of 1 week.`
  - `joinTeamWarning` names the member, the team, its period and the count.
- [ ] **Step 2:** Run them (FAIL), implement the helpers, run them again (PASS).
- [ ] **Step 3:** Teams section: each row shows `teamPeriodLine`; admins get a **Retention** button that opens an inline select with Save and Cancel, like Rename. Save asks for the preview and opens `ConfirmDialog` when it would delete anything.
- [ ] **Step 4:** Members section: choosing a first team with a period asks for the preview, and confirms when the count is above 0. Cancelling leaves the select as it was.
- [ ] **Step 5:** After a team change the Data retention section reloads (its history); after an organisation change the Teams section does (its effective periods).
- [ ] **Step 6:** Frontend tests, build and lint on the changed files. Expected: PASS, with no new lint error.
- [ ] **Step 7:** Commit: `feat: retention per team on the Organisation and transcript pages (#89)`.

### Task 4: Docs and a check in the real app

**Files:** modify `docs/retention.md` (precedence table with a Team column, API, "Not yet"), `docs/data_model.md`, `README.md`.

- [ ] **Step 1:** Update the docs, including decisions 1, 4 and 5.
- [ ] **Step 2:** Run the app on a temporary database with synthetic transcripts. Check at desktop and phone width: set Support to 1 week and see the count in the warning; run the purge and see only Support's old text gone; read the history and the transcript's Retention line; see a manager's read-only view.
- [ ] **Step 3:** Delete the temporary data. Commit: `docs: retention per team (#89)`.
- [ ] **Step 4:** One review of the whole branch, fixes, then a pull request that closes #89.

## Left for later
- Findings retention (stage 2) per organisation or team.
- A page for personal presets.
- Moving these sections to their own pages (#90).
