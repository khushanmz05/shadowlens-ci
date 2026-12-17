# Organisation Overview (#90) Implementation Plan

**Goal:** the overview answers three questions at a glance: how is the organisation set up, does anything need attention, what happened recently? Before, it was seven equal panels, some of them empty, repeating the sidebar.

**Architecture:** frontend only, from data the pages already read. The rules that decide what is worth checking are plain functions with tests.

## Layout, top to bottom
1. **Key facts**, one strip: members (how many admins), transcripts, how long conversations are kept, next purge.
2. **Worth checking**, only when there is something:
   - there is only one admin, or only one member;
   - managers without a team, who see only their own uploads;
   - an API key that expires within 14 days.
   Each says why it matters and links to the page that fixes it. Neutral colours: red, amber and green stay reserved for awareness levels.
3. **Two columns.** Wide: Teams as a table (members, transcripts, period), then the latest conversations read. Narrow: Members, then Invitations and API keys as one short panel with their counts.

Settings gets no panel: the sidebar has it, and it has nothing to report.

## Decisions
- A member sees only the parts their permissions allow, and nothing is requested that the backend would refuse. Managers get the facts, Teams and Members, without suggestions they could not act on.
- If one part fails to load, only that part says so.

## Tasks
- [x] **1. Rules:** `lib/organisationOverview.ts` with tests for every check and its limits.
- [x] **2. Page:** rebuild `OrganisationOverview.tsx`.
- [x] **3. Check** in Edge, desktop to phone, as an admin and a manager; `DESIGN.md`.
