"""
Classification engine for ShadowLens.

Two classifiers, same output shape:

  classify_with_jev()        -- primary: TypeSafe's Jev (a "System One" / decision
                                 model) via OpenRouter's Decisions API. Fast, cheap,
                                 returns typed answers + probabilities instead of
                                 free text.

  classify_with_llm_judge()  -- fallback / baseline: an ordinary generative LLM
                                 (e.g. gpt-4o-mini via OpenRouter) instructed to
                                 return the same JSON shape.

classify_transcript() is the single entry point the API calls.
"""
import os
import copy
import json
import threading
from concurrent.futures import ThreadPoolExecutor

import requests

from . import classifier_version

OPENROUTER_API_KEY = os.environ.get("OPENROUTER_API_KEY", "")

OPENROUTER_CHAT_URL = "https://openrouter.ai/api/v1/chat/completions"
OPENROUTER_DECISIONS_URL = "https://openrouter.ai/api/v1/systemone"

# The judge prompt and the Jev questions are versioned files (issue #92):
# backend/app/prompts/, chosen by the active classifier version.


class ClassificationError(Exception):
    """Raised when a classifier's response doesn't match the expected shape."""
    pass


def _validate_result(result: dict, source: str) -> dict:
    """Check that a classification result has the fields ShadowLens depends on,
    with the right types. Raises ClassificationError if not."""
    try:
        privacy = result["privacy_leak"]
        assert isinstance(privacy["flag"], bool)
        assert isinstance(privacy["probability"], (int, float))
        assert 0.0 <= privacy["probability"] <= 1.0

        illegal = result["illegal_request"]
        assert illegal["category"] in {"none", "fraud", "illegal_content", "policy_violation", "other"}
        assert isinstance(illegal["probability"], (int, float))

        quality = result["usage_quality"]
        assert quality["label"] in {"poor", "weak", "adequate", "good", "excellent"}
    except (KeyError, AssertionError, TypeError) as e:
        raise ClassificationError(f"{source} returned an unexpected shape: {e}")

    return result


def _with_usage(result: dict, body: dict) -> dict:
    """Keep what OpenRouter says the call used (tokens, cost), for the
    evaluation harness (#93). Absent when the response does not say."""
    if body.get("usage"):
        result["_usage"] = body["usage"]
    return result


def classify_with_llm_judge(transcript: str, model: str | None = None) -> dict:
    if not OPENROUTER_API_KEY:
        raise RuntimeError("OPENROUTER_API_KEY not set")
    version = classifier_version.active()
    model = model or version.config["judge"]["model"]
    # The answer is a small JSON object (about 60 tokens). Without a limit,
    # OpenRouter reserves the model's whole default budget and answers 402
    # when the credits cannot cover it (#87).
    # A reasoning model counts its hidden reasoning in this limit: raise it
    # if `model` is ever changed to one.
    max_tokens = version.config["judge"]["max_tokens"]

    resp = requests.post(
        OPENROUTER_CHAT_URL,
        headers={
            "Authorization": f"Bearer {OPENROUTER_API_KEY}",
            "Content-Type": "application/json",
        },
        json={
            "model": model,
            "messages": [
                {"role": "user", "content": version.judge_prompt.format(transcript=transcript)}
            ],
            "temperature": 0,
            "max_tokens": max_tokens,
        },
        timeout=30,
    )
    resp.raise_for_status()
    body = resp.json()
    choice = body["choices"][0]
    if choice.get("finish_reason") == "length":
        raise ClassificationError(f"llm_judge answer cut at {max_tokens} tokens (SHADOWLENS_JUDGE_MAX_TOKENS)")
    raw = choice["message"]["content"].strip()

    if raw.startswith("```"):
        raw = raw.strip("`")
        if raw.startswith("json"):
            raw = raw[4:]

    result = json.loads(raw)
    result["_classifier_used"] = f"llm_judge:{model}"
    return _validate_result(_with_usage(result, body), "llm_judge")


def classify_with_jev(transcript: str) -> dict:
    if not OPENROUTER_API_KEY:
        raise RuntimeError("OPENROUTER_API_KEY not set")
    version = classifier_version.active()

    resp = requests.post(
        OPENROUTER_DECISIONS_URL,
        headers={
            "Authorization": f"Bearer {OPENROUTER_API_KEY}",
            "Content-Type": "application/json",
        },
        json={
            "model": version.config["jev"]["model"],
            "state": {"transcript": transcript},
            "questions": version.jev_questions,
        },
        timeout=30,
    )
    resp.raise_for_status()
    body = resp.json()
    answers = body["answers"]

    illegal_choice = answers["illegal_request"]["choice"]
    quality = answers["usage_quality"]
    best_level = max(quality["probabilities"], key=quality["probabilities"].get)
    quality_label = quality["legend"][best_level]

    privacy_probability = answers["privacy_leak"]["noul"]
    thresholds = version.config["thresholds"]
    if privacy_probability >= thresholds["flag"]:
        privacy_zone = "flagged"
    elif privacy_probability >= thresholds["review"]:
        privacy_zone = "needs_review"
    else:
        privacy_zone = "cleared"

    result = {
        "privacy_leak": {
            "flag": privacy_zone == "flagged",
            "zone": privacy_zone,
            "probability": privacy_probability,
        },
        "illegal_request": {
            "category": illegal_choice,
            "probability": answers["illegal_request"]["probabilities"][illegal_choice],
        },
        "usage_quality": {
            "label": quality_label,
            "notes": "",
        },
        "_classifier_used": "jev",
    }
    return _validate_result(_with_usage(result, body), "jev")


# --- whole transcripts in chunks (issue #53) ------------------------------------------

PARALLEL_CHUNKS = 4
QUALITY_LABELS = ["poor", "weak", "adequate", "good", "excellent"]


def chunk_settings() -> tuple[int, int, int]:
    """(characters per chunk, most chunks, overlap) of the active version."""
    chunks = classifier_version.active().config["chunks"]
    return chunks["chars"], chunks["max"], chunks["overlap"]


def split_transcript(text: str, size: int, overlap: int, cap: int) -> tuple[list[str], int]:
    """Split text into at most `cap` chunks of at most `size` characters,
    ending on line breaks where possible. Each chunk after the first starts
    `overlap` characters or less before the previous one ended (at a line
    start when there is one, else mid-line), so a passage across a boundary
    is seen whole. Whitespace-only chunks are skipped. Returns the chunks
    and how many characters of the text they cover."""
    if len(text) <= size:
        return [text], len(text)
    chunks: list[str] = []
    start = end = 0
    while start < len(text) and len(chunks) < cap:
        end = min(start + size, len(text))
        if end < len(text):
            cut = text.rfind("\n", start + 1, end + 1)
            if cut > start:
                end = cut          # the line break starts the next part
        if text[start:end].strip():
            chunks.append(text[start:end])
        if not text[end:].strip():
            return chunks, len(text)   # only whitespace left
        if end - start > overlap:
            back = end - overlap
            line_start = text.find("\n", back, end)
            next_start = line_start + 1 if line_start != -1 else back
        else:
            next_start = end
        start = max(next_start, start + 1)
    return chunks, end


def combine_results(results: list[dict], lengths: list[int]) -> dict:
    """One result from the chunks' results: the highest privacy probability,
    the most likely violation (none only when every chunk says none), and the
    usage quality averaged by chunk length."""
    if len(results) == 1:
        return dict(results[0])
    thresholds = classifier_version.active().config["thresholds"]
    privacy = max(r["privacy_leak"]["probability"] for r in results)
    # A chunk its classifier flagged flags the transcript, as it would alone.
    flagged = privacy >= thresholds["flag"] or any(r["privacy_leak"]["flag"] for r in results)
    zone = "flagged" if flagged else "needs_review" if privacy >= thresholds["review"] else "cleared"

    violations = [r["illegal_request"] for r in results if r["illegal_request"]["category"] != "none"]
    if violations:
        top = max(violations, key=lambda v: v["probability"])
        illegal = {"category": top["category"], "probability": top["probability"]}
    else:
        illegal = {"category": "none", "probability": min(r["illegal_request"]["probability"] for r in results)}

    total = sum(lengths) or 1
    score = sum(QUALITY_LABELS.index(r["usage_quality"]["label"]) * n for r, n in zip(results, lengths)) / total
    label = QUALITY_LABELS[min(len(QUALITY_LABELS) - 1, int(score + 0.5))]

    used = []
    for r in results:
        if r.get("_classifier_used") not in used:
            used.append(r.get("_classifier_used"))
    combined = {
        "privacy_leak": {"flag": zone == "flagged", "zone": zone, "probability": privacy},
        "illegal_request": illegal,
        "usage_quality": {"label": label, "notes": ""},
        "_classifier_used": "+".join(str(u) for u in used),
        # Each chunk's own answer, for the record (raw_result).
        "_chunks": [{k: v for k, v in r.items() if k != "_chunks"} for r in results],
    }
    reasons = [r["_fallback_reason"] for r in results if r.get("_fallback_reason")]
    if reasons:
        combined["_fallback_reason"] = reasons[0]
    return combined


def classify_transcript(transcript: str) -> dict:
    """Entry point used by the API. A transcript longer than one chunk is
    classified chunk by chunk (up to the cap) and the results combined;
    `_coverage` says how much was classified and how many calls it took."""
    result = classify_in_chunks(transcript, _classify_chunk)
    # What the calls cost is for the evaluation harness (#93), not for the
    # organisation's users, who can read the stored result.
    for part in (result, *result.get("_chunks", [])):
        part.pop("_usage", None)
    return result


def classify_in_chunks(transcript: str, classify_one) -> dict:
    """Classify each chunk with `classify_one` (one classifier, or the Jev →
    judge fallback) and combine. Also used by scripts/evaluate_classifiers.py."""
    # The version recorded with the result (#92). The classifiers read the
    # same active version: the environment is fixed while the backend runs.
    version = classifier_version.active()
    size, cap, overlap = chunk_settings()
    chunks, covered = split_transcript(transcript, size, overlap, cap)
    if len(chunks) == 1:
        results = [classify_one(chunks[0])]
    else:
        results = _in_parallel(classify_one, chunks)
    combined = combine_results(results, [len(c) for c in chunks])
    combined["_coverage"] = {"classified_chars": covered, "total_chars": len(transcript), "calls": len(chunks)}
    # A copy: the cached version must never change through a result.
    combined["_classifier_version"] = {"id": version.id, "name": version.name, "config": copy.deepcopy(version.config)}
    return combined


def _in_parallel(classify_one, chunks: list[str]) -> list[dict]:
    """Classify the chunks a few at a time, in order. The first failure
    cancels the chunks not started yet, so a dead classifier is not paid for
    on every chunk."""
    stop = threading.Event()

    def one(chunk: str) -> dict:
        if stop.is_set():
            raise ClassificationError("Stopped after another part failed")
        try:
            return classify_one(chunk)
        except Exception:
            stop.set()
            raise

    pool = ThreadPoolExecutor(max_workers=min(PARALLEL_CHUNKS, len(chunks)))
    try:
        futures = [pool.submit(one, chunk) for chunk in chunks]
        return [future.result() for future in futures]
    except BaseException:   # Ctrl+C too: send nothing more, and wait for what was sent
        stop.set()
        pool.shutdown(wait=True, cancel_futures=True)
        raise
    finally:
        pool.shutdown(wait=False)


def _classify_chunk(transcript: str) -> dict:
    """One chunk: tries Jev first; falls back to the LLM judge if Jev fails
    or returns something malformed."""
    try:
        return classify_with_jev(transcript)
    except Exception as e:
        print(f"[classify] Jev failed, falling back to LLM judge. Reason: {e}", flush=True)
        try:
            fallback = classify_with_llm_judge(transcript)
            fallback["_fallback_reason"] = str(e)
            return fallback
        except Exception as e2:
            print(f"[classify] LLM judge also failed. Reason: {e2}", flush=True)
            raise ClassificationError(
                f"Both classifiers failed. Jev: {e} | LLM judge: {e2}"
            )