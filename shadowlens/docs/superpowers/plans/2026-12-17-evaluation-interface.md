# Evaluation Interface (#95) Implementation Plan

**Goal:** browse runs, read metrics, investigate mistakes and start a run, in an area customers never see.

**Architecture:** a separate area at `/evaluation` in the same frontend, with its own header and no link from the customers' navigation, loaded only when opened. It uses the #94 API. The backend decides who gets in; the interface only shows the refusal.

**Spec:** issue #95. Needs #94 (PR #102).

## Decisions
- **Access** is the evaluator role of #94, checked by the API on every request. `/api/auth/me` does not mention it.
- **Starting a run:** `GET /plan` says the calls and estimated cost; `POST /runs` must send back the same two values. The backend plans again and answers 409 if either differs, so a run never costs something nobody confirmed. An unknown cost is confirmed as unknown.
- **One run at a time** per backend. It runs in the background and is saved per sample, so a restart loses nothing already paid for.
- A run stored as `running` that this backend is not doing (stopped by force, or started from a terminal) is shown as "Not finished".
- Red, amber and green stay reserved for awareness levels (`DESIGN.md`): better, worse, right and wrong are said in words.

## Tasks
- [x] **1. Backend:** `GET /options`, `GET /plan`, `POST /runs`; `on_start` in `runner.execute`. Tests: access, no run without the right confirmation, one at a time, missing key or transcripts.
- [x] **2. Pages:** runs and starting one, a run (metrics, disagreements, confusion matrices, thresholds), a sample, comparing two runs.
- [x] **3. Docs and a check in the real app**, desktop and phone, with stubbed classifiers: no paid call.
