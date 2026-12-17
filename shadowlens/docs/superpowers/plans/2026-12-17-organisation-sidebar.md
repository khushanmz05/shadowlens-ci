# Organisation Pages in the Sidebar (#90) Implementation Plan

**Goal:** the Organisation pages open from a list under "Organisation" in the main sidebar, so each page gets the full width and there is one menu, not two.

**Architecture:** the addresses and permission rules already on the branch stay. The page list moves from a second menu inside the page to the sidebar. Frontend only.

**Spec:** issue #90, and the feedback that the pages have too much blank space.

## How it looks

```
  Usage trends
  Reports
  Organisation        v
  |  Overview
  |  Members          <- current page: white fill
  |  Teams
  |  Data retention
  |  Conversation access
  |  Invitations
  |  API keys
  |  Settings
```

## Decisions
- **Opening:** choosing Organisation opens the Overview and unfolds the list. It stays unfolded on every `/organisation/…` page and folds when you go elsewhere. No separate fold button: one less thing to learn, and nothing to remember between visits.
- **Current page:** only the sub-item gets the white fill. Organisation itself is bold without a fill, so two items never look selected.
- **Permissions:** the list shows only the pages the member may open, from the permissions already in the session. A forbidden address keeps its message.
- **Sub-items:** indented under a thin line, text only, 36px high (40px in the phone menu), 15px.
- **Phone:** the same list in the existing slide-in menu. The "Page …" button inside the page goes. Choosing Organisation there unfolds the list and keeps the menu open; choosing a sub-item closes it.
- **Page titles:** each page's title is its own name ("Members") instead of the organisation's name, which the switcher already shows. The card below no longer repeats it. Overview keeps the organisation's name and counts.
- **Width:** pages take the whole content column, in line with Transcripts and Incidents.
- **Short windows:** with the list open the sidebar can be taller than a small laptop screen. The items scroll, to the open page first; the organisation switcher and sign-out stay in view.

## Not included
- The side margins on very large screens: they come from the 1240px limit shared by every page. Changing it is a separate decision for the whole app.
- Backend changes.

## Tasks
- [x] **1. Sidebar list.** `Sidebar.tsx` shows `organisationPages(...)` under Organisation on `/organisation` addresses; permissions from the active membership. Tests in `permissions.test.ts`: the session's permissions (a list) give the same pages as the API's (a map), and an older session without a list falls back to the role. Remove `OrganisationNav.tsx`.
- [x] **2. Pages.** One column at full width; the page's name as title and its description under it; cards without a repeated heading. Keyboard focus still returns to the title after removing a member, team, invitation or key.
- [x] **3. Check and docs.** In Edge at 1920, 1366x640, 1024, 768 and 390px, as an admin and as a manager: every page, the current item, folding, the phone menu, a forbidden address, keyboard only. Update the sidebar and width notes in `DESIGN.md`.
