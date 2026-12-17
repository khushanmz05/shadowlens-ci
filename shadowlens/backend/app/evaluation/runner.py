"""Evaluation runs (issue #93): one classifier on one dataset.

An answer already stored for the same text, classifier and classifier version
is reused. Each transcript's answer is saved as soon as it is complete, so a
run that stops half-way keeps them, and running again continues from there. A
transcript read in parts is saved whole: if a part fails, all are sent again.
"""
import json
import sqlite3
import threading
import time
from datetime import datetime, timezone

import requests

from .. import classifier_version, classify
from . import store
from .datasets import Dataset, Sample
from .store import to_prediction  # noqa: F401  (part of this module's interface)

CLASSIFIERS = {"jev": classify.classify_with_jev, "llm_judge": classify.classify_with_llm_judge}

PAUSE_SECONDS = 0.2   # between paid samples, to be polite to the API
# No key, no credit, not allowed: every later call would fail the same way.
STOP_STATUSES = {401, 402, 403}


class _Meter:
    """Counts the calls of one sample and adds up what they cost."""

    def __init__(self, classify_one):
        self._classify_one = classify_one
        self._lock = threading.Lock()   # parts are classified in parallel
        self.calls = 0
        self.cost: float | None = 0.0

    def _add(self, cost: float | None) -> None:
        with self._lock:
            self.cost = None if cost is None or self.cost is None else self.cost + cost

    def __call__(self, text: str) -> dict:
        with self._lock:
            self.calls += 1
        try:
            result = self._classify_one(text)
        except requests.HTTPError:
            raise   # refused: not charged
        except BaseException:
            self._add(None)   # a timeout, an odd answer or Ctrl+C may have been charged
            raise
        self._add((result.get("_usage") or {}).get("cost"))
        return result


def _storable(result: dict) -> dict:
    """Only the fields we know: a judge's notes, or fields it adds, can quote
    the transcript, and no transcript text may be stored."""
    kept = {
        "privacy_leak": {k: result["privacy_leak"][k] for k in ("flag", "probability")},
        "illegal_request": {k: result["illegal_request"][k] for k in ("category", "probability")},
        "usage_quality": {"label": result["usage_quality"]["label"]},
        "_classifier_used": result.get("_classifier_used"),
    }
    if "_coverage" in result:
        kept["_coverage"] = result["_coverage"]
    if "_chunks" in result:
        kept["_chunks"] = [_storable(chunk) for chunk in result["_chunks"]]
    return kept


def plan(conn: sqlite3.Connection, dataset: Dataset, classifier: str) -> dict:
    """What a run would do now. Calls nothing and stores nothing."""
    version = classifier_version.active()
    size, cap, overlap = classify.chunk_settings()
    cached, to_classify = 0, {}
    for sample in dataset.samples:
        if store.find_prediction(conn, sample.text_sha256, classifier, version.id) is not None:
            cached += 1
        else:
            to_classify[sample.text_sha256] = sample.text
    calls = sum(len(classify.split_transcript(text, size, overlap, cap)[0]) for text in to_classify.values())
    mean = store.mean_cost_per_call(conn, classifier)
    return {
        "samples": len(dataset.samples),
        "cached": cached,
        "to_classify": len(to_classify),
        "calls": calls,
        "estimated_cost_usd": 0 if calls == 0 else None if mean is None else mean * calls,
    }


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def execute(conn: sqlite3.Connection, dataset: Dataset, classifier: str, on_sample=None, on_start=None) -> int:
    """Run and store; returns the run's id. `on_start(run_id)` is called before
    the first sample, `on_sample(sample)` after each one is saved."""
    version = classifier_version.active()
    run_id = conn.execute(
        """INSERT INTO runs (dataset_id, dataset_sha256, samples_total, classifier, version_id, version_name,
                             version_config, started_at, status, cost_usd)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'running', 0)""",
        (dataset.id, dataset.sha256, len(dataset.samples), classifier, version.id, version.name,
         json.dumps(version.config, sort_keys=True), _now()),
    ).lastrowid
    conn.commit()
    if on_start:
        on_start(run_id)

    status, reason, paid = "stopped", "interrupted", False
    try:
        for sample in dataset.samples:
            prediction_id = store.find_prediction(conn, sample.text_sha256, classifier, version.id)
            cached = prediction_id is not None
            error = stop = None
            if not cached:
                if paid:
                    time.sleep(PAUSE_SECONDS)
                paid = True
                prediction_id, error, stop = _classify(conn, run_id, sample, classifier, version.id)
            conn.execute(
                "INSERT INTO run_samples (run_id, sample_name, text_sha256, gold, prediction_id, cached, error) "
                "VALUES (?, ?, ?, ?, ?, ?, ?)",
                (run_id, sample.name, sample.text_sha256, json.dumps(sample.gold), prediction_id, int(cached), error),
            )
            conn.commit()
            if on_sample:
                on_sample(sample)
            if stop:
                reason = stop
                break
        else:
            status, reason = "finished", None
    finally:
        conn.execute(
            "UPDATE runs SET status = ?, stop_reason = ?, finished_at = ? WHERE id = ?",
            (status, reason, _now(), run_id),
        )
        conn.commit()
    return run_id


def _classify(conn, run_id: int, sample: Sample, classifier: str, version_id: str) -> tuple[int | None, str | None, str | None]:
    """(prediction id, error, reason to stop the run). Saves the answer and
    adds the calls and cost to the run, whatever happened."""
    meter = _Meter(CLASSIFIERS[classifier])
    started = time.perf_counter()
    try:
        result = classify.classify_in_chunks(sample.text, meter)
    except Exception as e:
        error = f"{type(e).__name__}: {e}"[:300]
        response = getattr(e, "response", None)
        refused = response is not None and response.status_code in STOP_STATUSES
        return None, error, error if refused else None
    else:
        conn.execute(
            """INSERT OR IGNORE INTO predictions
               (text_sha256, classifier, version_id, result, calls, cost_usd, latency_ms, created_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            (sample.text_sha256, classifier, version_id, json.dumps(_storable(result)), meter.calls, meter.cost,
             round((time.perf_counter() - started) * 1000), _now()),
        )
        return store.find_prediction(conn, sample.text_sha256, classifier, version_id), None, None
    finally:
        # NULL + anything is NULL: once unknown, the run's cost stays unknown.
        conn.execute("UPDATE runs SET calls = calls + ?, cost_usd = cost_usd + ? WHERE id = ?",
                     (meter.calls, meter.cost, run_id))
        conn.commit()
