"""
Sweeps possible confidence thresholds for the privacy_leak Noul probability
against the hand-labeled gold set, to find where auto-flag / needs-review /
auto-clear boundaries should sit (Epic 2, confidence threshold issue).

Usage:
    python scripts/threshold_analysis.py
"""
import csv
import os
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "backend"))
from dotenv import load_dotenv
load_dotenv(os.path.join(os.path.dirname(__file__), "..", "backend", ".env"))

from app.classify import classify_with_jev

GOLD_CSV = "data/gold_labels.csv"
SAMPLES_DIR = "data/raw_samples"


def load_gold():
    with open(GOLD_CSV, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def read_transcript(filename):
    with open(os.path.join(SAMPLES_DIR, filename), encoding="utf-8") as f:
        return f.read()


def main():
    gold_rows = load_gold()
    pairs = []  # (probability, gold_bool)

    for row in gold_rows:
        transcript = read_transcript(row["filename"])
        try:
            result = classify_with_jev(transcript)
        except Exception as e:
            print(f"Skipping {row['filename']}: {e}")
            continue
        gold = row["privacy_leak"].strip().lower() in ("true", "y", "yes", "1")
        pairs.append((result["privacy_leak"]["probability"], gold))
        time.sleep(0.2)

    print(f"\nCollected {len(pairs)} (probability, gold) pairs.\n")
    print(f"{'Threshold':>10} | {'Precision':>10} | {'Recall':>8} | {'F1':>6} | {'FlaggedN':>9}")
    print("-" * 55)

    for threshold in [0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9]:
        tp = sum(1 for p, g in pairs if p >= threshold and g)
        fp = sum(1 for p, g in pairs if p >= threshold and not g)
        fn = sum(1 for p, g in pairs if p < threshold and g)
        flagged = sum(1 for p, g in pairs if p >= threshold)

        precision = tp / (tp + fp) if (tp + fp) else 0.0
        recall = tp / (tp + fn) if (tp + fn) else 0.0
        f1 = 2 * precision * recall / (precision + recall) if (precision + recall) else 0.0

        print(f"{threshold:>10.2f} | {precision:>10.1%} | {recall:>8.1%} | {f1:>6.1%} | {flagged:>9}")

    print("\nRaw pairs (probability, is_actual_leak):")
    for p, g in sorted(pairs, reverse=True):
        print(f"  {p:.3f}  ->  gold={g}")


if __name__ == "__main__":
    main()