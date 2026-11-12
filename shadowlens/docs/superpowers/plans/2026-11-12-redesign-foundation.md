# Redesign Foundation Implementation Plan (#67, PR 1)

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Restructure the frontend, install the Awareness-levels design system (tokens, font, components) and the new app shell, so every later page PR builds on it. Existing pages keep working inside the new shell.

**Architecture:** One file per page under `src/pages/`, shared pieces under `src/components/` and `src/lib/`. Design tokens as CSS variables in `src/index.css` exposed to Tailwind v4 via `@theme`; shadcn components in `src/components/ui/` restyled to the tokens. The shell (`components/layout/AppShell.tsx`) replaces the old sidebar and top bar; old page bodies render inside it until their own PR.

**Tech Stack:** React 19, React Router 7, TypeScript, Tailwind v4, shadcn (style `base-nova`, `@base-ui/react`), lucide-react, `@fontsource/atkinson-hyperlegible`, Playwright (Docker image) for screenshots.

**Spec:** `shadowlens/docs/superpowers/specs/2026-11-12-frontend-redesign-design.md`; direction contract `shadowlens/.impeccable/surfaces/frontend-src-app-tsx.md`; reference sketch `shadowlens/.impeccable/mocks/decision/assigned.html`.

**Prerequisite:** the review-verdicts plan is merged (the sidebar badge uses `GET /api/transcripts?needs_attention=true`).

## Global Constraints

- Palette roles (tune values only to pass contrast, never change roles): shell `#12324a`, shell hover `#1b4462`, shell text `#d9e6ef`, ground `#f4f6f7`, surface `#ffffff`, ink `#14212b`, muted `#566673`, hairline `#dfe5e9`; flagged `#d64040` / bg `#fbe7e7` / text `#9e2323`; needs review `#e8a317` / bg `#fdf3dc` / text `#7a5200`; cleared `#2e8b57` / bg `#e6f3ec` / text `#1f6b41`.
- Severity colours are used only for levels and verdicts. No gradients, glass, shadows on data surfaces, coloured side borders, eyebrow labels, unicode glyph icons, or `window.confirm/prompt/alert` in new code.
- Font: Atkinson Hyperlegible only (400, 700), self-hosted via `@fontsource`; body 15px; nothing under 12px; `font-variant-numeric: tabular-nums` on numbers.
- Radii 8–10px; hairline 1px borders.
- WCAG 2.2 AA: text ≥ 4.5:1, visible `:focus-visible` ring, keyboard reachable, icon buttons labelled, targets ≥ 24px.
- Labels and copy follow the spec's §6 vocabulary.
- Verify with `cd frontend && npx tsc --noEmit -p tsconfig.app.json` (local Node 18 cannot run Vite 8) and `docker compose up --build -d` from `shadowlens/`.
- Impeccable: read `reference/craft-floor.md` before UI edits; run `impeccable detect --json <changed files>` before each commit and fix or justify findings.
- Commit messages end with `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`. Branch from up-to-date `main` with `gh issue develop 67 --checkout`.

## Review Focus

- An organisation switch while on any page must still remount content (the `key` on the content wrapper survives the restructure). → checked in Task 1's route checklist.
- A user with no organisation: shell shows "No organisation" with a create link, no badge fetch errors. → Task 4 checklist.
- The `/invite` page must stay outside `AuthGate` and the shell. → Task 1 and Task 4 checklists.
- Keyboard-only: every shell control (switcher, nav, sign-out, mobile menu) reachable with Tab and operable with Enter/Space, focus visible. → Task 4 checklist.
- 390px width: no horizontal scroll; the sidebar becomes a top bar with a menu button. → Task 4 screenshots.

---

### Task 0: Screenshot harness

**Files:**
- Create: `scripts/screenshots/capture.mjs`, `scripts/screenshots/README.md`

**Interfaces:**
- Produces: `node capture.mjs --label <before|after|name>` run inside the Playwright image; env `SL_BASE_URL` (default `http://localhost:5173`), `SL_EMAIL`, `SL_PASSWORD`; writes `shadowlens/.impeccable/review/<label>/<route-name>-<width>.png` for widths 1440 and 390 and routes `/`, `/transcripts`, `/transcripts/<first id>`, `/incidents`, `/trends`, `/reports/findings`, `/upload`, `/organisation`, plus the signed-out sign-in screen.

- [ ] **Step 1:** Write `capture.mjs`: launch Chromium, sign in through `POST /api/auth/login` from the page context (so the cookie is set), visit each route, wait for network idle, full-page screenshot per width. Resolve the first transcript id from `GET /api/transcripts`.
- [ ] **Step 2:** Document the run command in the README: `docker run --rm --network host -v "$PWD":/work -w /work/scripts/screenshots -e SL_EMAIL -e SL_PASSWORD mcr.microsoft.com/playwright:v1.49.1-jammy sh -c "npm i playwright@1.49.1 >/dev/null && node capture.mjs --label before"`, using a temporary admin created with `create_admin` (deleted after).
- [ ] **Step 3:** Run it with `--label before` on `main`. Expected: 18 PNGs (9 screens × 2 widths), each opened once to confirm it shows the named screen.
- [ ] **Step 4:** Commit the script and README (screenshots stay untracked: `.impeccable/review/` ignores itself). Message: `chore: screenshot harness for UI reviews`.

### Task 1: Restructure without visual change

**Files:**
- Create: `src/lib/api.ts`, `src/lib/format.ts`, `src/hooks/useFilteredRecords.ts`, `src/components/transcripts/TranscriptTable.tsx`, `src/components/states.tsx`, `src/components/layout/Shell.tsx` (old shell moved as is), `src/pages/Overview.tsx`, `src/pages/Transcripts.tsx`, `src/pages/Incidents.tsx`, `src/pages/TranscriptDetail.tsx`, `src/pages/Upload.tsx`
- Modify: `src/App.tsx` (routes only), `src/pages/Organisation.tsx`, `src/pages/Invite.tsx`, `src/pages/FindingsReport.tsx`, `src/pages/UsageTrends.tsx` (import shared helpers instead of local copies)

**Interfaces:**
- Produces:
  - `src/lib/api.ts`: `export const API: string`; `export async function getJson<T>(path: string): Promise<T>`; `export async function sendJson<T>(path: string, init?: RequestInit): Promise<T>` (JSON body header when a body is present; throws `Error` with the backend's `detail` string or `Request failed (<status>)`; returns `undefined` for 204); `export async function readError(res: Response): Promise<string>`.
  - `src/lib/format.ts`: `formatDay`, `formatBytes`, `numericMetric`, `unknownMetric` (moved verbatim).
  - `src/hooks/useFilteredRecords.ts`: `useFilteredRecords(path: string, filters: Filters): { items: Transcript[]; error: string; loading: boolean }`.
  - Shared types in `src/lib/types.ts`: `Transcript`, `TranscriptDetail`, `Metrics`, `MetricValue`.

- [ ] **Step 1:** Move code out of `App.tsx` into the files above with no markup or class changes. `App.tsx` keeps only `AuthGate`, `BrowserRouter`, the `/invite` short-circuit and `<Routes>`.
- [ ] **Step 2:** Replace the duplicated `API`/`request`/`post` helpers in `Organisation.tsx`, `FindingsReport.tsx`, `UsageTrends.tsx` with `lib/api.ts` (`Invite.tsx` keeps its own `post`, because it parses structured invitation errors).
- [ ] **Step 3:** Run `npx tsc --noEmit -p tsconfig.app.json`. Expected: no errors. `grep -c "function " src/App.tsx` returns 1.
- [ ] **Step 4:** Docker rebuild; walk the route checklist: every route renders as before, organisation switch remounts content, upload works, PDF downloads, `/invite#bad` shows the invalid-link page signed out. Run the screenshot harness with `--label restructure` and compare against `before`: identical layouts.
- [ ] **Step 5:** Commit: `refactor: split App.tsx into pages, components and shared helpers`.

### Task 2: Tokens, font and browser surfaces

**Files:**
- Modify: `src/index.css`, `package.json` / `package-lock.json`
- Create: `scripts/check-contrast.py`

**Interfaces:**
- Produces CSS variables (on `:root`) and Tailwind colours via `@theme inline`: `--color-shell`, `--color-shell-hover`, `--color-shell-ink`, `--color-ground`, `--color-surface`, `--color-ink`, `--color-muted-ink`, `--color-hairline`, and per level `--color-flagged`, `--color-flagged-bg`, `--color-flagged-ink`, `--color-review`, `--color-review-bg`, `--color-review-ink`, `--color-cleared`, `--color-cleared-bg`, `--color-cleared-ink`. shadcn variables map onto them: `--background`=ground, `--foreground`=ink, `--card`/`--popover`=surface, `--primary`=shell, `--primary-foreground`=white, `--muted-foreground`=muted, `--border`/`--input`=hairline, `--ring`=`#2f6fa3` (focus), `--destructive`=flagged-ink, `--radius`=0.5rem. `--font-sans: "Atkinson Hyperlegible", system-ui, sans-serif`.

- [ ] **Step 1:** Write `scripts/check-contrast.py` that computes WCAG ratios for these pairs and exits non-zero below 4.5: ink/ground, ink/surface, muted/surface, muted/ground, shell-ink/shell, white/shell, flagged-ink/flagged-bg, review-ink/review-bg, cleared-ink/cleared-bg, ring/surface (≥ 3.0 for the focus indicator).
- [ ] **Step 2:** Run `python3 scripts/check-contrast.py` with the Global Constraints values. Expected: all pass; adjust a value within its role if not.
- [ ] **Step 3:** `npm i @fontsource/atkinson-hyperlegible`; in `index.css` import its 400 and 700 CSS, remove the Geist import, the Inter declaration and the neutral `.dark` block; define the tokens above; base styles: body 15px/1.5 ink on ground; `::selection` (shell at 20% alpha), `:focus-visible` 2px ring with 2px offset, `caret-color` shell, thin scrollbars in hairline/muted.
- [ ] **Step 4:** `npx tsc …` passes; Docker rebuild; old pages render in Atkinson with their old colours (App.css still owns them). Run `impeccable detect --json src/index.css`.
- [ ] **Step 5:** Commit: `feat: Awareness-levels design tokens and Atkinson Hyperlegible`.

### Task 3: Component kit

**Files:**
- Create via `npx shadcn@latest add button input select badge table dialog alert-dialog dropdown-menu tooltip skeleton sonner sheet`: `src/components/ui/*`, `src/lib/utils.ts`
- Create: `src/components/LevelBadge.tsx`, `src/components/HazardLabel.tsx`, `src/components/VerdictBadge.tsx`, `src/components/states.tsx` (extend: `EmptyState`, `ErrorState` with retry, `TableSkeleton`), `src/components/ConfirmDialog.tsx`

**Interfaces:**
- Produces:
  - `Button` variants `default` (shell bg, white text), `secondary` (surface, hairline border, ink), `ghost`, `destructive` (surface, flagged-ink text and border); sizes `sm` (32px), `default` (36px).
  - `Badge` variants `flagged`, `review`, `cleared`, `confirmed` (= flagged colours), `falseAlarm` (neutral hairline), `neutral`.
  - `<LevelBadge level="flagged"|"needs_review"|"cleared"|null />` → "Flagged" / "Needs review" / "Cleared" / "Unknown".
  - `<HazardLabel hazard={string|null} />` → lucide icon + label: `privacy_leak` LockKeyhole "Privacy leak", `fraud` Banknote "Fraud", `illegal_content` Ban "Illegal content", `policy_violation` ShieldX "Policy violation", `other` CircleAlert "Other illegal request"; `null` renders nothing. Icon `aria-hidden`, 18px, stroke 1.75.
  - `<VerdictBadge verdict={{verdict, decided_by_name, decided_at} | null} />` → "Confirmed incident" / "False alarm" / "Not reviewed".
  - `EmptyState({ title, description?, action? })`, `ErrorState({ message, onRetry? })`, `TableSkeleton({ rows?: number; columns: number })`.
  - `ConfirmDialog({ title, description, confirmLabel, destructive?, requireText?, onConfirm, trigger })` built on AlertDialog; `requireText` disables confirm until typed exactly.
  - `<Toaster />` from sonner, styled with tokens.

- [ ] **Step 1:** Add the shadcn components; restyle variants in place to the token classes (no hard-coded hex in `components/`).
- [ ] **Step 2:** Write the five project components above.
- [ ] **Step 3:** `npx tsc …` passes; `grep -rnE "#[0-9a-fA-F]{3,6}" src/components` returns nothing; `impeccable detect --json src/components`.
- [ ] **Step 4:** Commit: `feat: component kit restyled to the design tokens`.

### Task 4: App shell

**Files:**
- Create: `src/components/layout/AppShell.tsx`, `src/components/layout/Sidebar.tsx`, `src/components/layout/OrganisationMenu.tsx`, `src/components/layout/UserBlock.tsx`, `src/components/layout/PageHeader.tsx`, `src/hooks/useNeedsAttentionCount.ts`
- Modify: `src/App.tsx` (use `AppShell`), `src/App.css` (delete `.sidebar*`, `.topbar*`, `.brand*`, `.user-menu*`, `.org-switcher*` rules), delete `src/components/layout/Shell.tsx`

**Interfaces:**
- Consumes: `useAuth()` (`user`, `activeOrganisation`, `setActiveOrganisation`, `signOut`), Task 3 components.
- Produces:
  - `AppShell({ children })`: 232px slate sidebar + main column on ≥ 1024px; below 1024px a slate top bar with the wordmark, the organisation name and a menu button opening the sidebar in a `Sheet`. Main column: a slim row with the global "Upload transcripts" primary button on the right (until the Needs attention and Transcripts PRs move it into their `PageHeader`), then `children` wrapped in an element keyed by the active organisation id.
  - Sidebar order: "ShadowLens" wordmark; `OrganisationMenu` (DropdownMenu listing memberships with role, "New organisation", "Manage organisation"); nav (Overview → `/`, Transcripts, Incidents, Usage trends, Reports → `/reports/findings`, Organisation), each with a lucide icon; Overview shows the needs-attention badge; `UserBlock` at the bottom (name, role in the active organisation, sign-out icon button labelled "Sign out").
  - `useNeedsAttentionCount(): number | null` → length of `GET /api/transcripts?needs_attention=true`, refetched when the active organisation changes; `null` while loading or on error (badge hidden).
  - `PageHeader({ title, description?, actions? })` for page PRs: h1 28px bold, description muted 15px, actions right-aligned.
  - Removed: Resources buttons, "API connected locally", the `WORKSPACE /` label, "Conversation intelligence".

- [ ] **Step 1:** Build the components; switching organisation from the menu keeps the old behaviour (navigate from a transcript page to `/transcripts`).
- [ ] **Step 2:** `npx tsc …` passes; `impeccable detect --json src/components/layout`.
- [ ] **Step 3:** Docker rebuild and checklist: all routes inside the new shell; switcher remounts content; badge equals the needs-attention count; a user with no organisation sees "No organisation" and "New organisation"; `/invite` has no shell; Tab reaches every shell control with a visible ring; 390px shows the top bar and the menu sheet without horizontal scroll.
- [ ] **Step 4:** Screenshot harness `--label foundation`; open each file once; put before/after pairs (1440 and 390) in the PR description.
- [ ] **Step 5:** Commit: `feat: new app shell in the Awareness-levels style`.

### Task 5: Hand-off

- [ ] **Step 1:** Run `impeccable detect --json` over all changed frontend files; fix mechanical findings; list remaining ones with reasons for the PR.
- [ ] **Step 2:** Backend suite still green (`.venv/bin/python -m pytest tests -q`).
- [ ] **Step 3:** Report to the user with screenshots for a browser check; push and open the PR (part of #67, not closing it) only after they confirm. Then plan the next page PR (Needs attention) against the components that now exist.
