"""Issue #94: the investigation API, and who may use it."""
import pytest
from fastapi.testclient import TestClient

from app import access, db as db_module, evaluators
from app.main import app
from test_evaluation_investigate import stored  # noqa: F401
from test_org_retention import world  # noqa: F401

pytestmark = pytest.mark.real_auth

ROUTES = [path for (method, path), needs in access.ROUTE_PERMISSIONS.items()
          if needs == access.EVALUATOR and method == "GET"]   # POST: test_evaluation_start.py


@pytest.fixture
def api(world, stored, tmp_path, monkeypatch):  # noqa: F811
    """Two stored runs; the admin of Acme is also an evaluator."""
    monkeypatch.setenv("SHADOWLENS_EVALUATION_DB_PATH", str(tmp_path / "evaluation.db"))
    monkeypatch.setattr("app.evaluation.api.MANIFEST", stored["manifest"])
    assert db_module.set_evaluator("admin@acme.test", True)
    return {**world, **stored, "get": lambda path: world["admin"].get("/api/evaluation" + path)}


def test_only_evaluators_get_in(api):
    assert len(ROUTES) == 9
    created = api["admin"].post(f"/api/organisations/{api['acme']}/api-keys",
                                json={"name": "k", "scopes": ["transcripts:read", "transcripts:write"]}).json()
    keyed = TestClient(app, headers={"Authorization": f"Bearer {created['key']}"})   # an evaluator's own key
    for route in ROUTES:
        url = route.format(run_id=api["ids"][0], name="long.txt", field="privacy_leak") + "?before=1&after=2&dataset=tiny-v1&classifier=jev"
        assert api["admin"].get(url).status_code == 200, url
        for client, status in ((api["manager"], 403), (api["globex_admin"], 403), (keyed, 403), (TestClient(app), 401)):
            assert client.get(url).status_code == status, url
    db_module.set_evaluator("admin@acme.test", False)
    assert api["get"]("/runs").status_code == 403


def test_the_role_is_given_on_the_command_line(world, capsys):  # noqa: F811
    assert evaluators.main(["--add", "ADMIN@acme.test"]) == 0
    assert evaluators.main(["--list"]) == 0
    assert "admin@acme.test" in capsys.readouterr().out
    assert evaluators.main(["--add", "nobody@acme.test"]) == 2
    assert evaluators.main(["--remove", "admin@acme.test"]) == 0
    assert db_module.list_evaluators() == []


def test_runs_and_one_run_with_its_metrics(api):
    runs = api["get"]("/runs").json()
    assert [(r["id"], r["classifier"]) for r in runs] == [(2, "llm_judge"), (1, "jev")]
    run = api["get"]("/runs/1").json()
    assert run["metrics"]["privacy_leak"]["recall"] == 1.0
    assert {s["name"] for s in run["samples"]} == {"long.txt", "short.txt"}


def test_every_investigation(api):
    found = api["get"]("/runs/1/disagreements").json()
    assert [(s["name"], s["wrong"][0]["field"]) for s in found] == [("short.txt", "usage_quality")]
    assert api["get"]("/runs/1/disagreements?field=privacy_leak").json() == []
    assert api["get"]("/runs/1/disagreements?quality=weak&max_chars=20").json() == found
    assert api["get"]("/runs/1/confusion/usage_quality").json()["weak"]["good"] == ["short.txt"]
    assert [r["threshold"] for r in api["get"]("/runs/1/thresholds").json() if r["in_use"]] == [0.6]
    assert api["get"]("/compare?before=1&after=2").json()["changes"] == []
    sample = api["get"]("/runs/1/samples/long.txt").json()
    assert sample["text"] == api["text"] and len(sample["answers"]) == 2


def test_errors(api):
    for path, status in (("/runs/99", 404), ("/runs/99/disagreements", 404), ("/runs/1/samples/nope.txt", 404),
                         ("/compare?before=1&after=99", 404), ("/runs/1/confusion/nope", 422),
                         ("/runs/1/disagreements?category=nope", 422), ("/runs/1/disagreements?quality=nope", 422),
                         ("/runs/1/disagreements?min_confidence=2", 422), ("/compare?before=1", 422)):
        assert api["get"](path).status_code == status, path
    api["conn"].execute("UPDATE runs SET dataset_sha256 = 'other' WHERE id = 2")
    api["conn"].commit()
    assert api["get"]("/compare?before=1&after=2").status_code == 409
