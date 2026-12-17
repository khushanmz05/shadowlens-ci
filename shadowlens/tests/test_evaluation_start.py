"""Issue #95: starting a run from the interface, only with its cost confirmed."""
import threading
import time

import pytest

from app import classify
from app.evaluation import launcher, runner, store
from test_evaluation_api import api  # noqa: F401
from test_evaluation_investigate import answer, stored  # noqa: F401
from test_org_retention import world  # noqa: F401

pytestmark = pytest.mark.real_auth


@pytest.fixture
def start(api, monkeypatch):  # noqa: F811
    """POST /runs, with nothing stored yet for a new version of the labels."""
    monkeypatch.setattr(classify, "OPENROUTER_API_KEY", "test-key")
    api["conn"].execute("DELETE FROM run_samples")
    api["conn"].execute("DELETE FROM predictions")
    api["conn"].commit()

    def post(client="admin", **body):
        plan = {"dataset": "tiny-v1", "classifier": "jev", "calls": 3, "estimated_cost_usd": None, **body}
        return api[client].post("/api/evaluation/runs", json=plan)
    yield post
    wait()


def wait():
    for _ in range(200):
        if launcher.active_run() is None:
            return
        time.sleep(0.02)
    raise AssertionError("the run did not end")


def runs(api):  # noqa: F811
    return len(store.list_runs(api["conn"]))


def test_options_list_what_can_be_run(api):  # noqa: F811
    assert api["get"]("/options").json() == {
        "datasets": ["tiny-v1"], "classifiers": ["jev", "llm_judge"], "version_name": "2026-12-v1", "active_run": None}
    api["manifest"].unlink()
    assert api["get"]("/options").json()["datasets"] == []


def test_the_plan_says_the_calls_and_the_cost(api, start):  # noqa: F811
    plan = api["get"]("/plan?dataset=tiny-v1&classifier=jev").json()
    assert (plan["samples"], plan["calls"], plan["estimated_cost_usd"]) == (2, 3, None)
    assert api["get"]("/plan?dataset=nope&classifier=jev").status_code == 409
    (api["folder"] / "short.txt").unlink()
    missing = api["get"]("/plan?dataset=tiny-v1&classifier=jev")
    assert missing.status_code == 409
    # The names and folders of this server are for the terminal, not the browser.
    assert str(api["folder"]) not in missing.text


def test_a_confirmed_run_starts_and_finishes(api, start):  # noqa: F811
    response = start()
    assert response.status_code == 202
    run_id = response.json()["id"]
    wait()
    run = api["get"](f"/runs/{run_id}").json()
    assert (run["status"], run["calls"], len(run["samples"]), run["active"]) == ("finished", 3, 2, False)
    again = api["get"]("/plan?dataset=tiny-v1&classifier=jev").json()
    assert (again["calls"], again["estimated_cost_usd"]) == (0, 0)
    assert start(calls=0, estimated_cost_usd=0).status_code == 202   # stored answers: free


@pytest.mark.parametrize("wrong", [{"calls": 2}, {"estimated_cost_usd": 0.0}, {"estimated_cost_usd": 1.5}])
def test_nothing_starts_without_the_right_confirmation(api, start, wrong):  # noqa: F811
    before = runs(api)
    assert start(**wrong).status_code == 409
    assert runs(api) == before


def test_the_confirmation_cannot_be_left_out(api, start):  # noqa: F811
    before = runs(api)
    for missing in ("calls", "estimated_cost_usd"):
        body = {"dataset": "tiny-v1", "classifier": "jev", "calls": 3, "estimated_cost_usd": None}
        del body[missing]
        assert api["admin"].post("/api/evaluation/runs", json=body).status_code == 422
    assert runs(api) == before


def test_only_evaluators_can_start_one(api, start):  # noqa: F811
    before = runs(api)
    assert start("manager").status_code == 403 and start("globex_admin").status_code == 403
    assert runs(api) == before


def test_a_paid_run_needs_a_key(api, start, monkeypatch):  # noqa: F811
    monkeypatch.setattr(classify, "OPENROUTER_API_KEY", None)
    before = runs(api)
    assert start().status_code == 409
    assert runs(api) == before


def test_one_run_at_a_time(api, start, monkeypatch):  # noqa: F811
    go = threading.Event()
    monkeypatch.setitem(runner.CLASSIFIERS, "jev", lambda text: go.wait(5) and answer(text))
    try:
        first = start().json()["id"]
        assert api["get"]("/options").json()["active_run"] == first
        assert [r["active"] for r in api["get"]("/runs").json() if r["id"] == first] == [True]
        assert start().status_code == 409
    finally:
        go.set()
    wait()
    assert start(calls=0, estimated_cost_usd=0).status_code == 202


def test_a_failed_start_does_not_block_the_next(api, start, monkeypatch):  # noqa: F811
    real = runner.execute

    def broken(*args, **kwargs):
        raise RuntimeError("disk full")
    monkeypatch.setattr(runner, "execute", broken)
    assert start().status_code == 500
    monkeypatch.setattr(runner, "execute", real)
    assert start().status_code == 202
