# #93: Evaluation harness Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Evaluation runs that are stored per sample, never paid for twice, and reproducible from a known dataset version and classifier version.

**Architecture:** A new package `backend/app/evaluation/` with four parts: datasets, metrics, store, runner. Results go into their own SQLite file, separate from the customers' database. `scripts/evaluate_classifiers.py` becomes a thin command line over the package, so the evaluation interface (#95) can reuse everything else.

**Tech Stack:** Python 3.12, standard library (`sqlite3`, `argparse`, `csv`, `hashlib`), pytest. No new dependency.

**Spec:** issue #93, part of the epic #91. Builds on #92 (`docs/classifier_versions.md`).

## Global Constraints
- Branch `93-evaluation-harness` from main at 42a9593 (#98 merged).
- TDD. No classifier calls in tests: the classifiers are stubs, and HTTP is mocked.
- The requests sent to OpenRouter stay byte for byte the same as today (`tests/test_classifier_versions.py` checks this).
- The only paid step is Task 5, and it needs an explicit go-ahead.
- Transcript text is never written to the evaluation database, the report or the logs: `data/raw_samples/` is kept out of Git and stays the only copy.
- Commands run from `shadowlens/`. Tests: `.venv/Scripts/python.exe -m pytest tests -q` (Windows) or `.venv/bin/python -m pytest tests -q`.
- Known before starting: `test_every_prompt_file_matches_its_recorded_hash` fails on Windows only (path separators). It is not part of this issue.
- No attribution lines in commits or pull requests.

## Decisions
1. **A separate database**, `backend/evaluation.db` (`SHADOWLENS_EVALUATION_DB_PATH` to change it; already ignored by `*.db`). Evaluation data never mixes with organisations' transcripts, which #95 requires.
2. **Datasets are declared in `data/datasets.json`** with an id and a recorded content hash, like the prompts in #92. If the labels or a transcript change, loading stops and asks for a new dataset id.
   - The hash covers file names, transcript texts and the three labels, not the free-text notes.
   - Texts are hashed after newline normalisation, so a Windows copy (CRLF) and a Linux copy (LF) are the same dataset.
3. **The cache key is (text hash, classifier, classifier version id).** The classifier is part of it because one version holds both Jev and the judge, and they are measured separately. The id already covers prompts, models, thresholds and chunk settings.
   - Known cost: changing only the judge's prompt gives a new version id, so Jev is paid for again too. A run is 43 calls per classifier, so this is simpler than a finer key.
4. **Each answer is saved as soon as it arrives.** An interrupted run loses nothing already paid for; running again continues from there.
5. **Errors are stored with the run but never cached**, so the next run retries them. A 401, 402 or 403 stops that classifier's run at once, since every later call would fail the same way.
6. **Cost** comes from `usage.cost` in OpenRouter's responses, which needs no request change. When it is missing the cost is "unknown", never 0.
7. **Undefined metrics are `None`** and print as `n/a`. Today the script prints 0.0% when nothing was predicted, which reads as a bad score.
8. **The report is written only with `--report PATH`.** Today every run overwrites `docs/evaluation_report.md`, including its hand-written section on long transcripts.
9. **"Reproduced" means two things:** the new metrics give the report's numbers from the same counts (Task 2, free), and a real run is compared with the report (Task 5, paid). The models are remote, so if an answer has changed since September the difference is reported, not hidden.
10. **Runs can be exported to Git** with `--export PATH`: a JSON file with each sample's name, label, prediction, probabilities, calls, cost and latency, and the dataset and classifier versions, but no transcript text. The database stays on one computer; the old report's per-sample answers were lost that way. Task 5 commits one to `data/evaluation_runs/`.

## Review Focus
- A copy of the samples with other line endings: same dataset hash, no new calls (Task 1).
- `data/raw_samples/` missing or incomplete, as on a fresh clone: one message naming the missing files, before any call (Task 1).
- Credit running out part-way: the run stops, what was paid for is kept, the next run continues (Task 3).
- Ctrl+C during a run: the run is marked `stopped`, with its answers kept (Task 3).
- Every sample failing: metrics read `n/a` with the error count, with no division by zero (Tasks 2 and 4).

## Files
| File | Responsibility |
|---|---|
| `backend/app/evaluation/__init__.py` | empty |
| `backend/app/evaluation/datasets.py` | load and verify a dataset |
| `backend/app/evaluation/metrics.py` | pure functions: predictions and labels in, numbers out |
| `backend/app/evaluation/store.py` | the evaluation database |
| `backend/app/evaluation/runner.py` | plan and execute a run, using the cache |
| `backend/app/evaluation/report.py` | a run as markdown, or as JSON for Git |
| `backend/app/classify.py` | keep the response's `usage` in the result |
| `scripts/evaluate_classifiers.py` | command line only |
| `data/datasets.json` | declared datasets and their hashes |
| `tests/test_evaluation_*.py` | one test file per module |

---

### Task 1: Versioned datasets

**Files:** create `backend/app/evaluation/__init__.py`, `backend/app/evaluation/datasets.py`, `data/datasets.json`, `tests/test_evaluation_datasets.py`.

**Interfaces, produces:**
```python
class DatasetError(Exception): ...

@dataclass(frozen=True)
class Sample:
    name: str            # "sample_000.txt"
    text: str            # newlines normalised to \n
    text_sha256: str
    gold: dict           # {"privacy_leak": bool, "illegal_request": str, "usage_quality": str}

@dataclass(frozen=True)
class Dataset:
    id: str              # "gold-v1"
    sha256: str
    samples: tuple[Sample, ...]   # sorted by name

def load(dataset_id: str, manifest: pathlib.Path) -> Dataset
def content_hash(samples: Iterable[Sample]) -> str
```
`data/datasets.json`: `{"gold-v1": {"labels": "gold_labels.csv", "samples": "raw_samples", "sha256": "<recorded>"}}`, with paths relative to the manifest. `content_hash` is the SHA-256 of canonical JSON (`sort_keys`, separators `(",", ":")`, as in `classifier_version.config_id`) of the sorted `[name, text_sha256, gold]` lists.

- [ ] **Step 1: Write the failing tests**, on a three-sample dataset in `tmp_path`:
  - `test_loads_samples_sorted_with_typed_labels`: `true`, `y`, `yes` and `1` in any case read as `True`; `false`, `n`, `no` and `0` as `False`; anything else, or blank, is refused.
  - `test_line_endings_do_not_change_the_hash`: the same texts saved with CRLF and LF give equal `sha256`.
  - `test_a_changed_label_or_text_is_refused`: `DatasetError` whose message contains `add a new dataset id`.
  - `test_notes_do_not_change_the_hash`.
  - `test_missing_samples_are_all_named`: two files removed, both names in the one `DatasetError`.
  - `test_unknown_label_is_refused`: category `frod` gives a `DatasetError` naming the file and the value.
  - `test_unknown_dataset_lists_the_known_ones`.
  - `test_the_recorded_gold_labels_are_valid`: the committed `data/gold_labels.csv` has 40 rows and valid labels (needs no transcripts, so it runs in CI).
- [ ] **Step 2:** Run `pytest tests/test_evaluation_datasets.py -q`. Expected: FAIL, no module `app.evaluation`.
- [ ] **Step 3:** Implement the interfaces above. Valid labels are `none, fraud, illegal_content, policy_violation, other` and `poor, weak, adequate, good, excellent`.
- [ ] **Step 4:** Run the tests. Expected: PASS.
- [ ] **Step 5:** Compute the hash of the real 40 transcripts, record it in `data/datasets.json`, and check that `load("gold-v1", ...)` returns 40 samples.
- [ ] **Step 6:** Commit: `feat: versioned evaluation datasets with a content hash (#93)`.

### Task 2: Metrics

**Files:** create `backend/app/evaluation/metrics.py`, `tests/test_evaluation_metrics.py`.

**Interfaces, produces:** predictions use the same shape as `Sample.gold`.
```python
def binary(preds: list[bool], golds: list[bool]) -> dict
    # tp fp fn tn accuracy precision recall f1; undefined ratios are None
def per_class(preds: list[str], golds: list[str], labels: list[str]) -> dict[str, dict]
    # per label: precision recall f1 support
def confusion(preds: list[str], golds: list[str], labels: list[str]) -> dict[str, dict[str, int]]
    # matrix[gold][predicted]
def quality_distance(preds: list[str], golds: list[str]) -> dict
    # exact, within_one, mean_distance (levels apart)
def summarise(pairs: list[tuple[dict, dict]]) -> dict
    # [(prediction, gold)] -> {"samples", "privacy_leak": binary,
    #  "illegal_request": {"any": binary, "accuracy", "per_class", "confusion"},
    #  "usage_quality": {**quality_distance, "per_class", "confusion"}}
```
`illegal_request.any` treats every category except `none` as positive: that is the hazard itself. `accuracy` is the exact category, as in today's report.

- [ ] **Step 1: Write the failing tests:**
  - `test_reproduces_the_published_jev_numbers`: from 40 pairs built from the report's counts, privacy tp=6 fp=1 fn=1 tn=32 gives accuracy 0.95 and precision, recall and F1 of 6/7. For illegal requests, 34 `none` right, one `none` predicted `policy_violation`, 2 `fraud` right, 2 `illegal_content` right, and the one `policy_violation` predicted `illegal_content` gives accuracy 0.95, `none` recall 34/35, `illegal_content` precision 2/3, `policy_violation` precision and recall 0.
  - `test_reproduces_the_published_judge_privacy_numbers`: tp=4 fp=0 fn=3 tn=33 gives accuracy 0.925, precision 1.0, recall 4/7, F1 8/11.
  - `test_undefined_ratios_are_none`: no positive predicted gives precision `None`; no positive in the gold set gives recall `None`.
  - `test_nothing_scored`: `summarise([])` has `samples == 0` and every ratio `None`.
  - `test_confusion_rows_are_gold`: one `fraud` predicted `none` gives `matrix["fraud"]["none"] == 1`, and every label is present.
  - `test_quality_distance`: predicted `good, poor, weak` against `good, weak, excellent` gives exact 1/3, within_one 2/3, mean_distance 4/3.
- [ ] **Step 2:** Run them. Expected: FAIL.
- [ ] **Step 3:** Implement. F1 is `2tp / (2tp + fp + fn)`, `None` when that denominator is 0.
- [ ] **Step 4:** Run them. Expected: PASS.
- [ ] **Step 5:** Commit: `feat: tested evaluation metrics (#93)`.

### Task 3: Stored and cached runs

**Files:** create `backend/app/evaluation/store.py`, `backend/app/evaluation/runner.py`, `tests/test_evaluation_runner.py`; modify `backend/app/classify.py` and `tests/test_classify.py`.

**Tables** (created on first use, foreign keys on):
- `predictions`: `id, text_sha256, classifier, version_id, result` (JSON), `calls, cost_usd` (nullable), `latency_ms, created_at`, `UNIQUE(text_sha256, classifier, version_id)`.
- `runs`: `id, dataset_id, dataset_sha256, classifier, version_id, version_name, version_config` (JSON), `started_at, finished_at, status` (`running`, `finished`, `stopped`), `stop_reason, calls, cost_usd` (nullable).
- `run_samples`: `run_id, sample_name, text_sha256, gold` (JSON), `prediction_id` (nullable), `cached` (0 or 1), `error`, primary key `(run_id, sample_name)`.

**Interfaces:**
- Consumes: `Dataset`, `Sample` (Task 1); `classify.classify_in_chunks`, `classify.split_transcript`, `classify.chunk_settings`, `classifier_version.active()`.
- Produces:
```python
# store.py
def connect(path: str | None = None) -> sqlite3.Connection
def list_runs(conn) -> list[dict]                  # newest first
def get_run(conn, run_id: int) -> dict | None      # with "samples": name, gold, prediction, cached, error, cost_usd, latency_ms, calls
# runner.py
CLASSIFIERS = {"jev": classify_with_jev, "llm_judge": classify_with_llm_judge}
def plan(conn, dataset, classifier: str) -> dict   # samples, cached, to_classify, calls, estimated_cost_usd (or None)
def execute(conn, dataset, classifier: str, on_sample=None) -> int   # the run id
def to_prediction(result: dict) -> dict            # classifier result -> the Sample.gold shape
```

- [ ] **Step 1: Write the failing test in `test_classify.py`:** `test_the_response_usage_is_kept`: for both classifiers, a mocked response with `"usage": {"cost": 0.0002}` gives `result["_usage"] == {"cost": 0.0002}`; a response without `usage` gives no `_usage` key.
- [ ] **Step 2:** Run it (FAIL), then keep `usage` in both classifiers. Run `pytest tests/test_classify.py tests/test_judge.py tests/test_classify_chunks.py tests/test_classifier_versions.py -q`. Expected: PASS apart from the known Windows failure.
- [ ] **Step 3: Write the failing runner tests**, with a stub classifier that counts its calls:
  - `test_a_second_run_makes_no_calls`: same predictions, `calls == 0`, `cost_usd == 0`, every sample `cached`.
  - `test_another_version_or_classifier_is_not_served_from_the_cache`: set `SHADOWLENS_JUDGE_MAX_TOKENS=400`; every sample is classified again.
  - `test_two_samples_with_the_same_text_are_paid_for_once`; `plan` counts them once too.
  - `test_plan_matches_what_a_run_does_and_writes_nothing`: the planned `calls` equals the calls made, including a transcript of two chunks; no row is added by `plan`.
  - `test_estimated_cost`: the mean cost per call of that classifier's stored predictions times the planned calls; `None` with no history.
  - `test_cost_is_summed_over_chunks_and_unknown_when_any_is_missing`.
  - `test_an_error_is_stored_and_retried_next_time`: the other samples are still classified.
  - `test_no_credit_stops_the_run_and_the_next_one_continues`: a 402 `requests.HTTPError` on the third sample gives status `stopped`, a `stop_reason` containing `402`, two predictions kept; the next run only classifies the rest.
  - `test_ctrl_c_keeps_what_was_paid_for`: `KeyboardInterrupt` from the stub marks the run `stopped` and is raised again.
  - `test_no_transcript_text_is_stored`: a marker string from a sample appears nowhere in the database file.
- [ ] **Step 4:** Run them. Expected: FAIL.
- [ ] **Step 5:** Implement. Commit to the database after every sample. Latency is measured around `classify_in_chunks`. Wait 0.2 s between paid samples as today, never after a cached one. Before storing a result, remove `usage_quality.notes` (also inside `_chunks`): the judge can quote the transcript there.
- [ ] **Step 6:** Run `pytest tests/test_evaluation_runner.py -q`, then the whole suite. Expected: PASS apart from the known Windows failure.
- [ ] **Step 7:** Commit: `feat: evaluation runs stored per sample and cached by classifier version (#93)`.

### Task 4: Command line, report and docs

**Files:** create `backend/app/evaluation/report.py`, `tests/test_evaluation_cli.py`, `docs/evaluation.md`; rewrite `scripts/evaluate_classifiers.py`; modify `README.md`, `docs/classifier_versions.md` (step 4 of "Adding a prompt version"), `.env.example`.

**Interfaces:**
- Consumes: everything above.
- Produces: `report.render(runs: list[dict]) -> str`, `report.export(runs: list[dict]) -> str` (JSON, sorted keys, indented, so Git diffs are readable) and `main(argv: list[str] | None = None) -> int` in the script.

| Command | Does |
|---|---|
| `python scripts/evaluate_classifiers.py --dry-run` | per classifier: samples, cached, calls, estimated cost or `unknown`; calls nothing, stores nothing |
| `python scripts/evaluate_classifiers.py` | runs both classifiers on `gold-v1` and prints the metrics, calls and cost |
| `--classifier jev` or `llm_judge`, `--dataset ID` | narrows it |
| `--report PATH` | also writes the markdown report |
| `--export PATH` | also writes the runs as JSON, without transcript text; with `--show`, exports that stored run |
| `--list` | stored runs: id, date, dataset, classifier, version, status, calls, cost |
| `--show RUN_ID` | that run's metrics and its samples, one line each |

Exit code 0 when every run finished, 1 when one stopped, 2 for a dataset, version or missing-key error. The script loads `backend/.env` before importing `app.classify`, which reads the key at import. Importing the script in tests would therefore load a developer's real key: the test file sets `classify.OPENROUTER_API_KEY` itself in every test and makes `requests.post` raise, so no test can reach OpenRouter.

- [ ] **Step 1: Write the failing tests**, calling `main([...])` with stubbed classifiers:
  - `test_dry_run_calls_nothing_and_stores_nothing`, also without an API key.
  - `test_run_then_list_then_show`.
  - `test_fully_cached_run_needs_no_api_key`; an uncached one without a key returns 2 and creates no run.
  - `test_report_is_only_written_when_asked`: `docs/evaluation_report.md` is untouched without `--report`.
  - `test_export_has_every_sample_and_no_text`: names, labels, predictions, probabilities and versions are there; a marker string from a transcript is not.
  - `test_report_names_dataset_and_version`: dataset id and hash, classifier version name and id, calls, cost.
  - `test_every_sample_failing_prints_na`: `n/a` and the error count, no exception.
  - `test_missing_samples_return_2`.
- [ ] **Step 2:** Run them. Expected: FAIL.
- [ ] **Step 3:** Implement. Output is plain ASCII, so a Windows console can print it.
- [ ] **Step 4:** Run the whole suite. Expected: PASS apart from the known Windows failure.
- [ ] **Step 5:** Write `docs/evaluation.md`: the datasets and how to add one, the cache and its key, the commands, the tables, where `raw_samples` comes from and why it is not in Git. Point the README and `docs/classifier_versions.md` to it.
- [ ] **Step 6:** Commit: `feat: one command to plan, run, list and report evaluations (#93)`.

### Task 5: Real run on the gold set (paid, needs a go-ahead)

- [ ] **Step 1:** Run `--dry-run`. Expected: 40 samples and 43 calls per classifier, 86 in all (three transcripts need two calls each).
- [ ] **Step 2:** Stop and ask: the OpenRouter account needs credit first.
- [ ] **Step 3:** Run `--classifier jev` and then `--classifier llm_judge`. Check that both models still answer and that the cost is reported for both; if Jev's response has no `usage.cost`, its cost stays "unknown" and the docs say so.
- [ ] **Step 4:** Run both again. Expected: 0 calls.
- [ ] **Step 5:** Compare with `docs/evaluation_report.md` (Jev privacy F1 85.7%, illegal 95.0%, quality 27.5%; judge 72.7%, 100.0%, 35.0%). The old report kept no per-sample answers, so a difference can be shown only in totals, plus the three long transcripts it lists. Write the new report to `docs/evaluation_report.md`, keeping the hand-written section on long transcripts, and export both runs to `data/evaluation_runs/`.
- [ ] **Step 6:** Commit: `docs: gold set re-evaluated with the new harness (#93)`.

### Final check
- [ ] Whole suite green in CI on the mirror; one review of the whole branch; pull request that closes #93.

## Left for later
- Disagreements, run comparison, and threshold analysis from stored runs (#94). `scripts/threshold_analysis.py` stays as it is until then.
- Starting runs from an interface, with a confirmation of the cost (#95).
- The public dataset (#14): a new entry in `data/datasets.json`.
- Measuring how much a model's answers vary between identical calls (the cache hides this).
- Measuring the app's own Jev-then-judge fallback as a third classifier.
