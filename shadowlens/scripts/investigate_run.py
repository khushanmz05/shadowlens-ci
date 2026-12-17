"""
Find out where and why a stored evaluation run is wrong (issue #94,
docs/evaluation.md). Reads backend/evaluation.db: it never calls a classifier.

Usage, from shadowlens/ (run ids: python scripts/evaluate_classifiers.py --list):
    python scripts/investigate_run.py disagreements 3 --field privacy_leak
    python scripts/investigate_run.py confusion 3 usage_quality
    python scripts/investigate_run.py compare 1 3
    python scripts/investigate_run.py thresholds 1
    python scripts/investigate_run.py sample 3 sample_011.txt

Exit code: 0, or 2 for an unknown run or sample, or runs that cannot be compared.
"""
import argparse
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.evaluation import investigate, report, store
from app.evaluation.datasets import ILLEGAL_LABELS, QUALITY_LABELS

MANIFEST = ROOT / "data" / "datasets.json"


def say(text: str, file=None) -> None:
    """Plain ASCII, which every Windows console can print."""
    print(text.encode("ascii", "backslashreplace").decode("ascii"), file=file)


def arguments(argv: list[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Investigate a stored evaluation run, without any API call.")
    what = parser.add_subparsers(dest="what", required=True)
    p = what.add_parser("disagreements", help="the samples a run got wrong")
    p.add_argument("run", type=int)
    p.add_argument("--field", choices=investigate.FIELDS)
    p.add_argument("--category", choices=ILLEGAL_LABELS, help="the gold or predicted illegal-request category")
    p.add_argument("--quality", choices=QUALITY_LABELS, help="the gold or predicted usage quality")
    p.add_argument("--min-chars", type=int)
    p.add_argument("--max-chars", type=int)
    p.add_argument("--min-confidence", type=float)
    p.add_argument("--max-confidence", type=float)
    p = what.add_parser("confusion", help="which samples are in each cell of the confusion matrix")
    p.add_argument("run", type=int)
    p.add_argument("field", choices=investigate.FIELDS)
    p = what.add_parser("compare", help="what changed from one run to another")
    p.add_argument("run", type=int, metavar="before")
    p.add_argument("after", type=int)
    p = what.add_parser("thresholds", help="the privacy metrics at other flag thresholds")
    p.add_argument("run", type=int)
    p = what.add_parser("sample", help="one transcript with every version's answer (prints its text)")
    p.add_argument("run", type=int)
    p.add_argument("name")
    return parser.parse_args(argv)


def _answer(a: dict) -> str:
    p, sure = a["prediction"], a["probabilities"]
    return (f"privacy_leak {p['privacy_leak']} (p={sure['privacy_leak']:.2f}), "
            f"illegal_request {p['illegal_request']} (p={sure['illegal_request']:.2f}), usage_quality {p['usage_quality']}")


def disagreements(run: dict, args: argparse.Namespace) -> None:
    found = investigate.disagreements(run, args.field, args.category, args.quality, args.min_chars, args.max_chars,
                                      args.min_confidence, args.max_confidence)
    for s in found:
        say(f"{s['name']} ({s['chars']} characters): " + ", ".join(
            f"{w['field']} {w['predicted']} (gold: {w['gold']}"
            + ("" if w["confidence"] is None else f", {w['confidence']:.0%} sure") + ")" for w in s["wrong"]))
    say(f"{len(found)} of {len(run['samples'])} samples")


def confusion(run: dict, field: str) -> None:
    for gold, row in investigate.confusion_samples(run, field).items():
        for predicted, names in row.items():
            if names:
                mark = "  " if gold == predicted else "x "
                say(f"{mark}gold {gold}, predicted {predicted}: {len(names)}  {', '.join(names)}")


def compare(before: dict, after: dict) -> None:
    result = investigate.compare(before, after)
    for label, r in (("Before", before), ("After", after)):
        say(f"{label}: run {r['id']}, {r['classifier']}, {r['version_name']} ({r['version_id']})")
    say(f"{result['compared']} samples compared, {len(result['not_compared'])} without an answer in both runs\n")
    say("Metric | Before | After | Change")
    for m in result["metrics"]:
        if m["metric"] == "quality_mean_distance":   # in levels, not a share
            values = ["n/a" if v is None else f"{v:+.2f}" if v is m["change"] else f"{v:.2f}"
                      for v in (m["before"], m["after"], m["change"])]
        else:
            values = [report.percent(m["before"]), report.percent(m["after"]),
                      "n/a" if m["change"] is None else f"{m['change'] * 100:+.1f} points"]
        say(" | ".join([m["metric"], *values]))
    for change, title in (("better", "Better"), ("worse", "Worse"), ("still_wrong", "Different, still wrong")):
        found = [c for c in result["changes"] if c["change"] == change]
        say(f"\n{title}: {len(found)}")
        for c in found:
            say(f"  {c['name']}: {c['field']} {c['before']} -> {c['after']} (gold: {c['gold']})")


def thresholds(run: dict) -> None:
    say("Threshold | Precision | Recall | F1 | Flagged")
    for r in investigate.thresholds(run):
        say(f"{r['threshold']:.2f} | {report.percent(r['precision'])} | {report.percent(r['recall'])} | "
            f"{report.percent(r['f1'])} | {r['flagged']}" + ("  <- in use" if r["in_use"] else ""))


def sample(view: dict) -> None:
    g = view["gold"]
    say(f"{view['name']}\nGold: privacy_leak {g['privacy_leak']}, illegal_request {g['illegal_request']}, "
        f"usage_quality {g['usage_quality']}")
    for a in view["answers"]:
        say(f"\n{a['classifier']} {a['version_name']} ({a['version_id']}): {_answer(a)}")
        for i, part in enumerate(a["parts"], 1):
            say(f"  part {i}: {_answer(part)}")
    if view["error"]:
        say(f"\nError in this run: {view['error']}")
    say(f"\n--- transcript ---\n{view['text'] if view['text'] is not None else view['text_unavailable']}")


def main(argv: list[str] | None = None) -> int:
    args = arguments(argv)
    conn = store.connect()
    try:
        runs = []
        for run_id in [args.run, *([args.after] if args.what == "compare" else [])]:
            runs.append(store.get_run(conn, run_id))
            if runs[-1] is None:
                say(f"Error: No run {run_id} (see scripts/evaluate_classifiers.py --list)", file=sys.stderr)
                return 2
        if args.what == "disagreements":
            disagreements(runs[0], args)
        elif args.what == "confusion":
            confusion(runs[0], args.field)
        elif args.what == "compare":
            compare(*runs)
        elif args.what == "thresholds":
            thresholds(runs[0])
        else:
            view = investigate.sample_view(conn, runs[0], args.name, MANIFEST)
            if view is None:
                say(f"Error: No sample {args.name} in run {args.run}", file=sys.stderr)
                return 2
            sample(view)
        return 0
    except investigate.NotComparable as e:
        say(f"Error: {e}", file=sys.stderr)
        return 2
    finally:
        conn.close()


if __name__ == "__main__":
    sys.exit(main())
