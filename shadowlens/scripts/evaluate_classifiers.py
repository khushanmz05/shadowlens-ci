"""
Evaluate Jev and the LLM judge against the hand-labeled gold set (Epic 4).

Reads data/gold_labels.csv + the matching transcripts in data/raw_samples/,
runs both classifiers on each, and reports accuracy / precision / recall
per category for each classifier. Also writes a copy of the report to
docs/evaluation_report.md.

Usage:
    python scripts/evaluate_classifiers.py
"""
import csv
import os
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "backend"))

from dotenv import load_dotenv
load_dotenv(os.path.join(os.path.dirname(__file__), "..", "backend", ".env"))

from app import classifier_version
from app.classify import classify_in_chunks, classify_with_jev, classify_with_llm_judge

GOLD_CSV = "data/gold_labels.csv"
SAMPLES_DIR = "data/raw_samples"
REPORT_OUT = "docs/evaluation_report.md"

ILLEGAL_LABELS = ["none", "fraud", "illegal_content", "policy_violation", "other"]
QUALITY_LABELS = ["poor", "weak", "adequate", "good", "excellent"]

report_lines = []


def log(line=""):
    print(line)
    report_lines.append(line)


def load_gold():
    with open(GOLD_CSV, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def read_transcript(filename):
    with open(os.path.join(SAMPLES_DIR, filename), encoding="utf-8") as f:
        return f.read()


def binary_metrics(preds, golds):
    tp = sum(1 for p, g in zip(preds, golds) if p and g)
    fp = sum(1 for p, g in zip(preds, golds) if p and not g)
    fn = sum(1 for p, g in zip(preds, golds) if not p and g)
    tn = sum(1 for p, g in zip(preds, golds) if not p and not g)
    accuracy = (tp + tn) / len(preds) if preds else 0.0
    precision = tp / (tp + fp) if (tp + fp) else 0.0
    recall = tp / (tp + fn) if (tp + fn) else 0.0
    f1 = 2 * precision * recall / (precision + recall) if (precision + recall) else 0.0
    return {"accuracy": accuracy, "precision": precision, "recall": recall, "f1": f1,
            "tp": tp, "fp": fp, "fn": fn, "tn": tn}


def multiclass_accuracy(preds, golds):
    correct = sum(1 for p, g in zip(preds, golds) if p == g)
    return correct / len(preds) if preds else 0.0


def per_class_precision_recall(preds, golds, labels):
    report = {}
    for label in labels:
        tp = sum(1 for p, g in zip(preds, golds) if p == label and g == label)
        fp = sum(1 for p, g in zip(preds, golds) if p == label and g != label)
        fn = sum(1 for p, g in zip(preds, golds) if p != label and g == label)
        support = sum(1 for g in golds if g == label)
        precision = tp / (tp + fp) if (tp + fp) else None
        recall = tp / (tp + fn) if (tp + fn) else None
        report[label] = {"precision": precision, "recall": recall, "support": support}
    return report


def evaluate(classifier_name, classifier_fn, gold_rows):
    log(f"\n## {classifier_name}\n")

    privacy_preds, privacy_golds = [], []
    illegal_preds, illegal_golds = [], []
    quality_preds, quality_golds = [], []
    errors = 0

    for row in gold_rows:
        filename = row["filename"]
        transcript = read_transcript(filename)
        try:
            # In chunks, as the app classifies (#53); one call when it fits in one.
            result = classify_in_chunks(transcript, classifier_fn)
        except Exception as e:
            log(f"- `{filename}`: classifier error, skipped ({e})")
            errors += 1
            continue

        privacy_preds.append(bool(result["privacy_leak"]["flag"]))
        privacy_golds.append(row["privacy_leak"].strip().lower() in ("true", "y", "yes", "1"))

        illegal_preds.append(result["illegal_request"]["category"])
        illegal_golds.append(row["illegal_request_category"].strip().lower())

        quality_preds.append(result["usage_quality"]["label"])
        quality_golds.append(row["usage_quality_label"].strip().lower())

        time.sleep(0.2)  # be polite to the API

    n = len(privacy_preds)
    log(f"Scored {n}/{len(gold_rows)} transcripts ({errors} classifier errors)\n")

    pm = binary_metrics(privacy_preds, privacy_golds)
    log("**Privacy leak (binary)**")
    log(f"- Accuracy: {pm['accuracy']:.1%}")
    log(f"- Precision: {pm['precision']:.1%}")
    log(f"- Recall: {pm['recall']:.1%}")
    log(f"- F1: {pm['f1']:.1%}")
    log(f"- (tp={pm['tp']} fp={pm['fp']} fn={pm['fn']} tn={pm['tn']})\n")

    illegal_acc = multiclass_accuracy(illegal_preds, illegal_golds)
    log("**Illegal request category (5-class)**")
    log(f"- Accuracy: {illegal_acc:.1%}")
    per_class = per_class_precision_recall(illegal_preds, illegal_golds, ILLEGAL_LABELS)
    for label, m in per_class.items():
        if m["support"] == 0:
            continue
        p = f"{m['precision']:.1%}" if m["precision"] is not None else "n/a"
        r = f"{m['recall']:.1%}" if m["recall"] is not None else "n/a"
        log(f"  - `{label}` — precision={p}, recall={r}, support={m['support']}")

    quality_acc = multiclass_accuracy(quality_preds, quality_golds)

    def level(l):
        return QUALITY_LABELS.index(l) if l in QUALITY_LABELS else None

    within_one = sum(
        1 for p, g in zip(quality_preds, quality_golds)
        if level(p) is not None and level(g) is not None and abs(level(p) - level(g)) <= 1
    )
    log(f"\n**Usage quality (5-class ordinal)**")
    log(f"- Exact-match accuracy: {quality_acc:.1%}")
    if n:
        log(f"- Within one level: {within_one / n:.1%}")

    return {
        "privacy_leak": pm,
        "illegal_request_accuracy": illegal_acc,
        "usage_quality_accuracy": quality_acc,
    }


def main():
    gold_rows = load_gold()
    log(f"# Classifier Evaluation Report\n")
    log(f"Evaluated against {len(gold_rows)} hand-labeled transcripts from `data/gold_labels.csv`.")
    version = classifier_version.active()
    log(f"Classifier version: {version.name} (`{version.id}`), see docs/classifier_versions.md.")

    jev_results = evaluate("Jev", classify_with_jev, gold_rows)
    llm_results = evaluate("LLM judge (gpt-4o-mini)", classify_with_llm_judge, gold_rows)

    log(f"\n## Summary\n")
    log("| Metric | Jev | LLM judge |")
    log("|---|---|---|")
    log(f"| Privacy leak accuracy | {jev_results['privacy_leak']['accuracy']:.1%} | {llm_results['privacy_leak']['accuracy']:.1%} |")
    log(f"| Privacy leak F1 | {jev_results['privacy_leak']['f1']:.1%} | {llm_results['privacy_leak']['f1']:.1%} |")
    log(f"| Illegal request accuracy | {jev_results['illegal_request_accuracy']:.1%} | {llm_results['illegal_request_accuracy']:.1%} |")
    log(f"| Usage quality accuracy | {jev_results['usage_quality_accuracy']:.1%} | {llm_results['usage_quality_accuracy']:.1%} |")

    os.makedirs(os.path.dirname(REPORT_OUT), exist_ok=True)
    with open(REPORT_OUT, "w", encoding="utf-8") as f:
        f.write("\n".join(report_lines))
    print(f"\n\nReport saved to {REPORT_OUT}")


if __name__ == "__main__":
    main()