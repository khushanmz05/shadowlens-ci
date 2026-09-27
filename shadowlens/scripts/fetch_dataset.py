"""
Pull a sample of real AI conversation transcripts from a public dataset,
formatted as plain-text files ShadowLens can classify directly.

Usage:
    python scripts/fetch_dataset.py --n 30 --out data/raw_samples
    python scripts/fetch_dataset.py --n 30 --out data/raw_samples --dataset shachardon/ShareLM
"""
import argparse
import os
from datasets import load_dataset


def conversation_to_transcript(conversation) -> str:
    lines = []
    for turn in conversation:
        role = turn.get("role") or turn.get("from") or "unknown"
        role = "User" if role.lower() in ("user", "human") else "AI"
        content = turn.get("content") or turn.get("value") or ""
        lines.append(f"{role}: {content}")
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--n", type=int, default=30, help="How many transcripts to pull")
    parser.add_argument("--out", default="data/raw_samples", help="Output folder")
    parser.add_argument("--dataset", default="lmsys/lmsys-chat-1m")
    args = parser.parse_args()

    os.makedirs(args.out, exist_ok=True)

    print(f"Loading {args.dataset} (streaming, no full download needed)...")
    ds = load_dataset(args.dataset, split="train", streaming=True)

    count = 0
    for row in ds:
        if count >= args.n:
            break
        conversation = row.get("conversation")
        if not conversation:
            continue
        transcript = conversation_to_transcript(conversation)
        if not transcript.strip():
            continue
        path = os.path.join(args.out, f"sample_{count:03d}.txt")
        with open(path, "w", encoding="utf-8") as f:
            f.write(transcript)
        count += 1

    print(f"Saved {count} transcripts to {args.out}/")


if __name__ == "__main__":
    main()