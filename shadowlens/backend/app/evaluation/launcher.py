"""Starting a run from the interface (issue #95): in the background, one at a
time, and only with the calls and cost that were confirmed."""
import logging
import pathlib
import queue
import threading

from .. import classify
from . import datasets, runner, store

logger = logging.getLogger("uvicorn.error")

_lock = threading.Lock()      # held while a run is being done
_active: int | None = None


class Refused(Exception):
    """The run did not start; nothing was called."""


def active_run() -> int | None:
    """The run this backend is doing now. One started from a terminal is not known here."""
    return _active


def load(dataset_id: str, manifest: pathlib.Path) -> datasets.Dataset:
    try:
        return datasets.load(dataset_id, manifest)
    except datasets.DatasetError as e:
        logger.warning("Evaluation dataset %s: %s", dataset_id, e)   # names the files; the browser does not need them
        raise Refused("This dataset is not complete on the server, or it changed. The server's log says what is wrong.")


def start(dataset_id: str, classifier: str, calls: int, cost: float | None, manifest: pathlib.Path) -> int:
    """The new run's id, once it has started. `calls` and `cost` are what the
    person confirmed: they must still be what the run will take."""
    if not _lock.acquire(blocking=False):
        raise Refused("A run is already in progress. Wait for it to finish.")
    started: queue.Queue = queue.Queue()
    try:
        dataset = load(dataset_id, manifest)
        conn = store.connect()
        try:
            plan = runner.plan(conn, dataset, classifier)
        finally:
            conn.close()
        if (plan["calls"], plan["estimated_cost_usd"]) != (calls, cost):
            raise Refused("The expected calls or cost changed. Check them again before starting.")
        if calls and not classify.OPENROUTER_API_KEY:
            raise Refused("The server has no OpenRouter key, so it cannot make new calls.")
        # daemon: stopping the backend stops the run. Answers already received are stored.
        threading.Thread(target=_work, args=(dataset, classifier, started), daemon=True).start()
    except BaseException:
        _lock.release()
        raise
    first = started.get()
    if isinstance(first, Exception):
        raise first
    return first


def _work(dataset: datasets.Dataset, classifier: str, started: queue.Queue) -> None:
    global _active

    def on_start(run_id: int) -> None:
        global _active
        _active = run_id
        started.put(run_id)

    failure: Exception | None = None
    try:
        conn = store.connect()
        try:
            runner.execute(conn, dataset, classifier, on_start=on_start)
        finally:
            conn.close()
    except Exception as e:
        logger.exception("Evaluation run failed")
        failure = e
    finally:
        _active = None
        _lock.release()
        if failure:
            started.put(failure)   # only read when the run never started
