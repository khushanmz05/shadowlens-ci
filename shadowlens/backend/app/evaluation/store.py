"""The evaluation database (issue #93).

Its own SQLite file, never the customers' database: evaluation data and
organisations' transcripts must not mix (#95). It holds answers, labels and
scores, and a SHA-256 of each text, but no transcript text.

- `predictions`: one classifier's answer on one text with one classifier
  version. The unique key is the cache: an answer is never paid for twice.
- `runs`: what was measured (dataset, classifier, version), when, and its
  calls and cost.
- `run_samples`: each sample of a run, with its gold label and its answer or
  its error.
"""
import json
import os
import pathlib
import sqlite3

DEFAULT_PATH = pathlib.Path(__file__).resolve().parents[2] / "evaluation.db"

SCHEMA = """
CREATE TABLE IF NOT EXISTS predictions (
    id INTEGER PRIMARY KEY,
    text_sha256 TEXT NOT NULL,
    classifier TEXT NOT NULL,
    version_id TEXT NOT NULL,
    result TEXT NOT NULL,
    calls INTEGER NOT NULL,
    cost_usd REAL,
    latency_ms INTEGER NOT NULL,
    created_at TEXT NOT NULL,
    UNIQUE (text_sha256, classifier, version_id)
);
CREATE TABLE IF NOT EXISTS runs (
    id INTEGER PRIMARY KEY,
    dataset_id TEXT NOT NULL,
    dataset_sha256 TEXT NOT NULL,
    samples_total INTEGER NOT NULL,
    classifier TEXT NOT NULL,
    version_id TEXT NOT NULL,
    version_name TEXT NOT NULL,
    version_config TEXT NOT NULL,
    started_at TEXT NOT NULL,
    finished_at TEXT,
    status TEXT NOT NULL CHECK (status IN ('running', 'finished', 'stopped')),
    stop_reason TEXT,
    calls INTEGER NOT NULL DEFAULT 0,
    cost_usd REAL
);
CREATE TABLE IF NOT EXISTS run_samples (
    run_id INTEGER NOT NULL REFERENCES runs (id) ON DELETE CASCADE,
    sample_name TEXT NOT NULL,
    text_sha256 TEXT NOT NULL,
    gold TEXT NOT NULL,
    prediction_id INTEGER REFERENCES predictions (id),
    cached INTEGER NOT NULL,
    error TEXT,
    PRIMARY KEY (run_id, sample_name)
);
"""


def connect(path: str | None = None) -> sqlite3.Connection:
    conn = sqlite3.connect(path or os.environ.get("SHADOWLENS_EVALUATION_DB_PATH") or DEFAULT_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.executescript(SCHEMA)
    return conn


def to_prediction(result: dict) -> dict:
    """A classifier's result in the shape of a gold label."""
    return {
        "privacy_leak": result["privacy_leak"]["flag"],
        "illegal_request": result["illegal_request"]["category"],
        "usage_quality": result["usage_quality"]["label"],
    }


def to_probabilities(result: dict) -> dict:
    return {hazard: result[hazard]["probability"] for hazard in ("privacy_leak", "illegal_request")}


def answers(conn: sqlite3.Connection, text_sha256: str) -> list[dict]:
    """Every stored answer on one text, oldest first, with its version (#94)."""
    return [
        {**dict(row), "result": json.loads(row["result"]), "version_config": json.loads(row["version_config"])}
        for row in conn.execute(
            """SELECT p.classifier, p.version_id, r.version_name, r.version_config, p.result, p.created_at
               FROM predictions p
               JOIN (SELECT version_id, version_name, version_config FROM runs GROUP BY version_id) r
                 ON r.version_id = p.version_id
               WHERE p.text_sha256 = ? ORDER BY p.id""",
            (text_sha256,),
        )
    ]


def find_prediction(conn: sqlite3.Connection, text_sha256: str, classifier: str, version_id: str) -> int | None:
    row = conn.execute(
        "SELECT id FROM predictions WHERE text_sha256 = ? AND classifier = ? AND version_id = ?",
        (text_sha256, classifier, version_id),
    ).fetchone()
    return row["id"] if row else None


def mean_cost_per_call(conn: sqlite3.Connection, classifier: str) -> float | None:
    """From the answers whose cost is known; None without any."""
    return conn.execute(
        "SELECT SUM(cost_usd) / SUM(calls) FROM predictions WHERE classifier = ? AND cost_usd IS NOT NULL",
        (classifier,),
    ).fetchone()[0]


def _run(row: sqlite3.Row) -> dict:
    return {**dict(row), "version_config": json.loads(row["version_config"])}


def list_runs(conn: sqlite3.Connection) -> list[dict]:
    """Newest first, without their samples."""
    return [_run(row) for row in conn.execute("SELECT * FROM runs ORDER BY id DESC")]


def get_run(conn: sqlite3.Connection, run_id: int) -> dict | None:
    """A run with its samples, in the order they were classified."""
    row = conn.execute("SELECT * FROM runs WHERE id = ?", (run_id,)).fetchone()
    if row is None:
        return None
    samples = []
    for s in conn.execute(
        """SELECT s.*, p.result, p.calls, p.cost_usd, p.latency_ms
           FROM run_samples s LEFT JOIN predictions p ON p.id = s.prediction_id
           WHERE s.run_id = ? ORDER BY s.rowid""",
        (run_id,),
    ):
        result = json.loads(s["result"]) if s["result"] else None
        samples.append({
            "name": s["sample_name"],
            "text_sha256": s["text_sha256"],
            "gold": json.loads(s["gold"]),
            "prediction": to_prediction(result) if result else None,
            "probabilities": to_probabilities(result) if result else None,
            "chars": result.get("_coverage", {}).get("total_chars") if result else None,
            "cached": bool(s["cached"]),
            "error": s["error"],
            # Of the stored answer: a cached sample cost this when first classified.
            "calls": s["calls"],
            "cost_usd": s["cost_usd"],
            "latency_ms": s["latency_ms"],
        })
    return {**_run(row), "samples": samples}
