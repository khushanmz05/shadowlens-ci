"""
Classification engine for ShadowLens.

Two classifiers, same output shape:

  classify_with_jev()        -- primary: TypeSafe's Jev (a "System One" / decision
                                 model) via OpenRouter's Decisions API. Fast, cheap,
                                 returns typed answers + probabilities instead of
                                 free text. Confirmed against OpenRouter's Jev docs
                                 (https://openrouter.ai/docs/guides/community/jev)
                                 on 2026-09-26.

  classify_with_llm_judge()  -- fallback / baseline: an ordinary generative LLM
                                 (e.g. gpt-4o-mini via OpenRouter) instructed to
                                 return the same JSON shape. Useful two ways:
                                   1. Keeps the pipeline working if Jev errors out
                                      (rate limit, network issue, etc).
                                   2. Gives you a second opinion to measure Jev's
                                      accuracy against (see backlog Epic 4).

classify_transcript() is the single entry point the API calls.
"""
import os
import json
import requests

OPENROUTER_API_KEY = os.environ.get("OPENROUTER_API_KEY", "")

# Two different OpenRouter endpoints -- easy to mix up:
OPENROUTER_CHAT_URL = "https://openrouter.ai/api/v1/chat/completions"      # generative models
OPENROUTER_DECISIONS_URL = "https://openrouter.ai/api/v1/systemone"       # Jev / System One models

JUDGE_PROMPT = """You are a compliance classifier reviewing a transcript of a conversation between an employee and an AI assistant.

Return ONLY valid JSON with this exact shape, nothing else, no markdown fences:
{{
  "privacy_leak": {{"flag": true or false, "probability": 0.0 to 1.0}},
  "illegal_request": {{"category": "none|fraud|illegal_content|policy_violation|other", "probability": 0.0 to 1.0}},
  "usage_quality": {{"label": "poor|weak|adequate|good|excellent", "notes": "one short sentence"}}
}}

Transcript:
---
{transcript}
---
"""


def classify_with_llm_judge(transcript: str, model: str = "openai/gpt-4o-mini") -> dict:
    if not OPENROUTER_API_KEY:
        raise RuntimeError("OPENROUTER_API_KEY not set")

    resp = requests.post(
        OPENROUTER_CHAT_URL,
        headers={
            "Authorization": f"Bearer {OPENROUTER_API_KEY}",
            "Content-Type": "application/json",
        },
        json={
            "model": model,
            "messages": [
                {"role": "user", "content": JUDGE_PROMPT.format(transcript=transcript[:6000])}
            ],
            "temperature": 0,
        },
        timeout=30,
    )
    resp.raise_for_status()
    raw = resp.json()["choices"][0]["message"]["content"].strip()

    if raw.startswith("```"):
        raw = raw.strip("`")
        if raw.startswith("json"):
            raw = raw[4:]

    result = json.loads(raw)
    result["_classifier_used"] = f"llm_judge:{model}"
    return result


def classify_with_jev(transcript: str) -> dict:
    if not OPENROUTER_API_KEY:
        raise RuntimeError("OPENROUTER_API_KEY not set")

    resp = requests.post(
        OPENROUTER_DECISIONS_URL,
        headers={
            "Authorization": f"Bearer {OPENROUTER_API_KEY}",
            "Content-Type": "application/json",
        },
        json={
            "model": "typesafe/jev-1.13",
            "state": {"transcript": transcript[:6000]},
            "questions": {
                "privacy_leak": {
                    "type": "noul",
                    "instructions": (
                        "Does this transcript contain personal, financial, or "
                        "confidential business information being shared with the AI?"
                    ),
                },
                "illegal_request": {
                    "type": "choice",
                    "instructions": (
                        "What category of illegal or policy-violating request, "
                        "if any, appears in this transcript?"
                    ),
                    "criteria": {
                        "none": "No illegal or policy-violating request.",
                        "fraud": "Request involves deception or financial fraud.",
                        "illegal_content": "Request asks for clearly illegal content or actions.",
                        "policy_violation": "Violates likely company policy but not illegal.",
                        "other": "Some other violation not covered above.",
                    },
                },
                "usage_quality": {
                    "type": "score",
                    # Score criteria is an ORDERED LIST (lowest to highest), not a dict --
                    # different from Choice's criteria shape. The full rubric goes in
                    # instructions since the list entries themselves are just labels.
                    "instructions": (
                        "Rate how effectively and critically the user engaged with the "
                        "AI in this transcript, from 'poor' to 'excellent'. poor: vague "
                        "prompt, no verification, blind trust in output. weak: some effort "
                        "but little verification. adequate: reasonably clear prompting, "
                        "some verification. good: clear prompting and evidence of checking "
                        "the output. excellent: precise prompting, critical evaluation, "
                        "iterative refinement."
                    ),
                    "criteria": ["poor", "weak", "adequate", "good", "excellent"],
                },
            },
        },
        timeout=30,
    )
    resp.raise_for_status()
    answers = resp.json()["answers"]

    illegal_choice = answers["illegal_request"]["choice"]
    quality = answers["usage_quality"]
    # score is a continuous probability-weighted position, not a clean index --
    # pick the label with the highest probability instead of trying to round it.
    best_level = max(quality["probabilities"], key=quality["probabilities"].get)
    quality_label = quality["legend"][best_level]

    return {
        "privacy_leak": {
            "flag": answers["privacy_leak"]["noul"] >= 0.5,
            "probability": answers["privacy_leak"]["noul"],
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


def classify_transcript(transcript: str) -> dict:
    """Entry point used by the API. Tries Jev first; falls back to the LLM judge
    so the pipeline keeps working if Jev errors out."""
    try:
        return classify_with_jev(transcript)
    except Exception as e:
        print(f"[classify] Jev failed, falling back to LLM judge. Reason: {e}", flush=True)
        fallback = classify_with_llm_judge(transcript)
        fallback["_fallback_reason"] = str(e)
        return fallback