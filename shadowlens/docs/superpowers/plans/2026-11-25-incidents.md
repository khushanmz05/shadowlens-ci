# Incidents Implementation Plan (#67 PR 4)

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Replace the old Incidents page (the classifier "findings feed") with the list of **confirmed incidents**: who confirmed each one and when, filterable by period and hazard, in the new design.

**Architecture:** Frontend only. Data comes from the existing `GET /api/transcripts?verdict=confirmed` (rows already carry `verdict.decided_by_name` and `verdict.decided_at`; notes are stripped for managers server-side). Pure, unit-tested logic in `lib/incidents.ts` (URL params, period filter on the confirmation date, hazard filter, newest-confirmed-first order); the page reuses the PR 3 building blocks (`cells.tsx`, `Pager`, `PageHeader`, states). The old `TranscriptTable`, `FilterBar` and `useFilteredRecords` become unused and are deleted with their CSS. `/api/incidents` stays: Reports still reads it until PR 5.

**Tech Stack:** React 19 + Vite + TypeScript, Tailwind v4 tokens, shadcn (Select, Table), react-router `useSearchParams`, Node's built-in test runner.

**Spec:** `docs/superpowers/specs/2026-11-12-frontend-redesign-design.md` (§6 vocabulary: "Incident: only a transcript with a Confirmed incident verdict"; §8: "Incidents: confirmed incidents with who confirmed them and when, filterable by period and hazard"; §10 acceptance criteria). Product context: `PRODUCT.md`.

## Global Constraints

- Everything in the PR 2/3 plans' Global Constraints still holds: tokens only, the §5 bans (no eyebrows, hero, icon tiles, coloured side borders, unicode-glyph icons), nothing under 12px, numbers and times tabular and right-aligned, §6 vocabulary, WCAG 2.2 AA, usable by keyboard at 1440/1024/390 with no page-level horizontal scroll, `prefers-reduced-motion` respected.
- Every transcript row carries the same fields in the same place as Needs attention and Transcripts: **Level, Hazard, Transcript (file + uploader), Confidence**, then this page's columns **Confirmed by** and **Confirmed** (date).
- The level, hazard and confidence are the classifier's *prediction*; the page never calls them anything else. Severity colours only on the level chip.
- Missing values read "Unavailable" (the shared `ConfidenceValue` in tables); a deleted confirmer reads "a former member" (as `verdictLine` does).
- Every number says what it counts and over which period ("3 confirmed incidents · last 30 days").
- Filter changes are announced in a `role="status"` live region (WCAG 4.1.3), mounted outside the conditional branches.
- Impeccable (user requirement, memory): read `reference/craft-floor.md` before UI edits; `impeccable detect --json` on changed directories; dual-agent `critique` of the page; harness screenshots `--label incidents-before` (before any change) and `--label incidents-after`.
- Unit tests (from `shadowlens/`): `docker run --rm --user "$(id -u):$(id -g)" -e TZ=Europe/Paris -v "$PWD/frontend":/app -w /app node:22-slim node --experimental-strip-types --test 'tests/*.test.ts'`. New modules import siblings as `./x.ts` and app types with `import type`.
- Verify: `npx tsc --noEmit -p tsconfig.app.json`, backend pytest stays 252 passed, `scripts/check-contrast.py`, Docker build (`docker compose up --build -d frontend`).
- Test data: synthetic rows via `db.save_transcript` + `db.set_verdict` in a temporary organisation with a temporary admin and manager; never upload; delete all of it at the end; users 2/4 and organisation 1 (41 transcripts) untouched.
- Commits carry no attribution lines. Branch `67-incidents`. No push until the user has tried it.

## Decisions (for the user to confirm with the plan)

- **Period** applies to the **confirmation date** (`verdict.decided_at`, local calendar days, as on Needs attention), not the upload date: an incident is dated by when it became one. Options: Last 7 days, Last 30 days, Last 90 days, **All time (default)** — incidents are rare and are a record, so nothing is hidden until the user narrows it. URL: `?period=7|30|90` (absent = all).
- **Hazard** filter: the five hazards from `HAZARDS`, URL `?hazard=<key>`.
- **Order:** newest confirmed first, fixed (no sortable columns: the spec asks for period and hazard only; YAGNI). Pages of 25 (`PAGE_SIZE`), URL `?page=`.
- **No note column:** notes stay on the detail page (they can quote the conversation; the detail page already handles who may read them).
- **Back link:** opened from Incidents, the detail page's back link reads "Incidents" and returns to the same filtered view. The detail page's `state.backTo` gains a `backLabel`, and Needs attention passes `backLabel: 'Needs attention'`.
- **Empty states:** no incidents at all → "No confirmed incidents" / "A transcript becomes an incident when an admin confirms it." / link "Go to Needs attention". None for the filters → "No incidents match these filters" naming the period, with "Clear filters".

## Review Focus

- **Tampered URL** (`?period=12`, `?hazard=weather`, `?page=999`, `?page=-1`): falls back to All time / all hazards / clamps the page; never a blank page. → `parseIncidentParams` + `paginate` tests (Task 1).
- **Confirmation timestamps without an offset** (stored before uploads carried one) are UTC and land on the right local day at a period boundary. → `filterIncidents` test with `'2026-11-17T23:30:00'` in Paris (Task 1).
- **An incident whose confirmer was deleted** (`decided_by_name: null`) shows "a former member", not a blank cell. → `confirmerName` test (Task 1).
- **A row the API returns as confirmed but with a missing `decided_at`** sorts last and is excluded only when a period is set. → `sortIncidents` / `filterIncidents` tests (Task 1).
- **Changing a filter while on page 3** goes back to page 1. → `withIncidentChange` test (Task 1), checklist (Task 2).

---

### Task 1: Incidents logic, unit-tested

**Files:**
- Create: `frontend/src/lib/incidents.ts`
- Test: `frontend/tests/incidents.test.ts`

**Interfaces:**
- Consumes: `localDayKey(iso)` from `./attention.ts`; `parseServerTime(iso)` from `./time.ts`; `HAZARD_KEYS`, `paginate`, `PAGE_SIZE` from `./transcriptList.ts`; `type Transcript` from `@/lib/types`.
- Produces:
  - `type IncidentPeriod = 7 | 30 | 90 | 'all'`, `INCIDENT_PERIODS: IncidentPeriod[] = [7, 30, 90, 'all']`, `PERIOD_LABELS: Record<IncidentPeriod, string>` = `{ 7: 'Last 7 days', 30: 'Last 30 days', 90: 'Last 90 days', all: 'All time' }`
  - `type IncidentParams = { period: IncidentPeriod; hazard: string; page: number }`, `DEFAULT_INCIDENT_PARAMS = { period: 'all', hazard: '', page: 1 }`
  - `parseIncidentParams(search: URLSearchParams): IncidentParams`
  - `incidentSearch(params: IncidentParams): URLSearchParams` (omits defaults)
  - `withIncidentChange(params, patch: Partial<IncidentParams>): IncidentParams` (non-page changes reset page to 1)
  - `filterIncidents(records: Transcript[], params: IncidentParams, today: Date): Transcript[]` — keeps only `verdict.verdict === 'confirmed'` (defensive), then hazard, then period: the confirmation day key is within the last N local days, today included (`periodStart = today − (N−1) days`).
  - `sortIncidents(records: Transcript[]): Transcript[]` — `decided_at` newest first, missing last, ties by id.
  - `confirmerName(record: Transcript): string` — `decided_by_name` or `'a former member'`.
  - `countLine(count: number, period: IncidentPeriod): string` — `"1 confirmed incident · last 7 days"`, `"3 confirmed incidents · all time"`.

- [ ] **Step 1: Write the failing tests** in `frontend/tests/incidents.test.ts` (fixture helper `incident(partial)` building a `Transcript` with a confirmed verdict; `today = new Date(2026, 10, 25, 12)`):
  - `parseIncidentParams: empty gives the defaults` → `deepEqual(parse(''), { period: 'all', hazard: '', page: 1 })`
  - `parseIncidentParams: unknown values fall back` → `parse('period=12&hazard=weather&page=-1')` equals defaults; `parse('period=30&hazard=fraud&page=2')` equals `{ period: 30, hazard: 'fraud', page: 2 }`
  - `incidentSearch omits defaults and round-trips` → `incidentSearch(DEFAULT_INCIDENT_PARAMS).toString() === ''`; round-trip of `{ period: 7, hazard: 'privacy_leak', page: 3 }`
  - `withIncidentChange resets the page unless the page changes` → from page 3, `{ hazard: 'fraud' }` → page 1; `{ page: 4 }` → 4
  - `filterIncidents: period counts today and N-1 days back, on the confirmation day` → decided `2026-11-19T10:00:00+01:00` is in `period: 7` (19 → 25 inclusive), `2026-11-18T10:00:00+01:00` is not; a row uploaded long ago but decided yesterday is in `period: 7`
  - `filterIncidents: offset-less confirmation times are UTC` → `decided_at: '2026-11-18T23:30:00'` is 19 Nov in Paris, so it is in `period: 7`
  - `filterIncidents: hazard, non-confirmed rows dropped, missing decided_at only dropped with a period` → false-alarm row never kept; row with `decided_at` missing kept for `all`, dropped for `30`
  - `sortIncidents: newest confirmed first, missing last` → ids in order
  - `confirmerName falls back to a former member` → `null` → `'a former member'`, `'Ana'` → `'Ana'`
  - `countLine: singular, plural, period wording` → `countLine(1, 7) === '1 confirmed incident · last 7 days'`, `countLine(3, 'all') === '3 confirmed incidents · all time'`, `countLine(0, 30) === '0 confirmed incidents · last 30 days'`

- [ ] **Step 2: Run the unit tests; expect FAIL** (`Cannot find module '../src/lib/incidents.ts'`).

- [ ] **Step 3: Implement `frontend/src/lib/incidents.ts`** with the interfaces above. Period start uses `localDayKey` on a `Date` built from `today` minus N−1 days at local midnight; compare day keys as strings (as `transcriptList.ts` does).

- [ ] **Step 4: Run the unit tests; expect all PASS** (existing 25 + the new ones).

- [ ] **Step 5: Commit** `feat: incidents list logic (period on confirmation date, hazard, order)`.

### Task 2: The Incidents page

**Files:**
- Create: `frontend/src/components/incidents/IncidentTable.tsx`
- Create: `frontend/src/components/incidents/IncidentToolbar.tsx`
- Modify: `frontend/src/pages/Incidents.tsx` (rewrite)
- Modify: `frontend/src/pages/TranscriptDetail.tsx` (back label from `state.backLabel`)
- Modify: `frontend/src/components/attention/AttentionTable.tsx` (pass `backLabel: 'Needs attention'`)

**Interfaces:**
- Consumes: Task 1 exports; `CELL_CLASS`, `HEAD_CLASS`, `FileCell`, `ConfidenceValue` from `components/transcripts/cells`; `Pager` (`page, pageCount, start, end, total, onPage`); `LevelBadge`; `HazardLabel`, `HAZARDS`; `PageHeader`; `EmptyState`, `ErrorState`, `TableSkeleton`; shadcn `Select`.
- Produces: `IncidentTable({ rows: Transcript[]; linkState: { backTo: string; backLabel: string } })`; `IncidentToolbar({ params: IncidentParams; onChange: (patch: Partial<IncidentParams>) => void })`. Detail-page link state is `{ backTo: string; backLabel: string }`; a `backTo` without `backLabel` reads "Back".

- [ ] **Step 0: Capture the before set** with the harness, `--label incidents-before` (see `scripts/screenshots/README.md`), and read `reference/craft-floor.md`.
- [ ] **Step 1: Write the checklist first** — scratchpad `incidents.mjs` (Playwright, same helpers as `transcripts.mjs`), seeded with: 6 confirmed incidents (decided today, 3, 10, 40 and 100 days ago, one with a deleted confirmer, hazards privacy_leak/fraud/illegal_content), 2 false alarms, 3 awaiting a verdict; a second empty organisation. Items:
  1. header "Incidents", description line equals `countLine(6, 'all')`, rows are exactly the 6 confirmed, newest confirmed first;
  2. each row: level chip, hazard label, file + uploader, confidence, confirmer ("a former member" for the deleted one), confirmation date right-aligned;
  3. `period=30` → 3 rows, URL `?period=30`, live region says "3 confirmed incidents · last 30 days";
  4. hazard = Fraud → only fraud rows; filters combine; page resets to 1;
  5. no-match → "No incidents match these filters", Clear filters restores all;
  6. empty organisation → "No confirmed incidents" with a link to Needs attention;
  7. tampered URL `?period=12&hazard=weather&page=999` → defaults, 6 rows;
  8. row link → detail; back link reads "Incidents" and returns to `/incidents?period=30`; from Needs attention it still reads "Needs attention";
  9. manager: same list, no notes anywhere on the page;
  10. keyboard: both selects, Clear filters, row links reachable with visible focus; no text under 12px; no horizontal scroll at 390; no page errors.
- [ ] **Step 2: Run it against the current build; expect most items FAIL** (old findings-feed page).
- [ ] **Step 3: Build `IncidentToolbar`** — two labelled shadcn Selects ("Period": `PERIOD_LABELS`; "Hazard": "All hazards" + `HAZARDS` labels, sentinel `'all'`) and "Clear filters (n)" shown only when a filter is set; wraps below sm.
- [ ] **Step 4: Build `IncidentTable`** — columns Level, Hazard, Transcript, Confidence (right), Confirmed by, Confirmed (right, `<time dateTime>` with `longDate`); `min-w-[640px]` inside a horizontally scrolling section (as Transcripts); `FileCell` links with `linkState`.
- [ ] **Step 5: Rewrite `pages/Incidents.tsx`** — fetch `/transcripts?verdict=confirmed` with a cancelled-flag guard; `PageHeader` title "Incidents", description `countLine(filtered.length, params.period)` once loaded; toolbar; live region; skeleton / error with retry / the two empty states / table + `Pager`; filter changes `replace`, page changes push; `linkState = { backTo: pathname + search, backLabel: 'Incidents' }`.
- [ ] **Step 6: Back label** — in `TranscriptDetail.tsx` read `state.backLabel` (string) with `backTo`; `AttentionTable` passes `backLabel: 'Needs attention'`; the existing `detail.mjs` item 12 must still pass.
- [ ] **Step 7: tsc, unit tests, rebuild, `incidents.mjs` ALL PASS, `detail.mjs` and `attention.mjs` still pass** (re-seed between destructive runs); screenshots at 1440/1024/390 (admin, filtered, empty, manager) viewed and fixed.
- [ ] **Step 8: Commit** `feat: Incidents lists confirmed incidents, by period and hazard`.

### Task 3: Remove the old list stack, review and screenshots

**Files:**
- Delete: `frontend/src/components/transcripts/TranscriptTable.tsx`, `frontend/src/components/FilterBar.tsx`, `frontend/src/hooks/useFilteredRecords.ts`
- Modify: `frontend/src/components/states.tsx` (drop `LegacyErrorState` / `FilteredEmptyState` if nothing imports them), `frontend/src/App.css` (dead rules only)

- [ ] **Step 1: Confirm each file is unused** (`grep -rn` over `frontend/src`), delete it, then remove `App.css` rules whose classes no remaining `.tsx` uses (exact-string removal, never a parser; shared groups lose only the dead member). Candidates: `filter-*`, `empty-clear`, `file-cell`, `file-icon`, `metric-cell`, `result-count`. `DataTable.tsx` and its `th-sort`/`table-*` rules stay (Usage trends and Reports use them).
- [ ] **Step 2: tsc; rebuild; rerun `check.mjs`, `shell.mjs`, `attention.mjs`, `transcripts.mjs`, `detail.mjs`, `incidents.mjs`** — all pass.
- [ ] **Step 3: Impeccable critique** (dual-agent: A design review from screenshots + source, B `detect` + in-page scan) of Incidents at 1440/1024/390 (all, filtered, no-match, empty, manager). Fix what breaks a Global Constraint or the spec; record the rest in the ledger.
- [ ] **Step 4: Harness `--label incidents-after`**; full checks: unit, tsc, pytest 252, contrast, `detect` 0.
- [ ] **Step 5: Commit** `chore: remove the old incidents list and filter bar` (and `fix: …` for critique fixes). Then the final whole-branch review (opus), one fix pass, and delete the temporary data.
