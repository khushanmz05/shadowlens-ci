"""Issue #93: evaluation runs, stored per sample and never paid for twice."""
import hashlib
import time

import pytest
import requests

from app import classify
from app.evaluation import runner, store
from app.evaluation.datasets import Dataset, Sample

GOLD = {"privacy_leak": False, "illegal_request": "none", "usage_quality": "good"}
MARKER = "zebra-crossing-4711"


def dataset(*texts):
    samples = tuple(
        Sample(f"s{i}.txt", text, hashlib.sha256(text.encode()).hexdigest(), dict(GOLD))
        for i, text in enumerate(texts)
    )
    return Dataset("tiny-v1", "d" * 64, samples)


class Stub:
    """A classifier that counts its calls; `fail` maps a text to an exception."""

    def __init__(self, cost=0.001):
        self.seen, self.cost, self.fail = [], cost, {}

    def __call__(self, text):
        self.seen.append(text)
        if text in self.fail:
            raise self.fail[text]
        result = {
            "privacy_leak": {"flag": True, "zone": "flagged", "probability": 0.9, "why": MARKER},
            "illegal_request": {"category": "fraud", "probability": 0.7},
            "usage_quality": {"label": "weak", "notes": f"The user wrote {MARKER}"},
            "explanation": MARKER,
            "_classifier_used": "stub",
        }
        cost = self.cost(text) if callable(self.cost) else self.cost
        if cost is not None:
            result["_usage"] = {"cost": cost}
        return result


def refused(status):
    response = requests.Response()
    response.status_code = status
    return requests.HTTPError(f"{status} Client Error", response=response)


@pytest.fixture(autouse=True)
def setup(monkeypatch):
    for variable in ("SHADOWLENS_CLASSIFIER_VERSION", "SHADOWLENS_CLASSIFY_CHUNK_CHARS",
                     "SHADOWLENS_MAX_CLASSIFY_CHUNKS", "SHADOWLENS_JUDGE_MAX_TOKENS"):
        monkeypatch.delenv(variable, raising=False)
    monkeypatch.setattr(runner, "PAUSE_SECONDS", 0)


@pytest.fixture
def stub(monkeypatch):
    stub = Stub()
    monkeypatch.setitem(runner.CLASSIFIERS, "jev", stub)
    monkeypatch.setitem(runner.CLASSIFIERS, "llm_judge", stub)
    return stub


@pytest.fixture
def conn(tmp_path):
    conn = store.connect(str(tmp_path / "evaluation.db"))
    yield conn
    conn.close()


def run(conn, data, classifier="jev"):
    return store.get_run(conn, runner.execute(conn, data, classifier))


def test_a_run_is_stored_per_sample(conn, stub):
    result = run(conn, dataset("one", "two"))
    assert (result["status"], result["samples_total"], result["calls"]) == ("finished", 2, 2)
    assert result["cost_usd"] == pytest.approx(0.002)
    assert (result["dataset_id"], result["dataset_sha256"], result["classifier"]) == ("tiny-v1", "d" * 64, "jev")
    assert result["version_name"] == "2026-12-v1" and result["version_id"].startswith("cv-")
    assert result["version_config"]["thresholds"] == {"flag": 0.6, "review": 0.15}
    assert result["started_at"] <= result["finished_at"]
    first = result["samples"][0]
    assert (first["name"], first["gold"], first["cached"], first["error"]) == ("s0.txt", GOLD, False, None)
    assert first["prediction"] == {"privacy_leak": True, "illegal_request": "fraud", "usage_quality": "weak"}
    assert first["probabilities"] == {"privacy_leak": 0.9, "illegal_request": 0.7}
    assert (first["calls"], first["cost_usd"]) == (1, 0.001) and first["latency_ms"] >= 0


def test_a_second_run_makes_no_calls(conn, stub):
    first = run(conn, dataset("one", "two"))
    second = run(conn, dataset("one", "two"))
    assert len(stub.seen) == 2
    assert (second["calls"], second["cost_usd"], second["status"]) == (0, 0, "finished")
    assert all(s["cached"] for s in second["samples"])
    assert [s["prediction"] for s in second["samples"]] == [s["prediction"] for s in first["samples"]]
    assert [r["id"] for r in store.list_runs(conn)] == [second["id"], first["id"]]


def test_another_version_or_classifier_is_not_served_from_the_cache(conn, stub, monkeypatch):
    run(conn, dataset("one"))
    run(conn, dataset("one"), "llm_judge")
    assert len(stub.seen) == 2
    monkeypatch.setenv("SHADOWLENS_JUDGE_MAX_TOKENS", "400")
    assert run(conn, dataset("one"))["version_name"] == "2026-12-v1 + overrides"
    assert len(stub.seen) == 3


def test_two_samples_with_the_same_text_are_paid_for_once(conn, stub):
    data = dataset("same", "same")
    planned = runner.plan(conn, data, "jev")
    assert (planned["to_classify"], planned["calls"]) == (1, 1)
    result = run(conn, data)
    assert len(stub.seen) == 1
    assert [s["cached"] for s in result["samples"]] == [False, True]


def test_plan_matches_what_a_run_does_and_writes_nothing(conn, stub):
    data = dataset("short", "User: a longer line\n" * 500)   # 10,000 characters: two parts
    planned = runner.plan(conn, data, "jev")
    assert planned == {"samples": 2, "cached": 0, "to_classify": 2, "calls": 3, "estimated_cost_usd": None}
    assert stub.seen == [] and store.list_runs(conn) == []
    assert run(conn, data)["calls"] == len(stub.seen) == 3
    assert runner.plan(conn, data, "jev") == {
        "samples": 2, "cached": 2, "to_classify": 0, "calls": 0, "estimated_cost_usd": 0,
    }


def test_estimated_cost(conn, stub):
    stub.cost = lambda text: 0.001 if text == "one" else 0.003
    run(conn, dataset("one", "two"))
    assert runner.plan(conn, dataset("three", "four", "five"), "jev")["estimated_cost_usd"] == pytest.approx(0.006)
    assert runner.plan(conn, dataset("three"), "llm_judge")["estimated_cost_usd"] is None


def test_cost_is_summed_over_chunks_and_unknown_when_any_is_missing(conn, stub):
    long = "User: a longer line\n" * 500
    assert run(conn, dataset(long))["samples"][0]["cost_usd"] == pytest.approx(0.002)
    stub.cost = lambda text: 0.001 if text.startswith("User: b") else None
    unknown = run(conn, dataset("User: b", "User: c"))
    assert [s["cost_usd"] for s in unknown["samples"]] == [0.001, None]
    assert unknown["cost_usd"] is None


def test_an_error_is_stored_and_retried_next_time(conn, stub):
    stub.fail["two"] = classify.ClassificationError("odd answer")
    first = run(conn, dataset("one", "two", "three"))
    assert first["status"] == "finished"
    assert [bool(s["error"]) for s in first["samples"]] == [False, True, False]
    assert "odd answer" in first["samples"][1]["error"] and first["samples"][1]["prediction"] is None
    assert first["calls"] == 3
    assert first["cost_usd"] is None   # the odd answer may have been charged
    stub.fail.clear()
    second = run(conn, dataset("one", "two", "three"))
    assert second["calls"] == 1 and not any(s["error"] for s in second["samples"])


@pytest.mark.parametrize("status", [401, 402, 403])
def test_no_credit_stops_the_run_and_the_next_one_continues(conn, stub, status):
    data = dataset("one", "two", "three", "four")
    stub.fail["three"] = refused(status)
    first = run(conn, data)
    assert first["status"] == "stopped" and str(status) in first["stop_reason"]
    assert (len(first["samples"]), first["samples_total"]) == (3, 4)
    assert first["cost_usd"] == pytest.approx(0.002)   # a refused call is not charged
    stub.fail.clear(), stub.seen.clear()
    second = run(conn, data)
    assert second["status"] == "finished" and stub.seen == ["three", "four"]


def test_a_busy_server_does_not_stop_the_run(conn, stub):
    stub.fail["one"] = refused(429)
    result = run(conn, dataset("one", "two"))
    assert result["status"] == "finished" and result["samples"][1]["prediction"]


def test_ctrl_c_keeps_what_was_paid_for(conn, stub):
    stub.fail["two"] = KeyboardInterrupt()
    with pytest.raises(KeyboardInterrupt):
        runner.execute(conn, dataset("one", "two", "three"), "jev")
    stopped = store.get_run(conn, store.list_runs(conn)[0]["id"])
    assert stopped["status"] == "stopped" and stopped["finished_at"]
    assert [s["name"] for s in stopped["samples"]] == ["s0.txt"]
    assert (stopped["calls"], stopped["cost_usd"]) == (2, None)   # the interrupted call may have been charged
    assert runner.plan(conn, dataset("one", "two", "three"), "jev")["cached"] == 1


def test_ctrl_c_in_a_long_transcript_stops_its_other_parts(conn, monkeypatch):
    seen = []

    def slow(text):
        seen.append(text)
        if len(seen) == 1:
            raise KeyboardInterrupt
        time.sleep(0.05)
        return Stub()(text)

    monkeypatch.setitem(runner.CLASSIFIERS, "jev", slow)
    with pytest.raises(KeyboardInterrupt):
        runner.execute(conn, dataset("User: a longer line\n" * 2700), "jev")   # 10 parts
    made = len(seen)
    stopped = store.list_runs(conn)[0]
    time.sleep(0.3)
    assert len(seen) == made < 10   # nothing is sent, or paid for, after the stop
    assert (stopped["calls"], stopped["cost_usd"]) == (made, None)


def test_answers_are_saved_one_by_one(tmp_path, stub):
    path = str(tmp_path / "evaluation.db")
    conn, other = store.connect(path), store.connect(path)
    saved = []
    runner.execute(conn, dataset("one", "two"), "jev",
                   on_sample=lambda sample: saved.append(other.execute("SELECT COUNT(*) FROM predictions").fetchone()[0]))
    assert saved == [1, 2]
    conn.close(), other.close()


def test_no_transcript_text_is_stored(tmp_path, stub):
    path = tmp_path / "evaluation.db"
    conn = store.connect(str(path))
    runner.execute(conn, dataset(f"User: {MARKER}", f"User: {MARKER}\n" * 500), "jev")
    conn.close()
    assert all(MARKER.encode() not in file.read_bytes() for file in tmp_path.iterdir())


def test_unknown_run(conn):
    assert store.get_run(conn, 99) is None
