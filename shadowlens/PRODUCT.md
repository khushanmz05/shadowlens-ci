# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Users
Company **admins** and **managers** responsible for how employees use AI assistants. They use ShadowLens on desktop at work (laptops and office monitors), checking it routinely, typically once a day, to find out whether anything risky happened and which transcripts need attention. Admins can read conversation text and give verdicts; managers see findings, incidents, trends and reports, but never raw conversation text.

## Product Purpose
ShadowLens classifies uploaded transcripts of employees' conversations with AI assistants: privacy leaks, illegal or policy-violating requests, and usage quality. It turns them into findings, incidents and trends an organisation can act on. Success: an admin or manager opens it and understands what they are looking at without thinking twice: what is risky, how serious it is, and what to do next.

## Positioning
A governance tool built around human review: the classifier only proposes, and an admin who has read the conversation decides (Confirmed / False alarm). Privacy safeguards are part of the product, not settings: retention presets, organisation isolation, managers never see conversation text.

## Operating Context
- Daily check: "Needs attention", the flagged and to-review transcripts nobody has given a verdict yet, newest first, with counts over a stated period.
- Admin review: open a transcript, read the evidence, give a verdict with an optional note. Verdicts can be changed and record who and when.
- Uploading .txt/.json transcripts (single or bulk) into the active organisation.
- Organisation management: switching organisations, members and roles, invitation links.
- Reports: findings report and per-transcript PDFs; usage-quality trends.

## Capabilities and Constraints
- React + Vite + TypeScript frontend, FastAPI backend; Tailwind v4 and shadcn are installed.
- Terms must stay distinct and consistent: *prediction* (classifier output), *finding*, *incident* (confirmed by an admin), *flagged* / *needs review* / *cleared* (severity).
- Missing values are shown as unavailable, never as zero. No invented metrics or demo statistics in the product.
- Undecided: the review/verdict feature is specified but not built yet (separate issue before #67).

## Brand Commitments
The name **ShadowLens** stays. The logo, colours and everything else may be redesigned (confirmed 2026-11-12).

## Evidence on Hand
- Real transcripts and classifier results in the local database (`backend-data` Docker volume).
- Legal and consent write-up: `docs/legal_consent.md`.
- No customers, testimonials or benchmarks exist; none may be invented.

## Product Principles
1. Understood the first time: every number says what it counts and over which period; each page leads with its answer.
2. Humans decide, the classifier proposes: predictions never read as verified incidents.
3. Colour means something: severity is shown the same way everywhere.
4. Nothing is on screen that does nothing: no placeholder or "soon" controls, no fake status.
5. Privacy by design is visible: restricted and purged states are explained, never hidden.

## Accessibility & Inclusion
WCAG 2.2 AA (B2B software sold in the EU; European Accessibility Act).
