# Frontend redesign (#67): design

Date: 2026-11-12 · Issue #67 · Depends on: review verdicts (`2026-11-12-review-verdicts-design.md`)

## 1. Intent and why
ShadowLens is used by company **admins and managers** on desktop at work, typically once a day, to find out **whether anything risky happened and which transcripts need attention**. The current frontend reads as a generic AI-generated template (eyebrow labels, marketing hero, tinted icon tiles, dead "Soon" buttons, a fake "API connected" status, 9–10px text, 84 hard-coded colours, two token systems). The user's measure of success: people **understand what they are looking at without thinking twice about it**.

Product facts live in `shadowlens/PRODUCT.md` (written with the user for this work). The visual direction is recorded as a direction contract in `shadowlens/.impeccable/surfaces/frontend-src-app-tsx.md`; the chosen mockup is `shadowlens/.impeccable/mocks/decision/assigned.html`.

## 2. Goals, non-goals, anti-goals
**Goals**
- Each page leads with its answer; details sit underneath.
- Every number states what it counts and over what period ("3 flagged, unreviewed · last 14 days").
- One vocabulary and one severity treatment used identically everywhere (see §6).
- A distinctive but calm product look: the **Awareness levels** world (§5).
- Clean code: one design system, one component kit, one file per page.

**Non-goals**
- New backend features beyond the review-verdicts prerequisite.
- Dark mode (tokens must make it possible later).
- Mobile-first design: desktop is the main context; phones must still work.

**Anti-goals** (failure even if it technically works)
- Anything a user has to decode: an unlabeled number, a colour that means two things, a chart as decoration.
- The world turning into a costume: the weather-warning idea lends colour, pictograms, type and one signature element, never the layout or the controls.
- Invented data or claims (no demo stats, no fake status).

## 3. Constraints
- **WCAG 2.2 AA** (EU B2B, European Accessibility Act): 4.5:1 text contrast, visible focus, keyboard reachable, labelled icon buttons, 24×24px minimum targets (40px preferred).
- Desktop first: designed at 1280–1920 wide; must remain usable at 1024 and 390.
- Standard web controls only (buttons, selects, inputs, tables, tabs, dialogs). Tailwind v4 and shadcn are already installed and are to be used.
- Local Node is 18 and Vite 8 needs a newer one: type-check locally with `npx tsc --noEmit -p tsconfig.app.json`, build and run through Docker.
- All existing routes and behaviour keep working: sign-in, organisation switcher (`X-Organisation-Id`), upload limits, filters, pagination, PDFs via `downloadFile`, delete, retention and manager-restricted views, invitations.
- Backend tests stay green (`.venv/bin/python -m pytest tests -q` in `shadowlens/`).

## 4. Approaches (decided)
- **A. Five phases across the whole app** (the original #67 plan): small reviewable steps, but every screen is half old and half new between phases.
- **B. New foundation first, then one finished page per PR:** chosen by the user. Every page is either clearly old or fully new, each PR can be tested in the browser and judged as finished.
- **C. One big rewrite on a single branch:** consistent at merge, but an unreviewable PR that conflicts with the verdicts work.

## 5. Visual direction (decided by the user: "Awareness levels")
Chosen on impeccable's decision page from four sketches (assigned roll, impeccable's pick "Working papers", "Dark console", category standard). The world: **European weather-warning maps** (Meteoalarm), which every European user already reads: one level, one colour, one pictogram per hazard.

- **Palette:** slate-blue shell `#12324a` (sidebar), cool light ground `#f4f6f7`, white surfaces, ink `#14212b`, muted `#566673`, hairline `#dfe5e9`. Severity colours **only** for severity (one exception, decided at the end of #67: the dark red text also marks errors and actions that delete something, never as a fill or a dot): flagged red `#d64040`, needs review amber `#e8a317`, cleared green `#2e8b57`, each with a light background tint and a dark text variant that passes 4.5:1. Exact values may be tuned to pass contrast; the roles may not change.
- **Type:** Atkinson Hyperlegible (self-hosted via `@fontsource` or equivalent), one family; tabular figures for all numbers; minimum 12px, body 15px.
- **Pictograms:** one line icon per hazard (privacy leak, fraud, illegal request, policy violation, usage quality), same stroke weight, drawn from lucide or authored SVG; always next to a text label, never alone.
- **Signature element:** the **awareness strip**: one cell per day for the chosen period, today outlined; clicking a day filters the Needs attention list to transcripts received that day. **Day colour = worst unresolved risk (decided by the user):** red if a flagged transcript received that day is still awaiting a verdict or has a *Confirmed incident* verdict; amber if a needs-review transcript is still awaiting a verdict; green if every transcript that day is cleared or marked *False alarm*; grey (labelled "No transcripts") if nothing was received. The strip therefore calms down as admins give verdicts, while confirmed incidents stay visible as history. It appears on Needs attention; the same day-cell language may be reused in trends.
- **Shape and depth:** 8–10px radii, hairline borders, no shadows on data surfaces, no gradients, no glass.
- **Motion:** one orchestrated moment: the awareness strip's cells reveal left to right on first load; nothing else animates beyond standard hover and focus transitions. Respect `prefers-reduced-motion`.
- **Bans** (impeccable craft floor and #67): no eyebrow/kicker labels, no hero banners or hero-metric templates, no tinted icon tiles, no coloured side borders on cards, no unicode glyphs as icons, no `window.confirm/prompt/alert`, no text below 12px, no colours outside the tokens. Theme the browser surfaces too (focus ring, selection, scrollbars, caret).

Raises carried from the declined options (recorded on the decision page): every row registers on one alignment axis; counts and times are tabular, right-aligned, one line per row; layouts reflow in whole grid columns; every transcript row carries the same fields in the same place; verdict notes and history sit in a margin beside the evidence on the detail page.

## 6. Vocabulary (my call, to be used in UI copy and docs/glossary)
- **Prediction:** what the classifier says. Never presented as fact.
- **Levels:** *Flagged*, *Needs review*, *Cleared*. **Every hazard counts (decided by the user):** privacy leak (its probability, and the stored `privacy_leak_flag` still forces flagged) and illegal request (its probability, only when the category is not `none`) each get the same thresholds (flagged ≥ 0.6, needs review ≥ 0.15, cleared below). A transcript's level is its worst hazard level; the row shows that hazard and its probability as *confidence* (ties: privacy leak first). Usage quality is never a hazard and never sets a level. This changes `filters.severity_zone` in the backend and is done in the verdicts prerequisite, so every page and filter shares it.
- **Verdict:** an admin's decision: *Confirmed incident* or *False alarm*.
- **Incident:** only a transcript with a *Confirmed incident* verdict.
- **Needs attention:** Flagged or Needs-review transcripts with no verdict yet.
- The old "findings feed" / "incidents" list (privacy ≥ 0.15 or an illegal category) is replaced by *Needs attention*; the "Incidents" page becomes the list of confirmed incidents.

## 7. Information architecture
- **Sidebar** (slate): organisation switcher at the top (dropdown), navigation, signed-in user with role and sign-out at the bottom. Nav: **Needs attention** (home, `/`, badge = unreviewed count), **Transcripts**, **Incidents**, **Usage trends**, **Reports**, **Organisation**. Removed: Overview, Resources buttons, API status.
- **Top of each page:** title, one-line description only where it helps, the page's controls, and the page's primary action on the right (Upload transcripts on Needs attention and Transcripts).
- Managers see the same pages; verdict and delete controls are absent, and restricted states explain why.

## 8. Pages (each a separate PR after the foundation)
- **Needs attention** (`/`): three counts (flagged awaiting a verdict, needs review awaiting a verdict, cleared or false alarm) for transcripts received in the period, with no change-vs-previous figures (past backlogs are not stored, so a delta could not be stated honestly); the awareness strip; the table awaiting a verdict (level chip, hazard pictogram + label, file and uploader, confidence, received, Review link), newest first; period select (7 / 14 / 30 days). Empty state: "Nothing needs attention" with the period, and a link to all transcripts.
- **Transcripts:** dense sortable table with level, hazard, verdict, uploaded; search and filters in one toolbar; filters, sort and page number in the URL.
- **Transcript detail:** verdict summary first (level, hazard, confidence, current verdict); for admins the verdict controls and note; findings; metrics; the conversation as role-labelled messages from `parsed_entries`, with verdict history and notes in a side margin; restricted (manager) and purged (retention) states explained in place. Delete in an isolated danger area with a confirmation dialog.
- **Incidents:** confirmed incidents with who confirmed them and when, filterable by period and hazard.
- **Usage trends** and **Reports** (findings report + PDF): same components; Reports shows real verified-incident counts.
- **Upload:** drag-and-drop zone, per-file status list (waiting, analysing, done, failed with reason), the active organisation named.
- **Organisation:** details, members and roles, invitations, delete in a danger area; dialogs instead of browser prompts (deleting keeps "type the name to confirm"); toasts for success.
- **Sign-in** and **Invite:** the same world at its calmest: slate panel, the form, nothing else.
- **States everywhere:** skeleton loading, empty states with one next action, errors with a retry and user-facing wording (no "start the backend at localhost:8000").

## 9. Delivery (approach B)
0. **Prerequisite:** review verdicts (own issue and PR).
1. **Foundation PR:** split `App.tsx` into `pages/` and `components/`, shared `lib/api.ts`; tokens as a Tailwind v4 `@theme` in `index.css`; Atkinson Hyperlegible; the shadcn components needed (Button, Input, Select, Badge, Table, Dialog/AlertDialog, DropdownMenu, Tooltip, Skeleton, Sonner) restyled to the tokens; the new shell. Old pages keep rendering inside the new shell until migrated.
2. Needs attention. 3. Transcripts + Transcript detail. 4. Incidents. 5. Usage trends + Reports. 6. Upload. 7. Organisation. 8. Sign-in + Invite, delete `App.css`, final checks.

Each PR: before/after screenshots at 1440 and 390, deletes the old styles it replaces, keeps tests green, verified in Docker.

**Impeccable in every PR** (user requirement): read the craft floor before UI edits; run `impeccable detect --json` on changed files; `critique`/`audit` on the page. At the end: the `impeccable-finish-reviewer` against the direction contract and `assigned.html`, then the `impeccable-documenter` writes `DESIGN.md`. The run is unfinished until those are done.

## 10. Acceptance criteria
From #67, plus this design: no eyebrow labels, hero, icon tiles or dead controls; no browser dialogs; no colours outside tokens and `App.css` deleted; no text under 12px; `App.tsx` routes only; URL-kept filters; keyboard-only usable at 1440, 1024, 390; WCAG 2.2 AA contrast; every number labelled with what and when; severity identical on every page; screenshots in each PR.

## 11. Calls made after the builder check
- Unreviewed counts show no "vs previous period" delta (see §8).
- List responses gain the uploader's display name (and, for incidents, who confirmed and when): exposing stored data to support these pages counts as part of the verdicts prerequisite, not a new feature. Department is dropped: nothing stores it.
- The verdicts prerequisite is built first by the same builder, with its API shaped around these pages (a needs-attention filter on the transcript list, current verdict in list rows, history on the detail). Its minimal verdict UI in the current style is kept small because the detail page is rebuilt in step 3.

## 12. Left to the builder
Component file layout, exact token values within the stated roles and contrast, icon choices per hazard, skeleton shapes, toast placement, table column widths, how the strip's day click is reflected in the URL, and copy wording within the vocabulary in §6.
