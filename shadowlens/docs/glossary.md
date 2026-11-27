# Glossary

The words ShadowLens uses in the dashboard, the reports and these docs, and what each one means. When the interface and this page disagree, the interface is wrong: open an issue.

## What the classifier says

**Prediction**
: What the classifier says about a transcript. It is an estimate, never a fact: the dashboard always presents it as a prediction, and only an admin's verdict decides what really happened.

**Finding**
: One thing the classifier found in a transcript: a hazard with its probability, or the usage quality. Findings are what managers see; they never include the conversation text. When the retention purge deletes the conversation text, findings and verdicts stay (only verdict notes are cleared, since a note can quote the conversation) until the record's own retention period ends and the whole record is deleted.

**Hazard**
: A kind of risk the classifier looks for. There are two:
  - *Privacy leak*: personal or confidential data shared with the AI tool.
  - *Illegal request*: asking the AI tool for something unlawful. It is shown by its category: *Fraud*, *Illegal content*, *Policy violation* or *Other illegal request*. A category of *none* means no illegal request.

**Confidence**
: The probability the classifier gave to the hazard that set the transcript's level, shown as a percentage (for example 92%).

**Usage quality**
: How well the AI tool was used (*Poor*, *Weak*, *Adequate*, *Good*, *Excellent*). It is shown on Usage trends. It is never a hazard and never changes a transcript's level.

## Levels

Every transcript gets one awareness level, from its worst hazard. Each hazard uses the same thresholds (see `confidence_threshold.md`).

**Flagged**
: A hazard has a probability of 0.6 or more, or the transcript was marked as a privacy leak when it was stored. Shown in red.

**Needs review**
: The worst hazard has a probability from 0.15 up to 0.6. Shown in amber.

**Cleared**
: Every hazard is below 0.15. Shown in green.

Red, amber and green mean a level (or the matching verdict) and nothing else, anywhere in the dashboard. The one exception: dark red text also marks an error message or a button that deletes something.

## What people decide

**Verdict**
: An admin's decision on a transcript, after reading it:
  - *Confirmed incident*: the hazard really happened.
  - *False alarm*: it did not.
  
  A verdict can be changed later; the transcript keeps its verdict history.

**No verdict**
: A transcript no admin has given a verdict on yet. *Awaiting a verdict* is the same state for a transcript that is Flagged or Needs review, the ones that need one.

**Received**
: When a transcript was uploaded into ShadowLens. The person who uploaded it is shown as *uploaded by*.

**Incident**
: A transcript with a *Confirmed incident* verdict, and only that. A flagged transcript is not an incident until an admin confirms it. The Incidents page lists confirmed incidents.

**Needs attention**
: The work queue: transcripts that are *Flagged* or *Needs review* and have no verdict yet. It is the dashboard's home page.

## People and organisations

**Organisation**
: A group of members with its own transcripts. Every transcript belongs to exactly one organisation; you work in one organisation at a time and switch in the sidebar.

**Admin**
: A member who reads conversation text, gives verdicts and manages the organisation (members, invitations, name, deleting it). An organisation always keeps at least one admin.

**Manager**
: A member who uploads transcripts and sees findings, levels, incidents and reports, but never the conversation text.

**Invitation link**
: How someone joins an organisation. An admin creates the link and shares it themselves; ShadowLens sends no emails. A link has a role, an expiry date, and can be single use or limited to one email address.
