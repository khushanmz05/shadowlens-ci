"""
Evaluate the classifiers on a labelled dataset (issue #93, docs/evaluation.md).

Answers are stored in backend/evaluation.db and reused: running the same
classifier version on the same dataset again makes no API calls.

Usage, from shadowlens/:
    python scripts/evaluate_classifiers.py --dry-run           # calls and cost, without running
    python scripts/evaluate_classifiers.py                     # both classifiers on gold-v1
    python scripts/evaluate_classifiers.py --classifier jev
    python scripts/evaluate_classifiers.py --report report.md --export runs.json
    python scripts/evaluate_classifiers.py --list
    python scripts/evaluate_classifiers.py --show 3

Exit code: 0 finished, 1 a run stopped early, 2 it could not start.
"""
import argparse
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from dotenv import load_dotenv

load_dotenv(ROOT / "backend" / ".env")   # before app.classify, which reads the key on import

from app import classify
from app.classifier_version import VersionError
from app.evaluation import datasets, report, runner, store

MANIFEST = ROOT / "data" / "datasets.json"


def say(text: str, file=None) -> None:
    """Plain ASCII, which every Windows console can print."""
    print(text.encode("ascii", "backslashreplace").decode("ascii"), file=file, flush=True)


def fail(message: object) -> int:
    say(f"Error: {message}", file=sys.stderr)
    return 2


def arguments(argv: list[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Evaluate the classifiers on a labelled dataset.")
    parser.add_argument("--dataset", default="gold-v1", help="an id from data/datasets.json (default: gold-v1)")
    parser.add_argument("--classifier", choices=list(runner.CLASSIFIERS), help="only this one (default: all)")
    parser.add_argument("--report", metavar="PATH", help="also write a markdown report")
    parser.add_argument("--export", metavar="PATH", help="also write the runs as JSON, without transcript text")
    what = parser.add_mutually_exclusive_group()
    what.add_argument("--dry-run", action="store_true", help="show the calls and cost, and run nothing")
    what.add_argument("--list", action="store_true", help="list the stored runs")
    what.add_argument("--show", metavar="RUN_ID", type=int, help="show a stored run and its samples")
    return parser.parse_args(argv)


def write(runs: list[dict], args: argparse.Namespace) -> None:
    for path, text in ((args.report, report.render), (args.export, report.export)):
        if path:
            pathlib.Path(path).write_text(text(runs), encoding="utf-8", newline="\n")
            say(f"Written: {path}")


def list_runs(conn) -> int:
    say("id | started | dataset | classifier | version | status | calls | cost")
    for r in store.list_runs(conn):
        say(" | ".join(str(v) for v in (
            r["id"], r["started_at"], r["dataset_id"], r["classifier"], f"{r['version_name']} ({r['version_id']})",
            r["status"], r["calls"], report.dollars(r["cost_usd"]))))
    return 0


def show(run: dict) -> None:
    say(report.render_run(run))
    say("\n".join(report.sample_lines(run)) + "\n")


def evaluate(conn, args: argparse.Namespace) -> int:
    dataset = datasets.load(args.dataset, MANIFEST)
    names = [args.classifier] if args.classifier else list(runner.CLASSIFIERS)
    calls = 0
    for name in names:
        plan = runner.plan(conn, dataset, name)
        calls += plan["calls"]
        say(f"{name}: {plan['samples']} samples, {plan['cached']} already answered, {plan['calls']} calls to make, "
            f"estimated cost {report.dollars(plan['estimated_cost_usd'])}")
    if args.dry_run:
        return 0
    if calls and not classify.OPENROUTER_API_KEY:
        return fail("OPENROUTER_API_KEY is not set (backend/.env)")

    runs = []
    for name in names:
        done = 0

        def progress(sample: datasets.Sample) -> None:
            nonlocal done
            done += 1
            say(f"{name} {done}/{len(dataset.samples)} {sample.name}", file=sys.stderr)

        runs.append(store.get_run(conn, runner.execute(conn, dataset, name, on_sample=progress)))
        show(runs[-1])
    write(runs, args)
    return 0 if all(run["status"] == "finished" for run in runs) else 1


def main(argv: list[str] | None = None) -> int:
    args = arguments(argv)
    for path in (args.report, args.export):
        # Checked first: finding out after a paid run would be too late.
        if path and not pathlib.Path(path).resolve().parent.is_dir():
            return fail(f"The folder of {path} does not exist")
    conn = store.connect()
    try:
        if args.list:
            return list_runs(conn)
        if args.show is not None:
            run = store.get_run(conn, args.show)
            if run is None:
                return fail(f"No run {args.show} (see --list)")
            show(run)
            write([run], args)
            return 0
        return evaluate(conn, args)
    except (datasets.DatasetError, VersionError) as e:
        return fail(e)
    except KeyboardInterrupt:
        say("Interrupted. Answers already received are kept: run again to continue.", file=sys.stderr)
        return 1
    finally:
        conn.close()


if __name__ == "__main__":
    sys.exit(main())
