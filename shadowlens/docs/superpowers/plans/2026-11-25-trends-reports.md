# #67 PR 5: Usage trends and Reports

Spec: `docs/superpowers/specs/2026-11-12-frontend-redesign-design.md` §5, §8 ("Usage trends and Reports (findings report + PDF): same components; Reports shows real verified-incident counts"), §10.

## Global constraints
- Branch `67-trends-reports` from main at 4cfcc56. TDD for every piece of logic. The impeccable skill is required: read the craft floor, take harness screenshots before and after, run a dual-agent critique and `impeccable detect`.
- Use the same components as PRs 2 to 4: `PageHeader`, `ui/table` (with `label`), shadcn `Select`, `EmptyState`/`ErrorState`/`TableSkeleton`, `HazardLabel`. Use only the theme tokens. No eyebrows, icon tiles, stat-card templates, text under 12px or `window.*` dialogs.
- Severity colours (red, amber, green) are for severity only. Usage quality is an ordered scale from poor to excellent, so it gets a **single-hue sequential ramp** taken from the slate-blue shell. A transcript with no classification is shown as a neutral hatched grey. Run the ramp through the dataviz validator against the surface.
- Every number says what it counts and over which period (§10). Counts use tabular figures and are right-aligned.
- Docker check with temporary organisations and accounts and synthetic data, deleted afterwards. Use no real uploads. Commit locally. Push only after you have tested in the browser.

## Decisions
### Usage trends (`/trends`)
1. **The URL keeps the view:** `?bucket=day|week` (month is the default and is omitted) and `?breakdown=user` (none is omitted; any other value falls back). Unknown values fall back to the defaults. Changes replace the history entry.
2. **Header:** title "Usage trends". The description names the range, e.g. "41 transcripts · Mar 2026 – Nov 2026 · monthly". The controls are two Selects ("Grouped by", "Breakdown") with visible labels, the same pattern as on Incidents.
3. **Counts row:** four plain counts in the `LevelCounts` card style, with no icons: transcripts, classified, without a quality label, average score "3.42 / 5" ("Not available" when nothing is classified).
4. **Chart:** one stacked bar per period showing how many transcripts fall into each quality level, on the sequential ramp, with hatched grey for "No classification".
   - Thin bars with a 2px gap between segments and a recessive axis.
   - A legend in the order poor → excellent → no classification.
   - Hover and keyboard focus on a bar show a tooltip with the period, the count per level and the average. Each bar is a focusable element with a full `aria-label`.
   - Periods scroll horizontally when there are many, for example daily buckets.
5. **Table view:** the "Period detail" table is the chart's table view. Columns: Period, Transcripts, Classified, No classification, Average score, and one column per level. It uses `ui/table` with fixed period order, not sortable.
6. **Breakdown:** "By uploader" shows a table with the same columns keyed by uploader, largest first. *Amended during execution:* the API's "team" grouping is the organisation, and the app always scopes to the active organisation, so a Team breakdown would always be a single row. It is dropped (principle 4: nothing on screen that does nothing). Unassigned transcripts and the "breakdown unavailable" reason show as one muted line. With no breakdown chosen, the section isn't rendered: no "choose above" hint panel.
7. **Notes** become one muted line each, below the counts: transcripts without a quality label, transcripts without an upload date, and how the score is computed (poor 1 → excellent 5). No coloured notice boxes.
8. **States:**
   - An empty organisation gets an `EmptyState` saying "No transcripts yet", with a link to Upload.
   - Loading shows a skeleton.
   - An error shows an `ErrorState` with Try again.
   - The previous data stays visible while a new bucket loads.

### Reports (`/reports/findings`)
9. **Header:** title "Reports". The description is "Findings across N analysed transcripts · all time". The **Download PDF** button sits in the header.
10. **Real verified counts:** a counts row with:
    - Analysed transcripts.
    - **Confirmed incidents**: verdict = confirmed.
    - **False alarms**.
    - **Awaiting a verdict**: the same definition as Needs attention, `isAwaitingVerdict`.
    The old "Findings feed matches" and "Categories" counts are removed.
11. **By hazard table:** a row for each of the five hazards, in the same order and with the same labels as everywhere else. Columns:
    - **Predicted**: transcripts the classifier flagged or marked for review with that hazard.
    - **Confirmed incidents**.
    - **False alarms**.
    Each count links to Transcripts or Incidents pre-filtered on that hazard and verdict. A note says that predictions come from the classifier and confirmations come from an admin.
12. **The per-transcript card list is removed from the page.** It repeats the Transcripts page, and Transcripts already sorts and filters these fields better. The PDF keeps the full per-transcript listing.
13. **Data:** a single `GET /api/transcripts` with counts computed in a pure `lib/reports.ts`. The page no longer calls `/api/incidents`.
14. **PDF (backend):**
    - `build_findings_pdf(transcripts)` drops the `incidents` argument and the "Findings feed matches" lines.
    - The summary lists analysed transcripts, confirmed incidents, false alarms, awaiting a verdict, then hazard counts with the same labels as the page.
    - Each transcript shows its level, hazard and verdict instead of the "feed match" status.
    - Both PDF endpoints (organisation and single transcript) stop calling `db.list_incidents`.
    - Backend tests are written first: the content of each count line, and no "feed" wording.

### Clean-up
15. Delete `components/DataTable.tsx`; both of its users are rewritten. Remove the dead `App.css` rules: `trend-*`, `segmented*`, `stat-*`, `report-*`, `finding-*`, `category-*`, `filter-field`, `table-card`, `result-count`, `level-*`, and any other selector that no longer has a user (checked with grep).
16. **`GET /api/incidents` and `db.list_incidents`:** after this PR nothing in the app uses them. **Recommended: remove both**, along with their tests in `test_filters.py`, `test_api.py` and `test_access.py`, keeping the access and redaction assertions by pointing them at `/api/transcripts`. The alternative is to keep the endpoint and leave its removal for later.

## Review focus
- Every number has a label and a period, and Reports' counts match Incidents and Needs attention for the same organisation.
- The quality ramp passes the validator and never uses severity colours. The chart is usable with the keyboard, and the table view carries the same numbers.
- Manager view: Reports works for managers, with no transcript content. The PDF still has no conversation text.
- 1440, 1024 and 390 widths, keyboard only, contrast.

## Tasks
1. **Trends logic (TDD):** `lib/trends.ts` with parse and serialise for the URL, the range line, score formatting, and the chart's per-bar segments and aria-label. Unit tests.
2. **Usage trends page:** components `components/trends/` (TrendToolbar, TrendCounts, QualityChart, TrendTable) and a rewritten `pages/UsageTrends.tsx`. Validate the ramp and add it as tokens to `index.css`.
3. **Reports logic (TDD):** `lib/reports.ts` with the counts and the by-hazard rows, plus links. Unit tests.
4. **Reports page:** rewritten `pages/FindingsReport.tsx` and `components/reports/HazardSummary.tsx`.
5. **PDF (TDD, backend):** new tests, then the `report_pdf.py` and `main.py` changes.
6. **Clean-up:** delete DataTable and the dead CSS. If decision 16 is approved, remove `/api/incidents`, `db.list_incidents` and their tests.
7. **Verify:**
   - Unit tests, tsc, pytest, contrast and detect.
   - A Docker checklist with synthetic data covering bucket and breakdown URLs, chart keyboard and tooltip, table view, empty organisation, manager view, Reports counts against Incidents, both PDFs, and the 390 width.
   - All routes.
   - Screenshots from before and after, the critique, and a final review.

## As built (amendments after the critique and final review)
- **Counts (decision 3):** two tiles instead of four, "2.70 / 5 average quality score" and "30 of 34 transcripts have a quality label". The four tiles repeated one fact, and the critique asked the page to lead with its answer. Missing data has one name everywhere: "No quality label".
- **Chart (decision 4):**
  - The average score is printed above each bar for months and weeks.
  - Each period is a focusable list item whose screen-reader text gives every count. The list is one Tab stop (roving tabindex), and the arrow keys, Home and End move between periods.
  - Hovering never scrolls the page. The keyboard outline shows only for keyboard focus.
  - A hint line explains the averages, sideways scrolling and the keys.
  - Quality ramp: #7499b8 → #12324a, every step at least 3:1 on white. The hatched fill is #7a8894.
- **Table view (decision 5):** "Numbers by period", inside a disclosure, open by default for months. Columns: Period, Transcripts, one per level, No quality label, Average score. Uploader rows count undated transcripts in their level columns, so each row adds up (backend `trends._aggregate`).
- **By hazard (decision 11):** an **Awaiting a verdict** column was added, so Predicted = Confirmed + False alarms + Awaiting. Each non-zero count links to the filtered list (`verdict=none` for awaiting). The false alarms count tile links to Transcripts. "Awaiting a verdict" in the counts row does not link: Needs attention counts over its own period.
- **PDF:** each hazard line also states how many transcripts await a verdict. New tests prove neither PDF contains conversation text or verdict notes.

## Left for later
- Reports and the PDF are all-time only. A Period select shared with Incidents, and the organisation name in the PDF title, need their own change.
- Week and month buckets follow UTC (backend `bucket_key`), while other pages use local days. This predates the branch.
- A daily view styled like the awareness strip, and whether Trends needs a daily bucket at all, are open design questions from the critique.
- The tooltip can cover neighbouring bars, and the loading skeleton is table-shaped on a chart page.
- Toolbar placement (a card vs the page header) differs between Needs attention and the other pages.
