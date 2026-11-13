# Transcripts and Transcript Detail Implementation Plan (#67, PR 3)

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Rebuild the Transcripts list and the Transcript detail page in the Awareness-levels design: a dense, sortable, filterable list whose state lives in the URL, and a detail page that leads with the verdict summary.

**Architecture:** The list fetches `GET /api/transcripts` once (unpaginated, already decorated with `level`, `hazard`, `confidence`, `verdict`, `uploaded_by_name`) and does search, filters, sort and paging client-side in a pure, unit-tested module `src/lib/transcriptList.ts` driven by `useSearchParams`. The detail page keeps its one fetch of `GET /api/transcripts/{id}`; small pure helpers in `src/lib/transcriptDetail.ts` decide labels and which content state to show. Shared table cell styles move to `components/transcripts/cells.tsx` and the Needs attention table reuses them. The old `TranscriptTable`, `FilterBar`, `DataTable` and `useFilteredRecords` stay for Incidents, Usage trends and Reports until their PRs. No backend change.

**Tech Stack:** React 19, React Router 7, TypeScript, Tailwind v4 tokens, shadcn (`Select`, `Input`, `Button`, `Badge`, `Table`, `AlertDialog` via `ConfirmDialog`, `sonner`), lucide-react, Node test runner in `node:22-slim`, Playwright image for checks.

**Spec:** `shadowlens/docs/superpowers/specs/2026-11-12-frontend-redesign-design.md` (§5 raises, §6 vocabulary, §7 IA, §8 Transcripts and Transcript detail, §10 acceptance); direction contract `shadowlens/.impeccable/surfaces/frontend-src-app-tsx.md`.

## Global Constraints

- Everything in the Needs attention plan's Global Constraints still holds (tokens only, no bans, ≥ 12px, tabular right-aligned numbers, §6 vocabulary, WCAG 2.2 AA, usable at 1440/1024/390 with no page-level horizontal scroll, reduced motion respected).
- Every transcript row carries the same fields in the same place as Needs attention: Level, Hazard, Transcript (file + uploader), Confidence, then this page's extra columns.
- No `window.confirm/prompt/alert`; delete uses `ConfirmDialog`; success uses a toast.
- Managers: no verdict controls, no delete, no conversation text; the page says why in place.
- Unit tests: `docker run --rm --user "$(id -u):$(id -g)" -e TZ=Europe/Paris -v "$PWD/frontend":/app -w /app node:22-slim node --experimental-strip-types --test 'tests/*.test.ts'` (from `shadowlens/`); new modules import siblings as `./x.ts` and types with `import type`, so Node can load them.
- Verify: `npx tsc --noEmit -p tsconfig.app.json`, backend pytest stays 252 passed, `scripts/check-contrast.py`, `impeccable detect --json` on changed directories, Docker build.
- Test data: synthetic rows via `db.save_transcript` in a temporary organisation with a temporary admin and a temporary manager (`db.set_member_role`); never upload; delete all of it at the end; users 2/4 and organisation 1 untouched.
- Commits end with `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`. Branch `67-transcripts`. No push until the user has tried it.

## Review Focus

- **Tampered URL** (`?page=999`, `?sort=bogus`, `?level=red`, `?from=2026-13-40`, `from` after `to`): falls back to defaults, clamps the page, swaps the dates; never a blank page. → `parseListParams` / `paginate` tests (Task 1).
- **Changing search, a filter or the sort while on page 3** returns to page 1, so the user never lands on an empty page. → `withChange` test (Task 1), checklist (Task 2).
- **Rows with missing data** (`level: null`, no `confidence`, no `uploaded_at`, no verdict) sort last in both directions and don't break filters. → `sortTranscripts` / `filterTranscripts` tests (Task 1).
- **Manager opening a transcript**: no verdict form, no delete, no notes, an in-place explanation instead of the conversation. → `contentState` test (Task 3), manager checklist (Task 3).
- **A verdict or delete that fails** (network or 403): the note the admin typed is kept, the error is shown next to the control, nothing navigates away. → Task 3 checklist (request intercepted to fail).

---

### Task 1: List logic, unit-tested

**Files:**
- Create: `frontend/src/lib/transcriptList.ts`, `frontend/tests/transcriptList.test.ts`

**Interfaces:**
- Consumes: `localDayKey`, `parseServerTime` (`lib/attention.ts`, `lib/time.ts`), `Transcript`, `Level`, `HAZARDS` keys (`components/HazardLabel.tsx`; import the keys as a local constant list `HAZARD_KEYS = ['privacy_leak', 'fraud', 'illegal_content', 'policy_violation', 'other']` to keep the module free of React imports).
- Produces (`src/lib/transcriptList.ts`):
  - `PAGE_SIZE = 25`
  - `type SortKey = 'uploaded' | 'level' | 'hazard' | 'confidence' | 'verdict' | 'file'`; `type SortDir = 'asc' | 'desc'`
  - `type VerdictFilter = '' | 'none' | 'confirmed' | 'false_alarm'`
  - `type ListParams = { q: string; level: Level | ''; hazard: string; verdict: VerdictFilter; from: string; to: string; sort: SortKey; dir: SortDir; page: number }`
  - `DEFAULT_PARAMS: ListParams` = empty filters, `sort: 'uploaded'`, `dir: 'desc'`, `page: 1`
  - `parseListParams(search: URLSearchParams): ListParams` (unknown values → default; `page` integer ≥ 1; dates must be real `YYYY-MM-DD`; `from > to` → swapped)
  - `toSearch(params: ListParams): URLSearchParams` (omits defaults, keys `q level hazard verdict from to sort dir page`)
  - `withChange(params: ListParams, patch: Partial<ListParams>): ListParams` (any change other than `page` resets `page` to 1)
  - `activeFilterCount(params: ListParams): number` (q, level, hazard, verdict, from, to)
  - `filterTranscripts(records: Transcript[], params: ListParams): Transcript[]` (q: case-insensitive filename substring; level; hazard; verdict `none` = no verdict; from/to inclusive on `localDayKey(uploaded_at)`, undated rows excluded when either is set)
  - `sortTranscripts(records: Transcript[], sort: SortKey, dir: SortDir): Transcript[]` (level rank flagged > needs_review > cleared; verdict order confirmed > false_alarm; hazard and file by label/name; missing values last in both directions; ties: newest first, then id)
  - `paginate<T>(rows: T[], page: number, size?: number): { rows: T[]; page: number; pageCount: number; start: number; end: number }` (page clamped to `1..pageCount`, `pageCount ≥ 1`, `start`/`end` 1-based for "Showing 26–41 of 41", 0/0 when empty)

- [ ] **Step 1: Write the failing tests** (`tests/transcriptList.test.ts`, same `t()` helper style as `attention.test.ts`):
  - `parseListParams(new URLSearchParams(''))` deep-equals `DEFAULT_PARAMS`; `?level=red&sort=bogus&dir=up&page=-3&verdict=x` → defaults; `?page=2.5` → 1; `?page=3` → 3; `?from=2026-13-40` → `from ''`; `?from=2026-11-10&to=2026-11-01` → `from '2026-11-01', to '2026-11-10'`; `?q=%20report%20` → `q 'report'` (trimmed).
  - `toSearch(DEFAULT_PARAMS).toString() === ''`; round-trip `parseListParams(toSearch(p))` deep-equals `p` for a fully set `p`.
  - `withChange({ ...DEFAULT_PARAMS, page: 3 }, { level: 'flagged' }).page === 1`; `withChange(p3, { page: 4 }).page === 4`; `withChange(p3, { sort: 'file' }).page === 1`.
  - `filterTranscripts`: q `'REP'` matches `report.txt`; level; hazard `privacy_leak`; verdict `none` vs `confirmed`; from/to inclusive on local day with a naive UTC timestamp `'2026-11-09T23:30:00'` counting as 10 Nov in Paris; undated row excluded only when a date is set.
  - `sortTranscripts`: level desc gives flagged, needs_review, cleared, null; level asc gives cleared, needs_review, flagged, null (null last both ways); confidence desc with a null last; uploaded desc with an undated row last; equal levels ordered newest first.
  - `paginate(range(41), 2)` → `{ page: 2, pageCount: 2, start: 26, end: 41, rows.length: 16 }`; `paginate(range(41), 9).page === 2`; `paginate([], 1)` → `{ page: 1, pageCount: 1, start: 0, end: 0 }`.
- [ ] **Step 2: Run to verify RED.** Unit command. Expected: FAIL, `transcriptList.ts` not found.
- [ ] **Step 3: Implement** the Interfaces above.
- [ ] **Step 4: Verify GREEN.** Unit command → all pass (attention tests still pass); tsc clean.
- [ ] **Step 5: Commit** `feat: transcript list filtering, sorting and paging (unit-tested)` (include this plan file).

### Task 2: The Transcripts page

**Files:**
- Create: `frontend/src/components/transcripts/cells.tsx`, `frontend/src/components/transcripts/TranscriptToolbar.tsx`, `frontend/src/components/transcripts/TranscriptListTable.tsx`, `frontend/src/components/transcripts/Pager.tsx`; scratchpad `check/seed_transcripts.py`, `check/transcripts.mjs`
- Modify: `frontend/src/pages/Transcripts.tsx` (rewrite), `frontend/src/components/attention/AttentionTable.tsx` (use `cells.tsx`)

**Interfaces:**
- Consumes: Task 1's module; `PageHeader`, `LevelBadge`, `LEVEL_LABELS`, `HazardLabel`, `HAZARDS`, `VerdictBadge`, `EmptyState`, `ErrorState`, `TableSkeleton`, `formatReceived`, `getJson`, `buttonVariants`, `Select*`, `Input`, `Table*`.
- Produces:
  - `cells.tsx`: `HEAD_CLASS`, `CELL_CLASS` (the class strings now in `AttentionTable`), `FileCell({ record }: { record: Transcript })` (filename as a `Link` to `/transcripts/:id` when `link` is set, uploader line below), `formatConfidence(value: number | null | undefined): string` (`'92%'` / `'—'`).
  - `TranscriptToolbar({ params, onChange }: { params: ListParams; onChange: (patch: Partial<ListParams>) => void })`: one bordered toolbar row (wraps at narrow widths): search `Input` with a Search icon, `aria-label="Search file names"`, debounced 250 ms; `Select`s labelled `Level` (All levels / Flagged / Needs review / Cleared), `Hazard` (All hazards / each `HAZARDS` label), `Verdict` (Any verdict / Not reviewed / Confirmed incident / False alarm); two date `Input`s labelled `Uploaded from` / `to`; a `Clear filters (n)` ghost button only when `activeFilterCount > 0`.
  - `TranscriptListTable({ rows, sort, dir, onSort, now, linkState })`: columns Level, Hazard, Transcript (`FileCell` with the filename as the link, `state={{ from: linkState }}`), Confidence (right), Verdict (`VerdictBadge`), Uploaded (right, `formatReceived`). Every column is sortable: the header is a `<button>` inside a `<th aria-sort>`; clicking the active column flips the direction, a new column starts `desc` (`file` and `hazard` start `asc`); chevron icons, `aria-hidden`. Wrapper `overflow-x-auto`, table `min-w-[720px]`.
  - `Pager({ page, pageCount, start, end, total, onPage })`: `Showing <start>–<end> of <total>` (tabular) and `Previous` / `Next` secondary buttons, disabled at the ends; hidden when `pageCount === 1` except the count.
  - `Transcripts()` page: `PageHeader` title `Transcripts`, description `Every analysed transcript in <organisation name>` (from `useAuth().activeOrganisation`), action `Upload transcripts` link; then toolbar; then one surface with the table and pager. State from `parseListParams(useSearchParams())`; writes with `setParams(toSearch(withChange(...)), { replace: true })`, except page changes which push history. One fetch of `/transcripts` with retry. States: loading `TableSkeleton columns={6}`; error `ErrorState` + retry; no transcripts at all `EmptyState` `No transcripts yet` / `Upload .txt or .json conversations to analyse them.` / Upload link; filters match nothing `EmptyState` `No transcripts match these filters` / `Clear filters` button. Old `section.page`/legacy classes are not used.

- [ ] **Step 1: Write the failing checklist.** Read `reference/craft-floor.md`. `seed_transcripts.py` (same pattern as `seed_attention.py`): temporary admin `screenshots@example.test` + manager `manager@example.test` in a new organisation `Transcripts check`; 30 transcripts named `t-01.txt`…`t-30.txt` over the last 20 days, mixing flagged/needs-review/cleared, privacy and illegal-category hazards, 6 confirmed and 4 false-alarm verdicts, 1 with no classifier probabilities (`level null`), each with 3 parsed entries (`user`, `assistant`, `user`); plus `purged.txt` with `content_purged_at` set and its parsed entries deleted. `transcripts.mjs` items:
  1. `h1` `Transcripts`; one `Upload transcripts` link; `Showing 1–25 of 31`.
  2. Sort by Confidence: header gets `aria-sort="descending"`, URL `sort=confidence`; first row's confidence is the highest; click again → `ascending`, the `—` rows stay last.
  3. Level filter `Flagged` → URL `level=flagged`, every row's badge reads Flagged; `Clear filters (1)` visible.
  4. Search `t-0` (debounced) → URL `q=t-0`, only `t-0x` rows.
  5. Go to page 2 (`page=2`), then change Hazard → `page` removed from the URL.
  6. Reload `/transcripts?level=flagged&sort=file&dir=asc&page=1` → same state restored (Select shows Flagged, `aria-sort="ascending"` on Transcript).
  7. `/transcripts?page=999&sort=bogus&level=red` → page clamped, default sort, no error.
  8. A filter that matches nothing → `No transcripts match these filters`; its button clears everything.
  9. Keyboard: Tab reaches search, the three selects, both dates, a sort button, a file link and Next; focus visibly changes (compare computed `outline`/`box-shadow` before and after focus).
  10. 390 px: `scrollWidth <= 390`.
  11. No visible text under 12px.
- [ ] **Step 2: Run to verify RED** (rebuild, create temp users, seed, run). Expected: item 1 fails on `Showing 1–25 of 31`. Capture `--label transcripts-before` with the harness while the old page is still live.
- [ ] **Step 3: Implement** `cells.tsx` (and switch `AttentionTable` to it with no visual change), the toolbar, table, pager and page.
- [ ] **Step 4: Verify GREEN.** tsc clean; unit tests pass; rebuild; `transcripts.mjs` 11/11; `attention.mjs` still ALL PASS (re-seed `seed_attention.py` in the same run); `impeccable detect` on `frontend/src/pages frontend/src/components/transcripts frontend/src/components/attention` → 0.
- [ ] **Step 5: Commit** `feat: Transcripts list with URL-kept search, filters, sort and pages`.

### Task 3: The Transcript detail page

**Files:**
- Create: `frontend/src/lib/transcriptDetail.ts`, `frontend/tests/transcriptDetail.test.ts`, `frontend/src/components/transcripts/VerdictControls.tsx`, `frontend/src/components/transcripts/VerdictHistory.tsx`, `frontend/src/components/transcripts/Conversation.tsx`; scratchpad `check/detail.mjs`
- Modify: `frontend/src/pages/TranscriptDetail.tsx` (rewrite), `frontend/src/components/ReviewPanel.tsx` (keep only the exported types, `VERDICT_LABELS` and `verdictLine`, which other files import; the old panel component is deleted)

**Interfaces:**
- Consumes: `TranscriptDetail`, `Verdict`, `VERDICT_LABELS`, `verdictLine`, `LevelBadge`, `HazardLabel`, `VerdictBadge`, `ConfirmDialog`, `toast` from `sonner`, `downloadFile` (`auth.tsx`), `sendJson`, `getJson`, `parseServerTime`, `formatDay`, `unknownMetric`, `formatConfidence` (Task 2).
- Produces:
  - `lib/transcriptDetail.ts`: `roleLabel(role: string): string` (`user`/`human` → `Person`, `assistant`/`ai` → `AI assistant`, `system` → `System`, `tool` → `Tool`, anything else → `Unknown speaker`; case-insensitive); `type ContentState = 'restricted' | 'purged' | 'entries' | 'text' | 'empty'`; `contentState(detail: TranscriptDetail): ContentState` (restricted wins, then purged, then non-empty `parsed_entries`, then non-empty `content`, else empty); `retentionLine(detail: TranscriptDetail): string` (`Conversation kept until 12 Dec 2026 · findings until 12 Nov 2027`, `Conversation removed on 1 Nov 2026 under the retention policy · findings kept until …`, or `Retention dates unavailable`).
  - `VerdictControls({ transcriptId, onSaved })` (admins only): note `textarea` (labelled `Note (optional)`, 1000 max, counter), buttons `Confirm incident` (destructive variant) and `Mark as false alarm` (secondary); while saving both disabled and the pressed one reads `Saving…`; on success the note clears, `toast.success('Verdict saved')`, `onSaved(detail)`; on failure the note is kept and the error shows under the buttons in a `role="alert"` line.
  - `VerdictHistory({ verdict, history, canReadNotes })`: margin list, newest first, each `verdictLine` + note (notes only when present; the API already strips them for managers); `No verdict yet` when empty.
  - `Conversation({ detail })`: renders by `contentState`: `entries` → an ordered list of messages, each with the role label (bold, a lucide icon per role, `aria-hidden`) and the text `whitespace-pre-wrap break-words`; `text` → the raw text in a `pre` (wraps); `restricted` → `Conversation hidden` / `Managers see findings and metrics only. Conversation text is limited to organisation admins.`; `purged` → `Conversation removed` / `The text was deleted on <date> under the retention policy. Findings and metrics are kept until <date>.`; `empty` → `No conversation text was stored for this transcript.`
  - `TranscriptDetailPage()`: a back link `All transcripts` to `/transcripts` + `location.state?.from` (the list's search, so filters survive); `PageHeader` title = filename, description `Received <date time> · uploaded by <name>` (uploader part omitted when null), action `Download PDF` (secondary, `downloadFile`, errors as a toast). Then a two-column grid from `lg` (`minmax(0,1fr) 300px`): main column = summary surface (LevelBadge, HazardLabel, `<n>% confidence`, VerdictBadge in one row), `VerdictControls` when `permissions.review`, Findings (`dl`: Privacy leak probability, Illegal request category (label from `HAZARDS`, `None` for `none`) and its probability, Usage quality; `Unavailable` for nulls), Metrics (`dl` grid, `Characters, not tokens`), Conversation; margin = `Verdict history` then `Retention` (`retentionLine`). Below the grid, when `permissions.delete`: a separate `Danger zone` surface with one line of explanation and `Delete transcript` opening `ConfirmDialog` (`Delete <filename>?`, description `This permanently deletes the transcript, its findings and its verdicts. It cannot be undone.`, destructive); on success `toast.success('Transcript deleted')` and navigate to the back link target. Loading skeleton; `ErrorState` (with retry, and a link back) for errors including 404.

- [ ] **Step 1: Write the failing unit tests** for `roleLabel`, `contentState` (all five states; restricted beats purged), `retentionLine` (three forms, naive UTC timestamps).
- [ ] **Step 2: RED**, unit command → module not found.
- [ ] **Step 3: Implement** `transcriptDetail.ts`; **GREEN** → unit tests pass.
- [ ] **Step 4: Write the failing checklist** `detail.mjs` (seeded data from Task 2):
  1. Admin opens a flagged `t-xx` from the list with `level=flagged` set: `h1` is the filename; summary shows Flagged, a hazard and `% confidence`; back link `href` contains `level=flagged`.
  2. Messages render with `Person` and `AI assistant` labels in order.
  3. Type a note, intercept `PUT …/verdict` with a 500 once: error `role=alert` shown, note still in the textarea; then (no intercept) `Confirm incident` → toast `Verdict saved`, summary shows `Confirmed incident`, history margin lists it with the note.
  4. `Download PDF` triggers a download.
  5. Danger zone: `Delete transcript` opens a dialog; Cancel closes it; confirm deletes, toast `Transcript deleted`, URL back on `/transcripts?level=flagged`, row gone.
  6. `purged.txt`: `Conversation removed` text with dates; no messages.
  7. Manager: no `Confirm incident`, no `Delete transcript`, `Conversation hidden`, history shows no notes, `Download PDF` present.
  8. `/transcripts/999999` → error state with a working link back.
  9. Keyboard: Tab reaches back link, Download PDF, note, both verdict buttons, Delete; focus visibly changes.
  10. 390 px: no horizontal scroll; 1024 px: margin stacks below without overlap.
  11. No visible text under 12px; no `window.confirm` (stub it to throw and assert it is never called).
- [ ] **Step 5: RED** (current old page) → item 2 fails (`Person` label missing).
- [ ] **Step 6: Implement** the components and page; delete the old panel from `ReviewPanel.tsx`.
- [ ] **Step 7: GREEN**: tsc; unit; rebuild; `detail.mjs` 11/11; `transcripts.mjs` still 11/11 (re-seed first, since item 5 deletes a row); `impeccable detect` → 0.
- [ ] **Step 8: Commit** `feat: Transcript detail leads with the verdict summary`.

### Task 4: Clean-up, review and screenshots

**Files:**
- Modify: `frontend/src/App.css`, `README.md`, `frontend/src/components/transcripts/TranscriptTable.tsx` (comment only)

- [ ] **Step 1:** Delete from `App.css` every rule whose classes no remaining `.tsx` uses (check each class with `grep -rn` over `frontend/src`; shared groups lose only the dead member; exact-string removal, never a CSS parser). Candidates: `detail-*`, `retention-note`, `purged-state`, `review-*`, `metric`, `metric-grid`, `finding` (not `finding-*`), `transcript-content`, `back-button`, `danger-button`, `secondary-button`, `search`, `toolbar`. Fix the README's Overview lines (Needs attention) and the `TranscriptTable` comment (Incidents only).
- [ ] **Step 2:** tsc; rebuild; `check.mjs` (every route renders), `shell.mjs`, `attention.mjs`, `transcripts.mjs`, `detail.mjs` all pass (re-seed between destructive runs). The shell's old focus-ring failure on `/transcripts` must now pass.
- [ ] **Step 3:** impeccable `critique` from screenshots of both pages at 1440, 1024, 390 (list default, filtered, empty; detail admin, manager, purged). Fix what breaks a Global Constraint or the direction contract; ledger the rest.
- [ ] **Step 4:** Harness `--label transcripts-after`; full checks again: unit, tsc, pytest 252, contrast, detect.
- [ ] **Step 5:** Commit `chore: remove legacy transcript styles` (and `fix: …` for critique fixes). Delete temporary organisations and users; confirm users 2/4 and organisation 1 with 41 transcripts are untouched.
