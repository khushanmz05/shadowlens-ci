# #67 PR 8: Sign-in, Invite, `App.css` removed, final checks

Spec: `docs/superpowers/specs/2026-11-12-frontend-redesign-design.md` §8 (order step 8: "Sign-in + Invite, delete `App.css`, final checks") and §6 (vocabulary "to be used in UI copy and docs/glossary"). Issue #67:
- Phase 4: "Usage trends, findings report, organisation, sign-in: same components and layout rules."
- Phase 5: "a short glossary in `docs/` for prediction, finding, incident, flagged, needs review and cleared."
- Acceptance: "No hard-coded colours outside the theme tokens; `App.css` is deleted", "`App.tsx` only defines routes; every page lives in its own file", "No uppercase eyebrow labels".

This is the last #67 PR.

## Global constraints
- Branch `67-signin` from main at 84b6142.
- TDD for every piece of logic.
- The impeccable skill is required: craft floor, harness screenshots before and after, a dual-agent critique, and `impeccable detect`.
- Use the shared kit: `Button`, `Input`, `Logo`, theme tokens. No eyebrows, icon tiles, text under 12px or `window.*` dialogs.
- No backend change is expected.
- Docker check with temporary accounts, invitations and organisations, deleted afterwards. Commit locally. Push only after you have tested it in the browser.

## Decisions
1. **One frame for the signed-out pages.** `components/auth/AuthFrame.tsx`: the ground colour, a narrow surface panel (about 400 px) with the logo, an `h1`, one line under it, then the content. Both pages use it.
2. **Sign-in** moves out of `auth.tsx` into `pages/SignIn.tsx` (`auth.tsx` keeps the session logic only).
   - "Sign in to ShadowLens", with "Use your ShadowLens account. New here? Ask an admin for an invitation link." (accounts come from invitations too, not only from an administrator).
   - Email and password with visible labels and the shared `Input`; one primary button; the error in a `role="alert"` box.
   - "Your session ended" becomes a neutral notice (not an error colour).
   - The session check shows "Checking your session…" in the same frame (`role="status"`), not unstyled text.
   - The "ADMIN ACCESS" eyebrow goes.
3. **Invite** (`pages/Invite.tsx`), all states in the same frame:
   - Loading: "Checking your invitation…".
   - Unavailable (expired, revoked, used, incomplete link): the server's reason and a link to sign in.
   - Signed in: who you are, "Join {organisation}" and "Use another account".
   - Signed out: "Create an account" is the default. A text button switches to "Sign in instead" and back. This replaces the two fake tabs, which had `role="tab"` without the keyboard behaviour tabs need.
   - The invitation summary says who invited you, the organisation, the role in the same words as the Organisation page ("Managers see findings only. Admins also read conversations, give verdicts and manage the organisation."), the expiry, and "Only for {email}" when restricted. The email field is then read-only and says why.
   - Passwords: "At least 10 characters" linked to the field (`aria-describedby`). A mismatch is shown before anything is sent.
   - "An account with this email already exists" keeps its "Sign in instead" action.
   - Opening another invitation link in the same tab only changes the URL fragment, which does not reload the page. The page listens for `hashchange` and reads the new invitation, instead of showing the old one.
4. **`App.css` deleted.**
   - Remove the file, its `@import`, and the `legacy` layer from `index.css`.
   - Its global element rules (`body`, `table`, `th`, `td`, `tbody tr`, `button, a { cursor }`) still reach today's redesigned pages. Before deleting, every page is captured, then captured again after. Any difference that was intended (for example the table header style) moves into the component that needs it (`components/ui/table.tsx`) as theme-token utilities. Anything unintended is left to fall away.
   - `grep` proves no class from the file is still used.
5. **Glossary:** `docs/glossary.md`, from spec §6: prediction, finding, level (flagged, needs review, cleared), hazard, confidence, verdict (confirmed incident, false alarm), incident, needs attention, usage quality, admin and manager. Linked from `README.md`.
6. **Final checks for #67:**
   - `impeccable-finish-reviewer` reviews the whole app against #67's acceptance criteria and the spec. Its material fixes go in this PR; anything larger is listed under "Left for later".
   - `impeccable-documenter` writes `DESIGN.md` (and its sidecar) from the shipped app.
   - The PR body walks through #67's acceptance criteria one by one.

## Amendments after the critique
- **Field edges, app-wide:** inputs and selects had a 1.27:1 border. A new `field-edge` token (#7f8e9a, 3.37:1 on surface, 3.11:1 on ground, checked by `check-contrast.py`) now backs `--input`. Cards keep the hairline.
- **A restricted invitation opened while signed in with another email** no longer offers a "Join" that can only fail. It says who the link is for and offers "Sign out and continue as {email}", which opens the create-account form.
- **Focus and errors:**
  - Submit buttons stay focusable while busy (`aria-disabled`), so a failure leaves keyboard focus in place.
  - Password problems and failed sign-ins move focus to the field to fix.
  - Those fields are marked `aria-invalid` and point at the error box.
- **Copy:**
  - The broken-link page gives one remedy (the server's).
  - The invitation summary is in full ink.
  - The restricted email is said once.
  - Server messages end with a full stop.
  - Sign-in says how to get a forgotten password reset.
  - An expired session replaces the newcomer line with "Your session ended…", which stays after a typo.
- **Joining** ends with a "You joined {organisation} as a manager." toast. The tab title names each signed-out state.

## Amendments after the final reviews
- **Code review:**
  - A join refused after signing in (already a member, or the link used, expired or revoked meanwhile) now keeps the session. It then takes a member straight in, or shows the "can't be used" page.
  - A read-only email is never marked or focused.
  - Server password errors focus the password.
  - A stale "You joined" message is cleared on sign-in.
  - Selects get the pointer cursor that `App.css` used to give every button.
- **Finish review (whole app):**
  - The sidebar count badge is neutral, because it mixes flagged and needs review. Red text for errors and deleting is the one documented exception (spec §5, glossary).
  - The empty verdict is "No verdict" everywhere, and the upload date is "Received". Both are in the glossary.
  - On Needs attention, the file name is the row's link, so it is reachable at 390 px.
  - Reports drops its four count cards for an "All hazards" totals row.
  - White and the chart shadow come from tokens (`on-dark`, `ink`).
  - Upload and Organisation start at the same left edge as every page.
  - The trends chart names its axis.
  - Revoke looks like Remove.

## Review focus
- Sign-in, sign-out, session expiry and the invitation flows (new account, existing account, signed in, wrong email, expired or revoked link, account already exists) all still work.
- No visual regressions on the other pages when `App.css` goes.
- Keyboard and screen reader on both pages: labels, error announcements, focus on first field, the mode switch.
- 1440, 1024 and 390 widths, contrast, and no text under 12px.

## Tasks
1. **Invite and sign-in logic (TDD):** `lib/invite.ts`. The token from the URL fragment, the invitation summary and expiry line, the role sentence, the password checks, and the server problem → message mapping. Unit tests.
2. **Sign-in:** `components/auth/AuthFrame.tsx`, `pages/SignIn.tsx`, session check screen; `auth.tsx` keeps the session logic.
3. **Invite:** rewrite `pages/Invite.tsx` on the frame.
4. **`App.css`:** capture all pages, delete the file and the layer, capture again, compare, and move what was intended into components.
5. **Docs:** `docs/glossary.md` and a README link.
6. **Verify:**
   - Unit tests, tsc, pytest, contrast and detect.
   - A Docker checklist: sign in (good, wrong password), session expiry notice, sign out; invite as a new account (with a password mismatch first), as an existing account, while signed in, with "Use another account", with a restricted email, for an existing email (account exists → sign in instead), with expired, revoked and incomplete links; keyboard; 390 and 1024 widths.
   - All routes, and every page compared before and after `App.css` is deleted.
   - Screenshots before and after, the critique, the final review.
7. **Close-out:** `impeccable-finish-reviewer` over the whole app, its fixes, then `impeccable-documenter` for `DESIGN.md`.
