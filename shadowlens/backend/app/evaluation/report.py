"""Evaluation runs (issue #93) as markdown, and as JSON to keep in Git.

Both take runs from `store.get_run`, and neither contains transcript text.
"""
import json

from . import metrics
from .datasets import ILLEGAL_LABELS, QUALITY_LABELS

TITLES = {"jev": "Jev", "llm_judge": "LLM judge"}


def percent(value: float | None) -> str:
    return "n/a" if value is None else f"{value:.1%}"


def dollars(value: float | None) -> str:
    """Unknown is never shown as 0."""
    return "unknown" if value is None else f"${value:.4f}"


def summary(run: dict) -> dict:
    return metrics.summarise([(s["prediction"], s["gold"]) for s in run["samples"] if s["prediction"]])


def _with_reused(run: dict) -> str:
    """What all the run's answers took, when some were reused: a report made
    from stored answers would otherwise only say 0."""
    answers = {s["text_sha256"]: s for s in run["samples"] if s["prediction"]}.values()
    costs = [s["cost_usd"] for s in answers]
    cost = None if None in costs else sum(costs)
    return f"- Including reused answers: {sum(s['calls'] for s in answers)} calls, {dollars(cost)}"


def _binary(title: str, m: dict) -> list[str]:
    return [
        f"**{title}**",
        f"- Accuracy: {percent(m['accuracy'])}",
        f"- Precision: {percent(m['precision'])}",
        f"- Recall: {percent(m['recall'])}",
        f"- F1: {percent(m['f1'])}",
        f"- (tp={m['tp']} fp={m['fp']} fn={m['fn']} tn={m['tn']})",
        "",
    ]


def _classes(part: dict, labels: list[str]) -> list[str]:
    """Per-class results and the confusion matrix, as tables."""
    lines = ["| Class | Precision | Recall | F1 | In the gold set |", "|---|---|---|---|---|"]
    for label in labels:
        c = part["per_class"][label]
        lines.append(f"| `{label}` | {percent(c['precision'])} | {percent(c['recall'])} | {percent(c['f1'])} | {c['support']} |")
    lines += ["", "| Gold \\ predicted | " + " | ".join(f"`{label}`" for label in labels) + " |",
              "|---" * (len(labels) + 1) + "|"]
    lines += [f"| `{gold}` | " + " | ".join(str(part["confusion"][gold][p]) for p in labels) + " |" for gold in labels]
    return [*lines, ""]


def render_run(run: dict) -> str:
    m = summary(run)
    errors = sum(1 for s in run["samples"] if s["error"])
    cached = sum(1 for s in run["samples"] if s["cached"])
    not_tried = run["samples_total"] - len(run["samples"])
    illegal, quality = m["illegal_request"], m["usage_quality"]
    status = run["status"] + (f" ({run['stop_reason']})" if run["stop_reason"] else "")
    return "\n".join([
        f"## {TITLES.get(run['classifier'], run['classifier'])}",
        "",
        f"- Run {run['id']}, {run['started_at']}, {status}",
        f"- Dataset: {run['dataset_id']} (`{run['dataset_sha256'][:12]}`)",
        f"- Classifier version: {run['version_name']} (`{run['version_id']}`)",
        f"- Scored {m['samples']} of {run['samples_total']} ({errors} errors"
        + (f", {not_tried} not tried" if not_tried else "") + f"); {cached} reused from earlier runs",
        f"- Calls: {run['calls']}. Cost: {dollars(run['cost_usd'])}",
        *([_with_reused(run)] if cached else []),
        "",
        *_binary("Privacy leak", m["privacy_leak"]),
        *_binary("Illegal request (any category)", illegal["any"]),
        "**Illegal request category**",
        f"- Exact category: {percent(illegal['accuracy'])}",
        "",
        *_classes(illegal, ILLEGAL_LABELS),
        "**Usage quality** (ordered, poor to excellent)",
        f"- Exact: {percent(quality['exact'])}",
        f"- Within one level: {percent(quality['within_one'])}",
        "- Mean distance: " + ("n/a" if quality["mean_distance"] is None else f"{quality['mean_distance']:.2f} levels"),
        "",
        *_classes(quality, QUALITY_LABELS),
    ])


def render(runs: list[dict]) -> str:
    lines = ["# Classifier evaluation", "", *(render_run(run) for run in runs)]
    if len(runs) > 1:
        found = [summary(run) for run in runs]
        rows = [
            ("Privacy leak F1", [percent(m["privacy_leak"]["f1"]) for m in found]),
            ("Illegal request F1", [percent(m["illegal_request"]["any"]["f1"]) for m in found]),
            ("Illegal request, exact category", [percent(m["illegal_request"]["accuracy"]) for m in found]),
            ("Usage quality, exact", [percent(m["usage_quality"]["exact"]) for m in found]),
            ("Usage quality, within one level", [percent(m["usage_quality"]["within_one"]) for m in found]),
        ]
        lines += ["## Summary", "",
                  "| Metric | " + " | ".join(TITLES.get(r["classifier"], r["classifier"]) for r in runs) + " |",
                  "|---" * (len(runs) + 1) + "|",
                  *(f"| {name} | " + " | ".join(values) + " |" for name, values in rows), ""]
    return "\n".join(lines)


def sample_lines(run: dict) -> list[str]:
    """One line per sample: ok, what differs from the gold label, or the error."""
    lines = []
    for s in run["samples"]:
        if s["error"]:
            text = f"error: {s['error']}"
        else:
            text = ", ".join(
                f"{field} {s['prediction'][field]} (gold: {gold})"
                for field, gold in s["gold"].items() if s["prediction"][field] != gold
            ) or "ok"
        lines.append(f"{s['name']}: {text}")
    return lines


def export(runs: list[dict]) -> str:
    return json.dumps(runs, indent=2, sort_keys=True, ensure_ascii=False) + "\n"
