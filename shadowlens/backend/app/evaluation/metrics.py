"""Evaluation metrics (issue #93): predictions and gold labels in, numbers out.

Predictions have the shape of `datasets.Sample.gold`. A ratio whose
denominator is 0 is None, not 0: "never predicted" is not a bad score.
"""
from .datasets import ILLEGAL_LABELS, QUALITY_LABELS


def _ratio(part: float, whole: float) -> float | None:
    return part / whole if whole else None


def binary(preds: list[bool], golds: list[bool]) -> dict:
    pairs = list(zip(preds, golds, strict=True))
    tp = sum(1 for p, g in pairs if p and g)
    fp = sum(1 for p, g in pairs if p and not g)
    fn = sum(1 for p, g in pairs if not p and g)
    tn = len(pairs) - tp - fp - fn
    return {
        "tp": tp, "fp": fp, "fn": fn, "tn": tn,
        "accuracy": _ratio(tp + tn, len(pairs)),
        "precision": _ratio(tp, tp + fp),
        "recall": _ratio(tp, tp + fn),
        "f1": _ratio(2 * tp, 2 * tp + fp + fn),
    }


def per_class(preds: list[str], golds: list[str], labels: list[str]) -> dict[str, dict]:
    result = {}
    for label in labels:
        counts = binary([p == label for p in preds], [g == label for g in golds])
        result[label] = {
            "precision": counts["precision"], "recall": counts["recall"], "f1": counts["f1"],
            "support": counts["tp"] + counts["fn"],
        }
    return result


def confusion(preds: list[str], golds: list[str], labels: list[str]) -> dict[str, dict[str, int]]:
    """matrix[gold][predicted], with every label present."""
    matrix = {gold: {pred: 0 for pred in labels} for gold in labels}
    for pred, gold in zip(preds, golds, strict=True):
        matrix[gold][pred] += 1
    return matrix


def quality_distance(preds: list[str], golds: list[str]) -> dict:
    """The labels are ordered, so "good" for "excellent" is a nearer miss than "poor"."""
    levels = [abs(QUALITY_LABELS.index(p) - QUALITY_LABELS.index(g)) for p, g in zip(preds, golds, strict=True)]
    return {
        "exact": _ratio(levels.count(0), len(levels)),
        "within_one": _ratio(sum(1 for d in levels if d <= 1), len(levels)),
        "mean_distance": _ratio(sum(levels), len(levels)),
    }


def summarise(pairs: list[tuple[dict, dict]]) -> dict:
    """Every metric from [(prediction, gold)]."""
    def column(field: str) -> tuple[list, list]:
        return [p[field] for p, _ in pairs], [g[field] for _, g in pairs]

    illegal, illegal_gold = column("illegal_request")
    quality, quality_gold = column("usage_quality")
    return {
        "samples": len(pairs),
        "privacy_leak": binary(*column("privacy_leak")),
        "illegal_request": {
            "any": binary([p != "none" for p in illegal], [g != "none" for g in illegal_gold]),
            "accuracy": _ratio(sum(p == g for p, g in zip(illegal, illegal_gold)), len(pairs)),
            "per_class": per_class(illegal, illegal_gold, ILLEGAL_LABELS),
            "confusion": confusion(illegal, illegal_gold, ILLEGAL_LABELS),
        },
        "usage_quality": {
            **quality_distance(quality, quality_gold),
            "per_class": per_class(quality, quality_gold, QUALITY_LABELS),
            "confusion": confusion(quality, quality_gold, QUALITY_LABELS),
        },
    }
