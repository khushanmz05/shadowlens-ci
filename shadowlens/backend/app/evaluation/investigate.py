"""Where and why a stored run is wrong (issue #94).

Everything here works on runs from `store.get_run`: nothing is classified and
nothing is paid for. A sample with an error has no answer, so it is never
counted as wrong.
"""
import hashlib
import json
import pathlib
import sqlite3

from .. import classify
from . import metrics, store
from .datasets import ILLEGAL_LABELS, QUALITY_LABELS

FIELDS = ("privacy_leak", "illegal_request", "usage_quality")
THRESHOLDS = (0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9)


class NotComparable(Exception):
    """The two runs did not measure the same thing."""


def _answered(run: dict) -> list[dict]:
    return [s for s in run["samples"] if s["prediction"]]


def _confidence(sample: dict, field: str, classifier: str) -> float | None:
    """How sure the classifier was of the answer it gave. Usage quality has none."""
    if field == "usage_quality":
        return None
    p = sample["probabilities"][field]
    predicted = sample["prediction"][field]
    # Jev's probability for "none" is how sure it is of "none". The judge's
    # prompt does not say, and it answers with the chance of a violation.
    of_the_hazard = predicted is False or (classifier == "llm_judge" and predicted == "none")
    return round(1 - p, 4) if of_the_hazard else p


def disagreements(
    run: dict, field: str | None = None, category: str | None = None, quality: str | None = None,
    min_chars: int | None = None, max_chars: int | None = None,
    min_confidence: float | None = None, max_confidence: float | None = None,
) -> list[dict]:
    """The samples whose answer differs from the gold label, and on what.

    `category` and `quality` match the gold label or the answer, on a sample
    wrong on that field. A confidence range looks at the wrong answers (only
    `field`'s when given), so it never matches usage quality.
    """
    found = []
    for s in _answered(run):
        wrong = [
            {"field": f, "gold": s["gold"][f], "predicted": s["prediction"][f], "confidence": _confidence(s, f, run["classifier"])}
            for f in FIELDS if s["prediction"][f] != s["gold"][f]
        ]
        relevant = [w for w in wrong if field in (None, w["field"])]

        def involves(name: str, label: str) -> bool:
            return any(w["field"] == name and label in (w["gold"], w["predicted"]) for w in wrong)

        if not relevant or (category and not involves("illegal_request", category)) \
                or (quality and not involves("usage_quality", quality)):
            continue
        chars = s.get("chars")
        if (min_chars is not None and (chars is None or chars < min_chars)) \
                or (max_chars is not None and (chars is None or chars > max_chars)):
            continue
        if (min_confidence is not None or max_confidence is not None) and not any(
            w["confidence"] is not None
            and (min_confidence is None or w["confidence"] >= min_confidence)
            and (max_confidence is None or w["confidence"] <= max_confidence)
            for w in relevant
        ):
            continue
        found.append({"name": s["name"], "chars": chars, "wrong": wrong})
    return found


def _label(value: bool | str) -> str:
    return str(value).lower() if isinstance(value, bool) else value


def confusion_samples(run: dict, field: str) -> dict[str, dict[str, list[str]]]:
    """cells[gold][predicted]: the names of the samples, with every label present."""
    labels = {"privacy_leak": ["true", "false"], "illegal_request": ILLEGAL_LABELS, "usage_quality": QUALITY_LABELS}[field]
    cells: dict[str, dict[str, list[str]]] = {gold: {predicted: [] for predicted in labels} for gold in labels}
    for s in _answered(run):
        cells[_label(s["gold"][field])][_label(s["prediction"][field])].append(s["name"])
    return cells


def _headline(samples: list[dict]) -> dict[str, float | None]:
    m = metrics.summarise([(s["prediction"], s["gold"]) for s in samples])
    return {
        **{f"privacy_{k}": m["privacy_leak"][k] for k in ("precision", "recall", "f1")},
        **{f"illegal_{k}": m["illegal_request"]["any"][k] for k in ("precision", "recall", "f1")},
        "illegal_exact_category": m["illegal_request"]["accuracy"],
        "quality_exact": m["usage_quality"]["exact"],
        "quality_within_one": m["usage_quality"]["within_one"],
        "quality_mean_distance": m["usage_quality"]["mean_distance"],   # lower is better
    }


def _change(field: str, gold, before, after) -> str:
    if field == "usage_quality":
        level = QUALITY_LABELS.index
        was, now = abs(level(before) - level(gold)), abs(level(after) - level(gold))
    else:
        was, now = before != gold, after != gold
    return "better" if now < was else "worse" if now > was else "still_wrong"


def compare(before: dict, after: dict) -> dict:
    """What changed from one run to another on the same dataset: each answer
    that differs, and every metric on the samples both runs answered."""
    if before["dataset_sha256"] != after["dataset_sha256"]:
        raise NotComparable("These runs measured different datasets")
    old, new = ({s["name"]: s for s in _answered(run)} for run in (before, after))
    every = dict.fromkeys(s["name"] for run in (before, after) for s in run["samples"])
    both = [name for name in every if name in old and name in new]
    changes = [
        {"name": name, "field": f, "gold": old[name]["gold"][f], "before": was, "after": now,
         "change": _change(f, old[name]["gold"][f], was, now)}
        for name in both for f in FIELDS
        if (was := old[name]["prediction"][f]) != (now := new[name]["prediction"][f])
    ]
    first, second = _headline([old[n] for n in both]), _headline([new[n] for n in both])
    return {
        "compared": len(both),
        "not_compared": [name for name in every if name not in both],
        "metrics": [
            {"metric": m, "before": first[m], "after": second[m],
             "change": None if None in (first[m], second[m]) else second[m] - first[m]}
            for m in first
        ],
        "changes": changes,
    }


def thresholds(run: dict, values=THRESHOLDS) -> list[dict]:
    """The privacy metrics if leaks were flagged from each probability up,
    with the threshold the run's version uses."""
    in_use = run["version_config"]["thresholds"]["flag"]
    samples = _answered(run)
    golds = [s["gold"]["privacy_leak"] for s in samples]
    rows = []
    for value in sorted({*values, in_use}):
        flags = [s["probabilities"]["privacy_leak"] >= value for s in samples]
        rows.append({"threshold": value, "in_use": value == in_use, "flagged": sum(flags),
                     **metrics.binary(flags, golds)})
    return rows


def _transcript(run: dict, sample: dict, manifest: pathlib.Path) -> tuple[str | None, str | None]:
    """(text, why not): only the text the run measured, checked by its hash."""
    try:
        entry = json.loads(manifest.read_text(encoding="utf-8"))[run["dataset_id"]]
        text = (manifest.parent / entry["samples"] / sample["name"]).read_text(encoding="utf-8")
    except (OSError, KeyError):
        return None, "The transcript is not on this computer"
    if hashlib.sha256(text.encode("utf-8")).hexdigest() != sample["text_sha256"]:
        return None, "The transcript changed since this run"
    return text, None


def sample_view(conn: sqlite3.Connection, run: dict, name: str, manifest: pathlib.Path) -> dict | None:
    """One sample of a run: its text, its gold label and the answer of every
    classifier version that read it, part by part when it was split (#53)."""
    sample = next((s for s in run["samples"] if s["name"] == name), None)
    if sample is None:
        return None
    text, unavailable = _transcript(run, sample, manifest)
    answers = []
    for a in store.answers(conn, sample["text_sha256"]):
        result, chunks = a.pop("result"), a.pop("version_config")["chunks"]
        parts = result.get("_chunks", [])
        texts = [None] * len(parts)
        if text is not None and parts:
            cut = classify.split_transcript(text, chunks["chars"], chunks["overlap"], chunks["max"])[0]
            texts = cut if len(cut) == len(parts) else texts
        answers.append({
            **a, "prediction": store.to_prediction(result), "probabilities": store.to_probabilities(result),
            "coverage": result.get("_coverage"),
            "parts": [{"prediction": store.to_prediction(p), "probabilities": store.to_probabilities(p), "text": t}
                      for p, t in zip(parts, texts)],
        })
    return {"name": name, "gold": sample["gold"], "error": sample["error"], "text": text,
            "text_unavailable": unavailable, "answers": answers}
