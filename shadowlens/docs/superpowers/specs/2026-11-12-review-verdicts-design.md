# Review verdicts: design (short)

Date: 2026-11-12 · Prerequisite of #67 (frontend redesign) · Epic 5 / Epic 3

## Intent
Today ShadowLens only has classifier predictions, so "needs attention" never shrinks and "Verified incidents" reads "Not available". Admins need to record a human decision per transcript so the daily list empties as work is done, real incidents can be counted, and the classifier's accuracy can later be measured (#14).

## Decided with the user
- **Two verdicts:** `confirmed` (a real problem) or `false_alarm`, each with an optional note.
- **Only organisation admins** can give or change a verdict (they are the only ones who read the conversation; `docs/legal_consent.md` requires meaningful human review). Managers see verdicts and counts, with no controls.

## My calls (approved in playback)
- A verdict can be **changed**. Each verdict records **who** and **when**; earlier verdicts are kept as history (append-only table, latest row = current verdict).
- **Needs attention** = transcripts whose level is `flagged` or `needs_review` with **no current verdict**.
- **Levels count every hazard (decided by the user):** `filters.severity_zone` takes the worst of privacy leak and illegal request (category not `none`), with the same thresholds (≥ 0.6 flagged, ≥ 0.15 needs review); the hazard and probability that set the level are returned with each record. Usage quality never sets a level. Existing filter, trend and test expectations are updated accordingly.
- **Verified incidents** = transcripts whose current verdict is `confirmed`. They replace "Not available" in the findings report and PDFs.
- Confirmed / false-alarm counts are stored and exposed through the API; showing classifier accuracy in the UI is out of scope (#14).
- Retention: verdicts are findings. Purging conversation content keeps them; full record deletion (after the findings retention period) deletes them with the transcript.

## Approaches
- **A. Columns on `transcripts`** (`verdict`, `verdict_by`, `verdict_at`, `verdict_note`): simplest, but loses history.
- **B. `transcript_verdicts` table, append-only** (chosen): history and audit trail for free; the current verdict is the latest row.
- **C. Generic audit log:** more flexible, more than this needs.

## Shape (left to the builder unless noted)
- Table `transcript_verdicts(id, transcript_id FK cascade, verdict CHECK IN ('confirmed','false_alarm'), note, decided_by_user_id FK SET NULL, decided_at)`.
- `PUT /api/transcripts/{id}/verdict` `{verdict, note?}`: admin of the transcript's organisation (403 for managers, 404 outside the organisation, the same as other transcript routes). `GET` on the transcript includes `verdict` (current) and `verdict_history`.
- List endpoints include the current verdict, the level's hazard and confidence, and the uploader's display name, so pages can filter and show them; a `needs_attention` filter (or endpoint) returns unreviewed flagged and needs-review transcripts in the active organisation.
- Minimal UI in the current style (verdict buttons and note on the transcript page, verdict shown in lists). The full visual treatment comes with #67's Needs attention page.
- Tests: admin-only, organisation scoping, change and history, needs-attention membership, retention keeps verdicts on content purge.
