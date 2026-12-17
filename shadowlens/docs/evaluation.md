# Evaluating the classifiers

Issue #93 (part of the evaluation platform, #91). An evaluation **run** measures one classifier (Jev or the LLM judge), in one classifier version, on one dataset. Runs are stored per sample, and a transcript already classified is never paid for twice.

## Running one
From `shadowlens/`, with the backend's dependencies installed and `OPENROUTER_API_KEY` in `backend/.env`:

| Command | Does |
|---|---|
| `python scripts/evaluate_classifiers.py --dry-run` | Shows, per classifier, the samples already answered, the calls to make and their estimated cost. Runs nothing and needs no key |
| `python scripts/evaluate_classifiers.py` | Runs both classifiers on `gold-v1` and prints the metrics, the samples that differ from the gold labels, the calls and the cost |
| `--classifier jev` or `--classifier llm_judge` | Only one classifier |
| `--dataset ID` | Another dataset |
| `--report PATH` | Also writes a markdown report. Nothing is overwritten unless you name it |
| `--export PATH` | Also writes the runs as JSON, to keep in Git |
| `--list` | The stored runs |
| `--show RUN_ID` | A stored run, with the same output. Works with `--report` and `--export` |

The exit code is 0 when every run finished, 1 when one stopped early, and 2 when it could not start.

A first run on `gold-v1` makes 43 calls per classifier: 40 transcripts, three of which are read in two parts (#53). The estimated cost is the average of earlier calls of that classifier, so it is `unknown` before the first one.

## Finding out why (#94)
`scripts/investigate_run.py` works on stored runs: it makes no API call and needs no key.

| Command | Shows |
|---|---|
| `disagreements RUN_ID` | The samples the run got wrong, on what, and how sure it was. Filters: `--field`, `--category`, `--quality`, `--min-chars`, `--max-chars`, `--min-confidence`, `--max-confidence` |
| `confusion RUN_ID FIELD` | The samples in each cell of the confusion matrix |
| `compare BEFORE AFTER` | The change in each metric, and the answers that got better or worse |
| `thresholds RUN_ID` | The privacy metrics at other flag thresholds ([why 0.6](confidence_threshold.md)) |
| `sample RUN_ID NAME` | One transcript, its gold label and the answer of every classifier version, part by part when it was split |

- **How sure** is the probability the classifier gave its own answer. Usage quality has none, so a confidence filter never matches it.
- For "no illegal request", Jev's stored probability is how sure it is of "none", but the judge's is the chance of a violation: it gave 0.0 on all 35 in `gold-v1`, because its prompt does not say which. "How sure" allows for this; the raw `p=` in the sample view does not.
- A category or quality filter matches the gold label or the answer.
- Two runs are compared only on the same dataset, and only on the samples both answered. They can be two versions or two classifiers.
- The transcript is read from the dataset folder, and only if it is still the text the run measured. Without the folder, everything but the text is shown.

## In the browser (#95)
Evaluators (`docs/permissions.md`) find all of this at `/evaluation`: the runs, a run's results, confusion matrices and disagreements, one transcript, and two runs compared. Nothing in the customers' dashboard links to it, and the backend refuses everyone else. It uses `GET /api/evaluation/…` and shows only evaluation datasets.

**Starting a run** shows the calls and the expected cost first, and asks before any paid call. The backend works both out again and refuses if either changed since. One run at a time can be started this way. It goes on when the page is closed, and stops if the backend stops; the answers already received are kept.

The server needs the datasets (`data/`) and the OpenRouter key to start a paid run. The Docker image does not contain the transcripts, so there the interface only reads runs.

## What is reused
An answer is reused when the **text**, the **classifier** and the **classifier version** (`docs/classifier_versions.md`) are all the same. A new prompt, model, threshold or chunk setting is a new version, so everything is classified again, including by the classifier that did not change.

- Each transcript's answer is saved as soon as it is complete. After Ctrl+C or a stop, run the same command again: it continues from there.
- A transcript read in several parts is saved whole. If one part fails or is interrupted, all its parts are sent, and paid for, again.
- Errors are stored with the run but never reused, so the next run tries those samples again.
- A 401, 402 or 403 from OpenRouter (key, credit, permission) stops that classifier's run, since every later call would fail too.

## Reading the numbers
- `n/a` means undefined, not 0: for example, precision when nothing was predicted.
- A cost is `unknown` when OpenRouter did not report it, or when a call failed in a way that may still have been charged (a timeout, an unreadable answer). It is never shown as 0.
- "Including reused answers" is what all the run's answers took when they were first received; "Calls" and "Cost" are for this run only.
- **Illegal request (any category)** asks whether the hazard was found at all; **exact category** also needs the right category.
- **Usage quality** is ordered from poor to excellent. The mean distance is how many levels off the answers are.
- `gold-v1` has only 7 privacy leaks and 5 illegal requests, so one answer moves privacy recall by 14 points. Read small differences with care.

## Datasets
`data/datasets.json` declares each dataset: its labels file, its folder of transcripts, and the SHA-256 of its content (names, texts and labels, not the notes). Loading checks the hash, so a run always says exactly what it measured. Line endings don't matter: a Windows and a Linux copy are the same dataset.

**The transcripts are not in Git** (`data/raw_samples/` is ignored): 30 come from LMSYS-Chat-1M and 10 are synthetic (`scripts/add_synthetic_gold_examples.py`). On a new computer, copy the folder from one that has it. A missing or different file is reported before any call.

To add or change a dataset:
1. Never change one in place. Add a labels file and a folder, and a new id in `data/datasets.json` with an empty `sha256`.
2. Run `--dry-run --dataset <id>`: the error shows the hash to record.

## Stored
`backend/evaluation.db` (`SHADOWLENS_EVALUATION_DB_PATH` to change it) is separate from the app's database, so evaluation data and organisations' transcripts never mix. It is not in Git. It holds no transcript text, only its SHA-256, and drops any free text in the answers, such as the judge's notes.

- `predictions`: an answer, its calls, cost and latency, unique per text, classifier and version.
- `runs`: the dataset and its hash, the classifier version and its configuration, when, the status, the calls made and their cost.
- `run_samples`: each sample of a run, with its gold label, its answer or its error, and whether it was reused.

A run whose process was stopped by force stays `running` in the database; the interface shows it as "Not finished".

The database stays on one computer. To keep or share a run, export it to `data/evaluation_runs/` and commit the file.

The code is in `backend/app/evaluation/`: `datasets.py`, `metrics.py`, `store.py`, `runner.py`, `report.py`, `investigate.py`, `launcher.py` (starting a run from the browser) and `api.py`. The pages are in `frontend/src/pages/evaluation/`.
