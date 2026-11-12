# Needs Attention Page Implementation Plan (#67, PR 2)

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Replace the Overview page with **Needs attention** at `/`: three labelled counts, the awareness strip, and the table of transcripts awaiting a verdict, with a 7/14/30-day period.

**Architecture:** One unpaginated fetch of `GET /api/transcripts` (already decorated with `level`, `hazard`, `confidence`, `verdict`, `uploaded_by_name`); all bucketing happens in a pure module `src/lib/attention.ts` that works in the browser's local days and is unit-tested with Node's built-in test runner (no new dependency). Three small presentational components under `src/components/attention/` and one page `src/pages/NeedsAttention.tsx`; period and selected day live in the URL. No backend change.

**Tech Stack:** React 19, React Router 7 (`useSearchParams`), TypeScript, Tailwind v4 tokens, shadcn `Select`/`Table`/`Button`, lucide-react, `node --test` in `node:22-slim` (Docker), Playwright image for checks and screenshots.

**Spec:** `shadowlens/docs/superpowers/specs/2026-11-12-frontend-redesign-design.md` (§5 strip, §6 vocabulary, §7 IA, §8 Needs attention, §10 acceptance); direction contract `shadowlens/.impeccable/surfaces/frontend-src-app-tsx.md`; sketch `shadowlens/.impeccable/mocks/decision/assigned.html` (its "vs previous" deltas are overruled by spec §8/§11: no deltas).

## Global Constraints

- Severity colours only for levels and verdicts; tokens from `src/index.css` only (no hex in TSX). No eyebrow labels, hero, tinted icon tiles, coloured side borders, gradients, shadows on data surfaces, unicode glyph icons, browser dialogs.
- Atkinson Hyperlegible; nothing under 12px; numbers `tabular-nums`, right-aligned in tables.
- Every number says what it counts and over which period.
- Vocabulary (§6): *Flagged*, *Needs review*, *Cleared*; *Confirmed incident*, *False alarm*; *awaiting a verdict*; hazard labels from `HAZARDS` in `components/HazardLabel.tsx`.
- WCAG 2.2 AA: 4.5:1 text, visible focus, keyboard operable, targets ≥ 24px, colour never the only cue.
- Motion: only the strip reveals left to right on first load, and not under `prefers-reduced-motion`.
- Usable at 1440, 1024, 390 with no horizontal page scroll.
- Verify: `cd frontend && npx tsc --noEmit -p tsconfig.app.json`; unit tests `docker run --rm --user "$(id -u):$(id -g)" -v "$PWD/frontend":/app -w /app node:22-slim node --experimental-strip-types --test 'tests/*.test.ts'` (from `shadowlens/`); backend `.venv/bin/python -m pytest tests -q` stays at 252 passed; app via `docker compose up --build -d`.
- Impeccable: read `reference/craft-floor.md` before the first UI edit; `impeccable detect --json frontend/src/pages frontend/src/components/attention` before each UI commit (directories, not files); `critique` on the finished page.
- Test data: never upload (paid classifier). Seed synthetic rows with `db.save_transcript` into a temporary organisation owned by a temporary admin; delete both afterwards. Never touch users 2/4 or organisation 1.
- Commit messages end with `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`. Branch `67-needs-attention`. No push until the user has tried it in the browser.

## Review Focus

- **Local day vs UTC day:** a transcript uploaded at 23:30 UTC belongs to the next day for a Paris user. Bucket by the browser's local date. → `localDayKey` tests in Task 1.
- **Tampered or stale URL** (`?days=99`, `?day=garbage`, a day outside the period after switching 30 → 7): falls back to 14 days / no day filter, never a blank page. → `parsePeriod`/`parseDay` tests in Task 1, URL items in Task 2's checklist.
- **Rows the classifier could not assess** (`level: null`) or with no `uploaded_at`: never counted as cleared, never crash the strip. → `dayStatus`/`summarise` tests in Task 1.
- **Badge and page disagree:** the sidebar badge counts every transcript awaiting a verdict, the page only the period. The page says how many older ones exist. → `summarise` `older` test in Task 1, checklist in Task 2.
- **Manager (no review permission) and empty organisation:** page renders the same counts and an honest empty state; nothing errors. → Task 2 checklist (empty temp organisation).

---

### Task 1: Attention logic, unit-tested

**Files:**
- Create: `frontend/src/lib/attention.ts`, `frontend/tests/attention.test.ts`
- Modify: `frontend/src/lib/types.ts` (add fields to `Transcript`), `frontend/src/lib/format.ts` (add `formatReceived`)

**Interfaces:**
- Produces (all in `src/lib/attention.ts` unless stated; type-only imports so Node can strip them):
  - `Transcript` gains `level?: Level | null; hazard?: string | null; confidence?: number | null; uploaded_by_name?: string | null` (`Level` from `components/LevelBadge`, imported with `import type`).
  - `type Period = 7 | 14 | 30`; `PERIODS: Period[] = [7, 14, 30]`; `parsePeriod(value: string | null): Period` (default 14).
  - `localDayKey(iso: string | null | undefined): string | null` → `YYYY-MM-DD` in local time; null when missing or unparsable.
  - `periodDays(today: Date, period: Period): string[]` → keys oldest first, last = today.
  - `parseDay(value: string | null, days: string[]): string | null` → the value only if it is one of `days`.
  - `isAwaitingVerdict(t: Transcript): boolean` → level flagged or needs_review and no verdict.
  - `type DayStatus = 'flagged' | 'needs_review' | 'cleared' | 'unassessed' | 'empty'`; `dayStatus(records: Transcript[]): DayStatus`.
  - `DAY_STATUS_LABELS: Record<DayStatus, string>` = flagged `Flagged, awaiting a verdict or confirmed incident`; needs_review `Needs review, awaiting a verdict`; cleared `All cleared or false alarm`; unassessed `Not assessed`; empty `No transcripts`.
  - `type DaySummary = { key: string; status: DayStatus; count: number }`.
  - `type AttentionSummary = { days: DaySummary[]; flagged: number; needsReview: number; resolved: number; queue: Transcript[]; older: number }`; `summarise(records: Transcript[], period: Period, today: Date): AttentionSummary`.
  - `src/lib/format.ts`: `formatReceived(iso: string | null | undefined, now: Date): string`.

- [ ] **Step 1: Write the failing tests** in `frontend/tests/attention.test.ts` (`node:test` + `node:assert/strict`, import `../src/lib/attention.ts` and `../src/lib/format.ts`; run with `TZ=Europe/Paris` set inside the test command so local-day cases are deterministic). Build records with a helper `t(partial)` giving `id`, `filename`, `uploaded_at`. Cases:
  - `parsePeriod`: `'7'→7`, `'30'→30`, `null→14`, `'99'→14`, `'abc'→14`.
  - `localDayKey('2026-11-11T23:30:00+00:00') === '2026-11-12'` (Paris); `localDayKey(undefined) === null`; `localDayKey('nope') === null`.
  - `periodDays(new Date(2026, 10, 12, 9), 7)` deep-equals `['2026-11-06', …, '2026-11-12']` (length 7, last today); length 30 for 30.
  - `parseDay('2026-11-12', days) === '2026-11-12'`; `parseDay('2026-10-01', days7) === null`; `parseDay('x', days) === null`.
  - `dayStatus([]) === 'empty'`; flagged without verdict → `'flagged'`; needs_review with `confirmed` verdict → `'flagged'`; flagged with `false_alarm` + cleared → `'cleared'`; needs_review without verdict + cleared → `'needs_review'`; only `level: null` → `'unassessed'`; `level: null` + cleared → `'unassessed'` (a day is green only when every row is cleared or false alarm).
  - `summarise` over a fixture with today 2026-11-12, period 7: rows on 11-12 (flagged, no verdict), 11-12 (needs_review, no verdict, later time), 11-10 (flagged, false_alarm), 11-09 (cleared), 11-08 (needs_review, confirmed), 10-20 (flagged, no verdict, outside period), one row with no `uploaded_at` (flagged, no verdict). Expect `flagged 1`, `needsReview 1`, `resolved 2` (false alarm + cleared; the confirmed one counts in none of the three), `queue` ids newest first `[needs_review 11-12, flagged 11-12]`, `older 2` (the 10-20 row and the undated row: awaiting a verdict but not in the period), `days.length 7`, statuses for 11-12 `flagged`, 11-10 `cleared`, 11-08 `flagged`, 11-11 `empty`, counts per day match.
  - `formatReceived` with `now = new Date(2026, 10, 12, 15)`: same day 09:05 → `'Today 09:05'`; previous day 14:03 → `'Yesterday 14:03'`; 2026-11-09 → `'9 Nov'`; a 2025 date → `'9 Nov 2025'`; `undefined` → `'Unknown'`.

- [ ] **Step 2: Run to verify RED.** Run (from `shadowlens/`): `docker run --rm --user "$(id -u):$(id -g)" -e TZ=Europe/Paris -v "$PWD/frontend":/app -w /app node:22-slim node --experimental-strip-types --test 'tests/*.test.ts'`. Expected: FAIL, module `attention.ts` not found.

- [ ] **Step 3: Implement** the Interfaces above. `localDayKey` builds the key from `getFullYear/getMonth/getDate` of `new Date(iso)` (NaN → null). `summarise`: bucket by `localDayKey`; counts and day statuses use only rows whose key is in `periodDays`; `resolved` = verdict `false_alarm`, or level `cleared` without a `confirmed` verdict; `queue` = in-period rows with `isAwaitingVerdict`, sorted by `uploaded_at` descending; `older` = rows with `isAwaitingVerdict` not in the period. `formatReceived` uses `en-GB` 24-hour `HH:MM` and `day month` (`'9 Nov'`), adding the year only when it differs from `now`'s.

- [ ] **Step 4: Run to verify GREEN.** Same command. Expected: all tests pass, 0 failures. Then `cd frontend && npx tsc --noEmit -p tsconfig.app.json` → no output.

- [ ] **Step 5: Commit** `feat: needs-attention day buckets and counts (unit-tested)`.

### Task 2: The Needs attention page at `/`

**Files:**
- Create: `frontend/src/components/attention/LevelCounts.tsx`, `frontend/src/components/attention/AwarenessStrip.tsx`, `frontend/src/components/attention/AttentionTable.tsx`, `frontend/src/pages/NeedsAttention.tsx`; scratchpad `check/seed_attention.py`, `check/attention.mjs`
- Modify: `frontend/src/App.tsx` (`/` → `NeedsAttention`), `frontend/src/index.css` (strip reveal keyframes only)

**Interfaces:**
- Consumes: Task 1's `summarise`, `periodDays`, `parsePeriod`, `parseDay`, `PERIODS`, `DAY_STATUS_LABELS`, `formatReceived`; `PageHeader`, `LevelBadge`, `HazardLabel`, `EmptyState`, `ErrorState`, `TableSkeleton`, `getJson`, `buttonVariants`, `Select*`, `Table*`.
- Produces:
  - `LevelCounts({ flagged, needsReview, resolved, period }: { flagged: number; needsReview: number; resolved: number; period: Period })`: three bordered surfaces in one row (stack below `sm`), each a level dot + number (26px bold, tabular) + label `flagged, awaiting a verdict` / `need review, awaiting a verdict` / `cleared or false alarm`. One shared caption under the row is not needed: the page description names the period.
  - `AwarenessStrip({ days, selected, onSelect }: { days: DaySummary[]; selected: string | null; onSelect: (key: string | null) => void })`: section titled `Highest unresolved level per day` with the date range on the right; one `<button aria-pressed>` per day showing the day number and the short weekday (`Today` for the last cell); `aria-label` = `<weekday> <d Mon>: <DAY_STATUS_LABELS[status]>, <n> transcript(s)` plus `, today`; clicking the selected day clears it. Fill: flagged `bg-flagged text-white`, needs_review `bg-review text-ink`, cleared `bg-cleared-bg text-cleared-ink`, unassessed and empty `bg-ground text-muted-ink` with a hairline border (empty also gets a dashed border so the two greys differ in shape). Today: 2px `ink` outline and the word `Today`; selected: 2px `focus` ring plus `aria-pressed`. Grid: one row of `days.length` columns from `md`, 7 columns below (`grid-cols-7`), cell min height 44px. Legend lists all five statuses as text with a swatch. Reveal: `motion-safe:` animation `strip-in` (opacity 0→1, 6px translate) with `animation-delay: calc(var(--i) * 18ms)`, keyframes added in `index.css`.
  - `AttentionTable({ rows, now }: { rows: Transcript[]; now: Date })`: columns Level, Hazard, Transcript (filename bold, `uploaded by <uploaded_by_name>` muted below, omitted when null), Confidence (right, `Math.round(confidence*100)%`, `—` when null), Received (right, `formatReceived`, `<time dateTime>`), and a `Review` link to `/transcripts/:id` with `<span className="sr-only"> <filename></span>`. Wrapped in `overflow-x-auto` so 390px scrolls the table, not the page.
  - `NeedsAttention()` default export: reads `days` and `day` from `useSearchParams` via `parsePeriod`/`parseDay`; fetches `getJson<Transcript[]>('/transcripts')` once (retry re-runs it); `PageHeader` title `Needs attention`, description `Flagged and needs-review transcripts awaiting a verdict · last <n> days`, actions = period `Select` (labelled `Period`, items `Last 7 days`/`Last 14 days`/`Last 30 days`; changing it drops `day`) and an `Upload transcripts` link styled `buttonVariants()`. Body order: `LevelCounts`, `AwarenessStrip`, then the queue section titled `Awaiting a verdict` with `newest first · <n> transcript(s)` (or `received <d Mon>` plus a `Show all days` button when a day is selected), then `AttentionTable` or the empty state. Empty states: whole period → `EmptyState` title `Nothing needs attention`, description `No flagged or needs-review transcripts are awaiting a verdict in the last <n> days.`, action link `View all transcripts` → `/transcripts`; selected day → title `Nothing awaiting a verdict on <weekday d Mon>` with `Show all days`. When `older > 0`: a muted line below the table, `<older> more awaiting a verdict were received before this period.` plus `Show the last 30 days` (when period < 30) or `View all transcripts`. Loading: skeleton counts row, skeleton strip, `TableSkeleton columns={6}`. Error: `ErrorState` with retry. A page-local `now` is taken once per load.

- [ ] **Step 1: Write the failing checklist.** Read `reference/craft-floor.md` first. In the scratchpad `check/`, write `seed_attention.py` (run with `docker compose exec -T backend python - <email>`; creates organisation `Attention check` via `db.create_organisation(name, admin_id)` for the temporary admin `screenshots@example.test`, then `db.save_transcript` rows with explicit `uploaded_at` updates matching Task 1's fixture shape relative to today: 2 flagged awaiting (today, 3 days ago), 1 needs review awaiting (yesterday), 1 flagged with a `false_alarm` verdict, 1 cleared, 1 needs review with `confirmed`, 1 flagged awaiting 40 days ago; prints the organisation id) and `attention.mjs` (Playwright; signs in, sets the organisation header the way the app does, visits `/`). Checklist assertions:
  1. `h1` text is `Needs attention`; description contains `last 14 days`.
  2. Counts read `2 flagged, awaiting a verdict`, `1 need review, awaiting a verdict`, `2 cleared or false alarm`.
  3. 14 strip buttons; the last has `aria-label` ending `, today` and visible text `Today`; the day of the confirmed row is labelled `Flagged, awaiting a verdict or confirmed incident`.
  4. Table has 3 rows, first row is the newest; each row has a `Review` link to `/transcripts/<id>`.
  5. Text `1 more awaiting a verdict were received before this period` and a `Show the last 30 days` control; clicking it sets `?days=30`, the strip has 30 buttons and the table 4 rows.
  6. Clicking yesterday's cell sets `?day=<key>`, `aria-pressed=true`, table shows 1 row; clicking it again removes `day`.
  7. `/?days=99&day=garbage` renders 14 cells and 3 rows.
  8. Keyboard: Tab from the page start reaches the period select, Upload link, a strip cell and a Review link; Enter on a strip cell filters.
  9. At 390px: `document.documentElement.scrollWidth <= 390`.
  10. In a second, empty temporary organisation: `Nothing needs attention` and a `View all transcripts` link; counts read 0.
  11. No text node with computed font-size under 12px (sweep `*`).

- [ ] **Step 2: Run to verify RED.** Rebuild (`docker compose up --build -d`), create the temporary admin, run the seed, run `attention.mjs` (mount pattern from the scratchpad `check/` README line). Expected: item 1 fails (`h1` missing on the old Overview). With the seeded organisation active, also capture `--label needs-attention-before` with the harness now, while `/` is still the old Overview.

- [ ] **Step 3: Implement** the three components and the page per the Interfaces; route `/` to `NeedsAttention` in `App.tsx` (leave `Overview.tsx` for Task 3).

- [ ] **Step 4: Verify GREEN.** `npx tsc --noEmit -p tsconfig.app.json` → clean; unit tests still pass; rebuild and rerun `attention.mjs` → 11/11; `impeccable detect --json frontend/src/pages frontend/src/components/attention` → no findings on the new files (fix or ledger a ruling for each).

- [ ] **Step 5: Commit** `feat: Needs attention page with counts, awareness strip and queue`.

### Task 3: Navigation and Overview removal

**Files:**
- Modify: `frontend/src/components/layout/Sidebar.tsx`, `frontend/src/components/layout/AppShell.tsx`, `frontend/src/App.css`, `scripts/screenshots/capture.mjs`, `scripts/screenshots/README.md`
- Delete: `frontend/src/pages/Overview.tsx`

**Interfaces:**
- Consumes: Task 2's `NeedsAttention` at `/`.
- Produces: nav item `{ to: '/', label: 'Needs attention', icon: Inbox, end: true, badge: true }`; the shell no longer renders its own Upload button (pages carry it in `PageHeader`; old Transcripts and Incidents pages keep their own until their PRs); capture screen `['needs-attention', '/']` replaces `overview`.

- [ ] **Step 1: Extend the checklist** (`attention.mjs`): 12. the first nav link reads `Needs attention` and has `aria-current="page"` on `/`; 13. `/` has exactly one link named `Upload transcripts`; 14. `/transcripts` still has an upload link (old page's). Run → 12 and 13 fail.
- [ ] **Step 2: Implement:** nav item and icon; remove the shell's upload row and its now-unused imports; delete `Overview.tsx`; delete from `App.css` every selector no other file uses (check each with `grep -rn "<class>" frontend/src --include=*.tsx`): at least `hero-card`, `hero-logo-crop`, `stats-grid`, `stat-card`, `stat-icon`, `stat-label`, `trend-teaser`, `eyebrow.light`, and their media-query entries; selectors shared in a group (`.stat-card,.panel,.table-card`) lose only the dead member; rename the harness screen and its README list.
- [ ] **Step 3: Verify:** tsc clean; rebuild; `attention.mjs` 14/14; `check/shell.mjs` 15/15 (update its Overview expectation to Needs attention if it names it, ledgered); `check/check.mjs` every route renders.
- [ ] **Step 4: Commit** `feat: Needs attention replaces Overview in the navigation`.

### Task 4: Impeccable review, screenshots, cleanup

**Files:** fixes only, in Task 2/3 files.

- [ ] **Step 1:** Run impeccable `critique` on `/` (screenshots at 1440, 1024, 390 of the seeded organisation, before and after selecting a day). Fix every finding that breaks a Global Constraint or the direction contract; ledger the others as rulings.
- [ ] **Step 2:** Capture `--label needs-attention-after` with the harness (seeded organisation active); open `needs-attention-1440.png` and `-390.png` next to Task 2's `before` set and check them by eye.
- [ ] **Step 3:** Rerun everything: unit tests, tsc, `.venv/bin/python -m pytest tests -q` → 252 passed, `attention.mjs` 14/14, `shell.mjs` 15/15, `python3 scripts/check-contrast.py` → all ok, `impeccable detect` clean.
- [ ] **Step 4:** Delete the temporary organisations (`db.delete_organisation`) and the temporary users (`DELETE FROM users WHERE email=…`); confirm users 2 and 4, organisation 1 and its 41 transcripts are untouched (`SELECT COUNT(*)`).
- [ ] **Step 5:** Commit any fixes `fix: Needs attention review fixes`; leave the branch unpushed for the user's browser test.
