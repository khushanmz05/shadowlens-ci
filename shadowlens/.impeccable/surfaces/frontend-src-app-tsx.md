---
version: 1
slug: "frontend-src-app-tsx"
primary_target: "frontend/src/App.tsx"
related_targets: ["frontend/src"]
---

# Dashboard shell and Needs attention (issue #67)

Scope: the whole authenticated dashboard (shell, Needs attention, Transcripts, Transcript detail, Incidents, Trends, Reports, Upload, Organisation) plus sign-in and invite. Visitor mode: Operate.
Audience and job: company admins and managers, desktop at work, daily check of what is risky and what needs a verdict. Admins give verdicts; managers read findings only.
Constraints: WCAG 2.2 AA; standard web controls; severities flagged / needs review / cleared; no invented data.
Unresolved: verdict feature ships first as its own issue.

## Direction contract
THESIS: Risk read like a European weather warning: one level, one colour, one pictogram per hazard, the same everywhere. Refuses the white card grid with tinted icon tiles and hero metrics.
OWN-WORLD: Slate-blue shell (#12324a) on a cool light ground; red / amber / green carry severity only, never decoration; line pictograms per hazard (privacy leak, fraud, illegal request, policy violation, usage quality); Atkinson Hyperlegible; tabular figures; 8-10px radii; hairline borders, no shadows on data.
STORY: Admins see at once whether anything is red, what it is, and open the oldest unreviewed item to give a verdict; managers see the same levels without verdict controls.
FIRST VIEWPORT: Slate sidebar (org switcher, nav with unreviewed badge, user). Title "Needs attention" with period select and Upload as primary action. Three level counts with change vs previous period. 14-day awareness strip, each day its worst level, today outlined. Table of transcripts awaiting a verdict: level chip, hazard pictogram, file and uploader, confidence, received, Review.
FORM: Awareness levels (Meteoalarm), position 7 of 7 on the grounded list; seed:74f59c76499812c1
FINISH: unreviewed and undocumented is unfinished; this build ends with the finish review, the verdict, DESIGN.md, and every shipping raster carrying its provenance
