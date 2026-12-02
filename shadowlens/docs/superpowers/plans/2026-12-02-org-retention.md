# #58: Per-organisation retention policy

Issue #58 (part of #47, Epic 5). Today the content-retention period comes from a per-user preset (1 week, 1 month or 1 year, set only through the API) or the system default (`SHADOWLENS_RETENTION_DEFAULT`, 1 month). Each organisation is its own data controller and needs its own period. Transcripts ingested by API key (#61) often have no linked user, so today they can only ever get the system default.

## Global constraints
- Branch `58-org-retention` from main at 4bba682 (#82 merged).
- TDD for every backend rule. The Organisation page section uses the impeccable skill and `DESIGN.md`.
- Checks never purge real data:
  - pytest uses temporary databases;
  - the Docker check uses a temporary admin and organisation with synthetic transcripts, deleted afterwards;
  - no classifier calls.
- Commit locally; push only after you have tested.

## Decisions
1. **Setting:** a nullable `organisations.retention_days`.
   - `null` means "use the system default".
   - The allowed range comes from the platform: `SHADOWLENS_ORG_RETENTION_MIN_DAYS` (default 7) to `SHADOWLENS_ORG_RETENTION_MAX_DAYS` (default 365). Out of range gives `422`.
   - The page offers 1 week, 2 weeks, 1 month, 3 months, 6 months and 1 year, plus "System default". The API accepts any whole number of days in range.
2. **Which period applies to a transcript:** see the question. Recommended: the shortest of the user's preset and the organisation's setting, with the system default only when neither is set.
   - The organisation (the controller) sets the maximum.
   - A user preset can only shorten it, never keep data longer than the organisation allows.
3. **Stage 2 is unchanged:** findings are deleted after `SHADOWLENS_FINDINGS_RETENTION_DAYS` (365). A record is never deleted before its content would have been purged, as today.
4. **The purge job** applies each transcript's effective period: user preset, organisation, default.
   - The transcript detail shows the effective period and where it comes from: "1 week (organisation policy)", "1 month (system default)" or "1 week (user setting)".
5. **Endpoints**, closed to API keys like every other route:
   - `GET /api/organisations/{id}/retention`, for **any member**, so the policy is transparent to employees (legal note 5.1). It returns:
     - the setting and the effective period;
     - the system default and the allowed range;
     - the choices;
     - the last purge and the next scheduled purge;
     - the change history (newest first, the last 20).
   - `GET /api/organisations/{id}/retention/preview?days=N` (admins). How many of this organisation's transcripts would have their content purged at the next purge if the period became N days.
   - `PUT /api/organisations/{id}/retention` with `{retention_days: int | null}` (admins). It saves the value and records the change.
   - "No change" (the same value again) is accepted, and nothing is recorded.
6. **History:** a new `retention_changes` table: organisation, who, when, old value, new value. It is deleted with the organisation; the user is kept as null if their account is deleted.
7. **Next purge:**
   - The purge loop records when it last ran: in memory, plus a one-row timestamp in the database, so a restart doesn't lose it.
   - Next run = last run + `SHADOWLENS_PURGE_INTERVAL_HOURS`.
   - Before the first run it says "at the next start".
8. **Organisation page, "Data retention" section:**
   - Every member sees the current policy, what is kept for how long, and the next purge.
   - Admins also get:
     - a select to change the period;
     - a warning when the new period is shorter, naming how many conversations will be deleted at the next purge, with a confirmation dialog;
     - the change history.
9. **Docs:** a new `docs/retention.md` (the two stages, the order of precedence, organisation settings, the platform bounds, the schedule, history). The README "Data retention" section is updated and links to it. `docs/data_model.md` gets the new column and table.

## Amendments after the review
- The page asks the server for a preview on **every** change, and confirms whenever anything would be deleted. Before, it only did so when the period got shorter than the organisation's. A first period of 90 days could silently remove text that a member's 1-year preset kept.
- The preview of "System default" counts with no organisation period, so longer presets are not capped. Going back to the default is always allowed, even outside the bounds.
- The preview counts as of the next scheduled purge, not now.
- The warning says "by … at the latest", because an admin can run the purge sooner.
- History entries carry their id (React key). The purge time is recorded even after a failed run.
- A startup warning appears when the system default is outside the organisation bounds.
- Left as is: `POST /api/retention/purge` still purges every organisation (existing behaviour, #17). The transcript's `retention_preset` field is still the user's effective preset; the page uses `retention_days` and `retention_source`.

## Tests (TDD)
- **`tests/test_org_retention.py` (new):**
  - Effective period:
    - organisation setting only;
    - user preset only;
    - both (the shorter wins, see 2);
    - neither (the default).
  - The purge:
    - two organisations with different settings purge different transcripts on the same day;
    - the fallback to the default;
    - records still deleted after 365 days;
    - the transcript detail shows the expiry and where the period comes from.
  - Permissions:
    - an admin changes it;
    - a manager reads but cannot change (403);
    - another organisation's admin gets 404;
    - an API key gets 403;
    - out of range gives 422;
    - `null` resets.
  - Preview: counts only that organisation's unpurged transcripts that the new period would purge.
  - History: who, when, old and new values, newest first; nothing recorded for "no change".
  - Next purge: after a purge run, `next_purge_at` = last + interval.
- **Existing retention tests** stay green, updated where the period's label moved (337+ suite).
- **Frontend:** a pure `lib/retention.ts` (period labels, the warning text, choices) with node tests; tsc; lint; contrast; the design detector.

## Tasks
1. `retention.py`: an `effective_days(user_preset, org_days)` function and its source; the bounds from env; and a `policy()` update.
2. `db.py`:
   - the `retention_days` column;
   - the `retention_changes` and purge-state tables;
   - the purge using organisation days;
   - get and set with history;
   - the preview count;
   - the transcript detail fields.
3. `main.py`: the three endpoints; the purge loop records its run.
4. The frontend section (impeccable), the `lib/` helper and tests; the transcript detail label.
5. Docs.
6. Verify:
   - pytest, frontend tests, tsc, lint;
   - Docker with a temporary admin and organisation: change the period and see the warning count on synthetic old transcripts; run the purge and see the right ones purged; check a manager's read-only view;
   - screenshots at desktop and phone width;
   - delete the temporary data.
7. Final review by a separate reviewer (opus), then commit.

## Left for later
- Per-organisation findings retention (stage 2).
- Retention per team (with #56).
- A UI for per-user presets.
