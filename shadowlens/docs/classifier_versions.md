# Classifier versions

Issue #92 (part of the evaluation platform, #91). A **classifier version** is everything that decides a transcript's findings. Every transcript records the version it was classified with, so old and new findings can be told apart, and evaluation runs (#93) can be compared and cached by version.

## What a version contains

| Part | Where it comes from |
|---|---|
| Jev model and question version | `backend/app/classifier_versions.json`, questions in `backend/app/prompts/jev/<version>.json` |
| LLM judge model, prompt version and token limit | `classifier_versions.json`, prompt in `backend/app/prompts/judge/<version>.txt` |
| Flag and review thresholds (0.6 / 0.15) | `classifier_versions.json`; the classifiers and the levels in the app (`filters.py`) both use them |
| Chunk size, chunk cap, overlap (#53) | `classifier_versions.json`, overridable by environment |

The **id** (`cv-` and 12 hex characters) is the SHA-256 of the whole configuration as canonical JSON, including each prompt file's SHA-256. The same setup always gets the same id, and any change gets a new one. The **name** comes from the registry (for example `2026-12-v1`).

The id is the identity. The name is the label recorded the first time that id classified something: if two registry entries (or an entry plus overrides) end up with the same configuration, they share one id and keep the first name.

## Choosing the version
- `SHADOWLENS_CLASSIFIER_VERSION` names an entry of `classifier_versions.json`. The default is the last entry.
- `SHADOWLENS_CLASSIFY_CHUNK_CHARS`, `SHADOWLENS_MAX_CLASSIFY_CHUNKS` and `SHADOWLENS_JUDGE_MAX_TOKENS` are unset by default (also in `docker-compose.yml`), and when set they override the version's values. An override gives a different id, and the name becomes `<name> + overrides`, so findings never claim a setup they did not use.
- The backend checks the version at start-up: an unknown name, or a prompt file that no longer matches its recorded hash, stops it with a clear message.

## Adding a prompt version
1. Never edit an existing prompt file (`.gitattributes` keeps their line endings as they are, since the hash covers every byte): `prompts/HASHES.json` records each file's SHA-256, and `tests/test_classifier_versions.py` and the start-up check fail on any change.
2. Add a new file (for example `prompts/judge/v2.txt`) and its hash to `HASHES.json`.
3. Add a new entry to `classifier_versions.json` (for example `2027-01-v2`) that uses it. The previous entries stay, so their findings remain explained.
4. Run the evaluation (`scripts/evaluate_classifiers.py`, see [evaluation.md](evaluation.md)) and compare with the previous version before making it the default.

## Stored
- `classifier_versions` (`id`, `name`, `config` JSON, `first_used_at`): a version is recorded the first time it classifies something.
- `transcripts.classifier_version`: the version of each transcript. Its `raw_result` also carries the id, name and configuration.
- Transcripts classified before #92 have the version `legacy` ("legacy (before versioning)"). They used the same prompts and models as `2026-12-v1`. Before #53, the classifiers read only the first 6,000 characters in one call, and before #87, the judge had no token limit. Which of these applied to each transcript is not known, so they don't claim `2026-12-v1`.

## Levels of older transcripts
Levels (flagged, needs review, cleared) are computed when transcripts are listed, with the **active** version's thresholds. Today every version uses 0.6 / 0.15. If a future version changes the thresholds, older transcripts would be re-levelled with the new ones. Before that happens, `filters.py` should use each transcript's own version thresholds (noted in the plan's "Left for later").

## Shown
The transcript page names the version next to the classifier prediction ("version 2026-12-v1"; hover shows the id), and the transcript PDF has a "Classifier:" line. The evaluation report states the version it measured.

## Versions

| Name | Id | Notes |
|---|---|---|
| `2026-12-v1` | `cv-6fd96be8eaa5` | Jev `typesafe/jev-1.13` (questions v1), judge `openai/gpt-4o-mini` (prompt v1, 300 tokens), thresholds 0.6 / 0.15, chunks of 6,000 characters, at most 10, overlap 500 |
| `legacy` | `legacy` | Before #92, see above |
