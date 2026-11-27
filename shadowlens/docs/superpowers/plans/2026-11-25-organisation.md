# #67 PR 7: Organisation

Spec: `docs/superpowers/specs/2026-11-12-frontend-redesign-design.md` §8: "Organisation: details, members and roles, invitations, delete in a danger area; dialogs instead of browser prompts (deleting keeps 'type the name to confirm'); toasts for success". Issue #67 Phase 4: "Replace `window.confirm`, `prompt` and `alert` with AlertDialog. Deleting an organisation keeps 'type the name to confirm'. Success messages become toasts." Acceptance: "No `window.confirm`, `prompt` or `alert`."

## Global constraints
- Branch `67-organisation` from main at 784c37e.
- TDD for every piece of logic.
- The impeccable skill is required: craft floor, harness screenshots before and after, a dual-agent critique, and `impeccable detect`.
- Use the same components as PRs 2 to 6: `PageHeader`, `Button`, `Select`, `Input`, `ConfirmDialog`, `EmptyState`, `ErrorState`, skeletons, and toasts via sonner. Use only theme tokens. No eyebrows, icon tiles, pills that only decorate, text under 12px or `window.*` dialogs.
- No backend change is expected. The backend enforces every rule (admin only, last admin); the page only hides or explains what cannot be done.
- Docker check with temporary accounts and organisations, deleted afterwards. Commit locally. Push only after you have tested it in the browser.

## Decisions
1. **One column of sections, in the order people need them.**
   - The header names the organisation, with "You are an admin · 3 members · 41 transcripts".
   - Sections, each a bordered surface with an `h2`: **Members**, **Invitations** (admins), **Name** (admins), **Delete organisation** (admins, last, in a danger area).
   - Members come first: it is the section every role can use and the one admins visit most.
2. **Members as a list with real controls.**
   - Each row: name (or email), "(you)", the email, the role, and Remove (or **Leave** on your own row).
   - Admins change roles with the shared `Select`; managers see the role as text.
   - The last admin's role and Remove are disabled, and the row says why in visible text ("The only admin"), not in a `title` tooltip that keyboard and screen-reader users never get.
3. **Dialogs instead of browser popups (`ConfirmDialog`).**
   - Remove a member, leave the organisation, revoke an invitation, step down to manager, delete the organisation.
   - Deleting keeps "type the name to confirm", and the dialog says how many transcripts go with it.
   - Stepping down is chosen in a select, not with a button, so `ConfirmDialog` gains a controlled mode (`open` / `onOpenChange`, no trigger). If you cancel, the select goes back to Admin.
   - A refusal from the server (for example "an organisation must keep one admin") stays in the dialog, as `ConfirmDialog` already does.
4. **Toasts for success, inline errors for failures.**
   - Toasts: renamed, role changed, member removed, invitation revoked, link copied.
   - After leaving or deleting, the page goes to Needs attention with a toast ("You left Acme", "Acme was deleted, with 41 transcripts").
   - A failed action shows its error in the section it belongs to (`role="alert"`).
5. **Invitations.**
   - The form uses the shared `Select` and `Input`: Role, Email (optional, "Anyone with the link"), Expires in, Single use (native checkbox with the theme accent), and "Create link".
   - The new link appears once in a read-only field with a Copy button and the note that it is not shown again. Copy confirms with a toast and "Copied" on the button.
   - Pending invitations: who it is for, the role, single use or "used 2 times", the expiry date and who created it, and a "Revoke" button named for that invitation.
6. **Name.** Rename in place with Save; Save is disabled until the name changes. The 1 to 100 character rule shows as a hint.
7. **New organisation page** (`/organisations/new`): `PageHeader` ("Create an organisation"), one sentence on what an organisation is, a name field and "Create organisation". No eyebrow, no centred card.
8. **States.**
   - Loading: a skeleton in the shape of the sections.
   - Load failure: `ErrorState` with Try again.
   - No organisation: the same empty state as Upload, with "Create an organisation".
   - Manager: Members read-only, with the line "Only admins can change members"; no Invitations, Name or Delete.
   - 390 px: member rows stack (name, then role and actions).
9. **Clean-up.** Remove the `App.css` rules that only this page used (`org-*`, `invite-*`, `member-*`, `danger-*`, `pill.role-*`, `user-avatar` if unused, and `upload-page`, `upload-wrap`, `primary-button`, `upload-button` if nothing else uses them), each checked with grep. Deleting `App.css` itself stays in PR 8.

## Amendments after the critique and the final review
- Making someone an admin asks first (they will read conversations), like stepping yourself down. Focus returns to the role select after these dialogs, or to the Members heading when the control is gone.
- The only admin's role is plain text. When you are the only member, the row links to Invitations and the danger zone. Managers are told which admins to ask.
- The invitation email is labelled "Only for this email": ShadowLens sends no emails, and the new link says who it works for. A lost pending link is explained (revoke and create a new one).
- The delete section is named "Danger zone", like on a transcript; the typed name ignores stray spaces; Escape is ignored while a confirmed request runs.
- After a successful action, a failed refresh says the page may be out of date instead of reporting a failure. Renames are compared the way the server stores names.

## Not in scope
- **Retention per user.** `PUT /api/users/{id}/retention` exists, but no screen has ever called it. Per-organisation retention is issue #58. Adding a retention control would be new product behaviour, not a redesign.
- Switcher changes; the sidebar is done.

## Review focus
- No `window.confirm`, `prompt` or `alert` left in `frontend/src` (grep).
- Every destructive action is confirmed, says what it does, and keeps the server's refusal visible.
- Leaving or losing admin rights (stepping down, being removed) leaves the page in a correct state: the user is refreshed and the page shows the manager view, or moves to Needs attention.
- Keyboard and screen reader: dialogs trap focus and return it; role selects and Remove buttons are named per member; the disabled last-admin controls are explained in text.
- 1440, 1024 and 390 widths, contrast, and no text under 12px.

## Tasks
1. **Organisation logic (TDD):** `lib/organisation.ts`. The header line, the member row facts (you, only admin, can remove, can change role), the invitation line, the delete description and toast wording, and the invite link from a token. Unit tests.
2. **`ConfirmDialog` controlled mode (TDD where it is logic):** optional `open` / `onOpenChange` instead of `trigger`; transcript delete keeps working unchanged.
3. **Page:** `components/organisation/MembersSection.tsx`, `InvitationsSection.tsx`, `RenameSection.tsx`, `DeleteSection.tsx`, and a rewritten `pages/Organisation.tsx` (both pages).
4. **Clean-up:** dead `App.css` rules.
5. **Verify:**
   - Unit tests, tsc, pytest, contrast and detect; grep for `window.confirm|prompt|alert`.
   - A Docker checklist: rename, role change, step down (confirm and cancel), remove, leave, the last-admin guard, create / copy / revoke an invitation, delete with the typed name (wrong name keeps the button disabled), server refusal shown in a dialog, manager view, no organisation, the new organisation page, keyboard focus, 390 and 1024 widths.
   - All routes.
   - Screenshots before and after, the critique, and a final review.
