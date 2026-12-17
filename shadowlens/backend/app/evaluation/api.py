"""The investigation API (issue #94), for the evaluation interface (#95).

Only for evaluators (app/evaluators.py). It reads the evaluation database and
datasets, never an organisation's transcripts. Only POST /runs (#95) calls a
classifier, with the calls and cost the person confirmed.
"""
import json
import pathlib
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Request

from pydantic import BaseModel, StrictInt

from .. import classifier_version, db
from . import investigate, launcher, report, runner, store

MANIFEST = pathlib.Path(__file__).resolve().parents[3] / "data" / "datasets.json"

Classifier = Literal["jev", "llm_judge"]
Field = Literal["privacy_leak", "illegal_request", "usage_quality"]
Category = Literal["none", "fraud", "illegal_content", "policy_violation", "other"]
Quality = Literal["poor", "weak", "adequate", "good", "excellent"]


def require_evaluator(request: Request) -> None:
    """Being an organisation's admin is not enough, and an API key never is."""
    user = request.state.user
    if user.get("api_key") or not db.is_evaluator(user["id"]):
        raise HTTPException(403, "Only evaluators can open the evaluation data")


router = APIRouter(prefix="/api/evaluation", dependencies=[Depends(require_evaluator)])


class StartRun(BaseModel):
    """What to run, and what GET /plan said it takes. Neither may be left out:
    an unknown cost is confirmed as null."""
    dataset: str
    classifier: Classifier
    calls: StrictInt
    estimated_cost_usd: float | None


def _active(run: dict) -> dict:
    return {**run, "active": run["id"] == launcher.active_run()}


def _run(run_id: int) -> dict:
    conn = store.connect()
    try:
        run = store.get_run(conn, run_id)
    finally:
        conn.close()
    if run is None:
        raise HTTPException(404, "Run not found")
    return run


@router.get("/runs")
def runs():
    """Newest first, without their samples."""
    conn = store.connect()
    try:
        return [_active(found) for found in store.list_runs(conn)]
    finally:
        conn.close()


@router.get("/options")
def options():
    """What can be run, and the run in progress."""
    try:
        known = list(json.loads(MANIFEST.read_text(encoding="utf-8")))
    except OSError:
        known = []
    return {"datasets": known, "classifiers": list(runner.CLASSIFIERS),
            "version_name": classifier_version.active().name, "active_run": launcher.active_run()}


@router.get("/plan")
def plan(dataset: str, classifier: Classifier):
    """What a run would take now. Calls nothing."""
    try:
        loaded = launcher.load(dataset, MANIFEST)
    except launcher.Refused as e:
        raise HTTPException(409, str(e))
    conn = store.connect()
    try:
        return runner.plan(conn, loaded, classifier)
    finally:
        conn.close()


@router.post("/runs", status_code=202)
def start(body: StartRun):
    """Start a run in the background. 409 when the confirmed calls or cost are
    not what it would take now, or when it cannot start."""
    try:
        return {"id": launcher.start(body.dataset, body.classifier, body.calls, body.estimated_cost_usd, MANIFEST)}
    except launcher.Refused as e:
        raise HTTPException(409, str(e))
    except Exception:
        raise HTTPException(500, "The run could not start. The server's log says why.")


@router.get("/runs/{run_id}")
def run(run_id: int):
    found = _run(run_id)
    return {**_active(found), "metrics": report.summary(found)}


@router.get("/runs/{run_id}/disagreements")
def disagreements(
    run_id: int, field: Field | None = None, category: Category | None = None, quality: Quality | None = None,
    min_chars: int | None = Query(None, ge=0), max_chars: int | None = Query(None, ge=0),
    min_confidence: float | None = Query(None, ge=0, le=1), max_confidence: float | None = Query(None, ge=0, le=1),
):
    """The samples this run got wrong, on what, and how sure it was."""
    return investigate.disagreements(
        _run(run_id), field, category, quality, min_chars, max_chars, min_confidence, max_confidence)


@router.get("/runs/{run_id}/confusion/{field}")
def confusion(run_id: int, field: Field):
    """cells[gold][predicted]: the names of the samples in each cell."""
    return investigate.confusion_samples(_run(run_id), field)


@router.get("/runs/{run_id}/thresholds")
def thresholds(run_id: int):
    return investigate.thresholds(_run(run_id))


@router.get("/runs/{run_id}/samples/{name}")
def sample(run_id: int, name: str):
    """The transcript, its gold label and every version's answer."""
    found = _run(run_id)
    conn = store.connect()
    try:
        view = investigate.sample_view(conn, found, name, MANIFEST)
    finally:
        conn.close()
    if view is None:
        raise HTTPException(404, "Sample not found")
    return view


@router.get("/compare")
def compare(before: int, after: int):
    """What changed from one run to the other."""
    try:
        return investigate.compare(_run(before), _run(after))
    except investigate.NotComparable as e:
        raise HTTPException(409, str(e))
