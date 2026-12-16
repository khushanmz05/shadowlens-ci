# #92: Version the classification system and its prompts

Issue #92, first step of the evaluation platform epic (#91). Everything that decides a transcript's findings is spread through `backend/app/classify.py` and `filters.py`:
- the LLM judge prompt and the Jev questions are string literals;
- the models (`typesafe/jev-1.13`, `openai/gpt-4o-mini`) are literals;
- the 0.6 / 0.15 thresholds appear three times;
- the chunk settings (#53) and the judge token limit (#87) come from the environment.

Nothing records which combination produced a transcript's findings, so a prompt edit silently changes results and old and new findings can't be told apart. The harness (#93) needs this to store and cache runs by version.

## Global constraints
- Branch `92-classifier-versions` from main at 1090eb4 (#88 merged).
- TDD. No classifier calls in tests or checks: the HTTP calls are mocked.
- Frontend (one line on the transcript page) uses the impeccable skill and `DESIGN.md`.
- Docker check with temporary data, deleted afterwards. Commit locally; push only after you have tested.

## Decisions (the open ones are asked separately)
1. **Prompts are files.**
   - `backend/app/prompts/judge/v1.txt` holds today's judge prompt and `backend/app/prompts/jev/v1.json` today's Jev questions, both word for word.
   - A new wording is a new file (`v2`), never an edit. `backend/app/prompts/HASHES.json` records each file's SHA-256, and a test fails when a file no longer matches its recorded hash.
2. **Classifier version = the full configuration**, in one module (`backend/app/classifier_version.py`):
   - Jev model and question version; judge model and prompt version;
   - flag and review thresholds;
   - chunk size, chunk cap, overlap, judge token limit.
   - Its id is derived from the content (`cv-` plus the first 12 hex characters of the SHA-256 of the canonical JSON, prompt texts included), so the same setup always gets the same id, and changing an environment setting gives a different id.
   - Versions also get a readable name from a small registry (`backend/app/classifier_versions.json`, for example `2026-12-v1`). The registry entry pins the default settings. If the environment overrides one, the id changes and the name gets a suffix ("2026-12-v1 + overrides").
3. **One source for every value.**
   - `classify.py` reads the prompts, models, thresholds and chunk settings from the active version.
   - `filters.py` reads the thresholds from the same place.
   - Requests stay byte-for-byte the same as today (tested).
4. **Choosing the version:** `SHADOWLENS_CLASSIFIER_VERSION` names a registry entry, default the latest. An unknown name stops the backend at start-up with a clear message, rather than classifying with something unexpected.
5. **Stored:**
   - a new table `classifier_versions` (id, name, config JSON, first used); every version that classifies something is recorded once;
   - a new column `transcripts.classifier_version`;
   - each transcript's `raw_result` also carries the id.
6. **Existing transcripts:** see the question. Recommended: they get the version `legacy`, described honestly in the table: the same prompts and models, but before #53 only the first 6,000 characters in one call, and before #87 no judge token limit. We can't tell exactly which of those applied to each row, so we don't claim the current version.
7. **Shown:** the transcript page shows the version's name in the classifier prediction ("Classifier 2026-12-v1"), and the per-transcript PDF says the same. No new API route: the version comes with the transcript.
8. **Docs:** `docs/classifier_versions.md` covers what a version contains, how to add a prompt version, and the registry. The README classifier section and `docs/data_model.md` are updated too.

## Tests (TDD), `tests/test_classifier_versions.py` (new)
- The prompt files match `HASHES.json`; a changed prompt fails the test with a message saying to add a new version.
- The same configuration gives the same id; changing a prompt, a model, a threshold or an environment setting changes it; the id is stable across runs (a fixed expected id for `2026-12-v1`).
- Requests are unchanged: the judge prompt text and the Jev questions sent are exactly today's (snapshot of today's literals).
- `SHADOWLENS_CLASSIFIER_VERSION` selects a registry entry; an unknown one raises at start-up.
- Uploads store the version id and record the version row once; `get_transcript` and `list_transcripts` return it with its name.
- The upgrade marks existing transcripts `legacy` once.
- `filters` uses the version's thresholds.
- The whole suite stays green (503 today).

## Tasks
1. Prompt files, hashes, `classifier_version.py`, the registry.
2. `classify.py` and `filters.py` read from the active version.
3. `db.py`: the table, the column, the upgrade, saving and returning the version.
4. Transcript page line and PDF line (impeccable).
5. Docs.
6. Verify: pytest, frontend tests, tsc, lint, contrast, the design detector; Docker with temporary data and a stubbed classifier; delete the data.
7. Final review by a separate reviewer (opus), then commit.

## Amendments during the build
- The version is cached per environment (`lru_cache`), since `filters.py` asks for the thresholds for every listed transcript.
- The transcript page reads "Classifier prediction · version 2026-12-v1" (the id on hover).
- After the review:
  - `.gitattributes` keeps the prompt files' bytes as they are, so a Windows checkout with `autocrlf` does not break the hash check;
  - `docker-compose.yml` no longer pins the chunk and token settings, so a future version's values are not silently overridden;
  - results carry a copy of the configuration; the request test compares JSON text (key order) and covers braces in a transcript;
  - the doc explains that the id is the identity and the name a first-seen label, and how levels of older transcripts are computed.

## Left for later
- Choosing a version per organisation, or classifying with two versions side by side (A/B): the harness (#93) does this offline.
- Re-classifying stored transcripts with a new version.
- An admin page listing versions (the evaluation interface, #95).
- Levels of older transcripts from their own version's thresholds (needed only once a version changes them).
