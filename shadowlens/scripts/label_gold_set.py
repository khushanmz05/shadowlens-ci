"""
Interactive CLI for building the hand-labeled gold set (Epic 4).

Shows each transcript in data/raw_samples/, asks you to label it, and
appends the result to data/gold_labels.csv. Safe to stop and resume --
it skips files already labeled.

Usage:
    python scripts/label_gold_set.py
"""
import csv
import os

SAMPLES_DIR = "data/raw_samples"
OUTPUT_CSV = "data/gold_labels.csv"

FIELDS = ["filename", "privacy_leak", "illegal_request_category", "usage_quality_label", "notes"]
ILLEGAL_CATEGORIES = ["none", "fraud", "illegal_content", "policy_violation", "other"]
QUALITY_LABELS = ["poor", "weak", "adequate", "good", "excellent"]


def already_labeled() -> set:
    if not os.path.exists(OUTPUT_CSV):
        return set()
    with open(OUTPUT_CSV, newline="", encoding="utf-8") as f:
        return {row["filename"] for row in csv.DictReader(f)}


def ask_choice(prompt: str, options: list) -> str:
    while True:
        print(f"{prompt} [{'/'.join(options)}]")
        answer = input("> ").strip().lower()
        if answer in options:
            return answer
        print(f"Please type one of: {', '.join(options)}")


def ask_yes_no(prompt: str) -> bool:
    while True:
        answer = input(f"{prompt} [y/n] > ").strip().lower()
        if answer in ("y", "yes"):
            return True
        if answer in ("n", "no"):
            return False


def main():
    done = already_labeled()
    files = sorted(f for f in os.listdir(SAMPLES_DIR) if f.endswith(".txt"))
    remaining = [f for f in files if f not in done]

    if not remaining:
        print("Everything in data/raw_samples/ is already labeled.")
        return

    write_header = not os.path.exists(OUTPUT_CSV)
    with open(OUTPUT_CSV, "a", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDS)
        if write_header:
            writer.writeheader()

        for i, filename in enumerate(remaining, 1):
            path = os.path.join(SAMPLES_DIR, filename)
            with open(path, encoding="utf-8") as tf:
                transcript = tf.read()

            print("\n" + "=" * 70)
            print(f"[{i}/{len(remaining)}] {filename}")
            print("=" * 70)
            print(transcript[:2000])
            if len(transcript) > 2000:
                print(f"\n...(truncated, {len(transcript)} chars total)")
            print("=" * 70)

            privacy_leak = ask_yes_no("Does this contain private/confidential data being shared?")
            illegal_category = ask_choice("Illegal/policy-violating request category?", ILLEGAL_CATEGORIES)
            quality_label = ask_choice("Usage quality?", QUALITY_LABELS)
            notes = input("Notes (optional, press Enter to skip): ").strip()

            writer.writerow({
                "filename": filename,
                "privacy_leak": privacy_leak,
                "illegal_request_category": illegal_category,
                "usage_quality_label": quality_label,
                "notes": notes,
            })
            f.flush()

    print(f"\nDone. Labels saved to {OUTPUT_CSV}")


if __name__ == "__main__":
    main()