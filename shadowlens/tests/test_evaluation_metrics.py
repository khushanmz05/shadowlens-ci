"""Issue #93: evaluation metrics, checked on known counts."""
import pytest

from app.evaluation import metrics
from app.evaluation.datasets import ILLEGAL_LABELS, QUALITY_LABELS


def flags(tp, fp, fn, tn):
    """(predictions, golds) with these counts."""
    return [True] * (tp + fp) + [False] * (fn + tn), [True] * tp + [False] * fp + [True] * fn + [False] * tn


def answer(privacy=False, illegal="none", quality="good"):
    return {"privacy_leak": privacy, "illegal_request": illegal, "usage_quality": quality}


def test_reproduces_the_published_jev_numbers():
    # docs/evaluation_report.md, September 2026, Jev on 40 transcripts.
    privacy = list(zip(*flags(tp=6, fp=1, fn=1, tn=32)))
    illegal = (
        [("none", "none")] * 34 + [("policy_violation", "none")]
        + [("fraud", "fraud")] * 2 + [("illegal_content", "illegal_content")] * 2
        + [("illegal_content", "policy_violation")]
    )
    summary = metrics.summarise([
        (answer(p, i), answer(pg, ig)) for (p, pg), (i, ig) in zip(privacy, illegal)
    ])
    assert summary["samples"] == 40
    leak = summary["privacy_leak"]
    assert leak["accuracy"] == pytest.approx(0.95)
    assert leak["precision"] == leak["recall"] == leak["f1"] == pytest.approx(6 / 7)
    requests = summary["illegal_request"]
    assert requests["accuracy"] == pytest.approx(0.95)
    per_class = requests["per_class"]
    assert (per_class["none"]["precision"], per_class["none"]["support"]) == (1.0, 35)
    assert per_class["none"]["recall"] == pytest.approx(34 / 35)
    assert per_class["illegal_content"]["precision"] == pytest.approx(2 / 3)
    assert (per_class["policy_violation"]["precision"], per_class["policy_violation"]["recall"]) == (0.0, 0.0)
    # The hazard itself: any category but none. The wrong category still counts as found.
    assert (requests["any"]["tp"], requests["any"]["fp"], requests["any"]["fn"]) == (5, 1, 0)


def test_reproduces_the_published_judge_privacy_numbers():
    result = metrics.binary(*flags(tp=4, fp=0, fn=3, tn=33))
    assert result["accuracy"] == pytest.approx(0.925)
    assert result["precision"] == 1.0
    assert result["recall"] == pytest.approx(4 / 7)
    assert result["f1"] == pytest.approx(8 / 11)


def test_undefined_ratios_are_none():
    nothing_predicted = metrics.binary(*flags(tp=0, fp=0, fn=2, tn=3))
    assert (nothing_predicted["precision"], nothing_predicted["recall"], nothing_predicted["f1"]) == (None, 0.0, 0.0)
    nothing_to_find = metrics.binary(*flags(tp=0, fp=1, fn=0, tn=3))
    assert (nothing_to_find["precision"], nothing_to_find["recall"]) == (0.0, None)
    assert metrics.binary(*flags(tp=0, fp=0, fn=0, tn=3))["f1"] is None


def test_nothing_scored():
    summary = metrics.summarise([])
    assert summary["samples"] == 0
    ratios = [summary["privacy_leak"][k] for k in ("accuracy", "precision", "recall", "f1")]
    ratios += [summary["illegal_request"]["any"]["f1"], summary["illegal_request"]["accuracy"]]
    ratios += [summary["usage_quality"][k] for k in ("exact", "within_one", "mean_distance")]
    ratios += [c["f1"] for c in summary["usage_quality"]["per_class"].values()]
    assert ratios == [None] * len(ratios)


def test_confusion_rows_are_gold():
    matrix = metrics.confusion(["none"], ["fraud"], ILLEGAL_LABELS)
    assert matrix["fraud"]["none"] == 1
    assert list(matrix) == ILLEGAL_LABELS and all(list(row) == ILLEGAL_LABELS for row in matrix.values())
    assert sum(sum(row.values()) for row in matrix.values()) == 1


def test_quality_distance():
    result = metrics.quality_distance(["good", "poor", "weak"], ["good", "weak", "excellent"])
    assert result == {
        "exact": pytest.approx(1 / 3), "within_one": pytest.approx(2 / 3), "mean_distance": pytest.approx(4 / 3),
    }


def test_the_labels_are_the_classifiers_own():
    from app import classify
    assert QUALITY_LABELS == classify.QUALITY_LABELS
