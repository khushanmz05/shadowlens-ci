# Evaluation Investigation (#94) Implementation Plan

**Goal:** see where and why a classifier is wrong, and what a new version fixed or broke, from stored runs and without any API call.

**Architecture:** `evaluation/investigate.py` holds pure functions on runs from `store.get_run`. `evaluation/api.py` exposes them under `/api/evaluation`, and `scripts/investigate_run.py` prints them until the interface (#95) exists.

**Spec:** issue #94, on top of #93 (`docs/evaluation.md`).

## Decisions
- **Wrong** means an answer that differs from the gold label on a hazard (`privacy_leak`, `illegal_request`) or on `usage_quality`. Samples with an error have no answer: they are listed apart, never counted as wrong.
- **Confidence** is how sure the classifier was of the answer it gave: the privacy probability when it flagged, 1 minus it when it did not; the category's probability for illegal requests (1 minus it for the judge's "none", which it reports as the chance of a violation). Usage quality has none, so a confidence filter never matches it.
- **Category and quality filters** match the gold label or the answer, on a sample wrong on that field.
- **Comparing** needs the same dataset content (hash), not the same classifier. Metrics use only the samples both runs answered; the others are listed. For usage quality, nearer to the gold level is better.
- **Threshold analysis** uses the stored privacy probability. It replaces `scripts/threshold_analysis.py`, which paid for 40 calls each time.
- **Sample view:** the transcript is read from the dataset folder, only when its hash is still the run's. It is never stored. Where the folder is absent (Docker, another computer), the answers are shown and the page says why the text is not.
- **Parts (#53)** are cut again with the settings of the version that answered, and shown only if their number matches the stored answers.
- **Access:** an evaluator is a ShadowLens role (`users.is_evaluator`), given with `python -m app.evaluators`, never by an organisation's admin. Everyone else gets 403, API keys too.

## Tasks
- [x] **1. Functions** (`investigate.py`, `store.answers`, `chars` per sample): `disagreements`, `confusion_samples`, `compare`, `thresholds`, `sample_view`. Tests on fixtures, and the threshold table of `docs/confidence_threshold.md` reproduced from the exported run.
- [x] **2. API and access**: `GET /api/evaluation/runs`, `/runs/{id}`, `/runs/{id}/disagreements`, `/runs/{id}/confusion/{field}`, `/runs/{id}/thresholds`, `/runs/{id}/samples/{name}`, `/compare?before=&after=`. Tests: 403 for admins, managers and API keys, 401 signed out, 404 and 422, no request to OpenRouter.
- [x] **3. Command line and docs**: `scripts/investigate_run.py`; remove `scripts/threshold_analysis.py`; `docs/evaluation.md`, `docs/permissions.md`, `docs/confidence_threshold.md`.

## Left for #95
Pages, starting a run, and showing the role in the interface.
