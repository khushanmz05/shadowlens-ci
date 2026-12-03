"""Issue #87: the LLM judge asks for a bounded answer, so OpenRouter does not
reserve the model's whole default budget (402 when credits are low)."""
import json

import pytest

from app import classify

ANSWER = {
    "privacy_leak": {"flag": False, "probability": 0.05},
    "illegal_request": {"category": "none", "probability": 0.9},
    "usage_quality": {"label": "good", "notes": "Clear prompt."},
}


@pytest.fixture
def judge(monkeypatch):
    sent = []
    reply = {"finish_reason": "stop", "content": json.dumps(ANSWER)}

    class Response:
        def raise_for_status(self):
            pass

        def json(self):
            return {"choices": [{"finish_reason": reply["finish_reason"], "message": {"content": reply["content"]}}]}

    monkeypatch.setattr(classify, "OPENROUTER_API_KEY", "test-key")
    monkeypatch.setattr(classify.requests, "post", lambda url, **kwargs: sent.append(kwargs["json"]) or Response())
    return {"sent": sent, "reply": reply}


def test_the_judge_asks_for_at_most_300_tokens_by_default(judge, monkeypatch):
    monkeypatch.delenv("SHADOWLENS_JUDGE_MAX_TOKENS", raising=False)
    result = classify.classify_with_llm_judge("User: hi\nAI: hello")
    assert judge["sent"][0]["max_tokens"] == 300
    assert result["usage_quality"]["label"] == "good"


@pytest.mark.parametrize("value, expected", [("500", 500), ("50", 100), ("lots", 300), ("", 300)])
def test_the_limit_comes_from_the_environment(judge, monkeypatch, value, expected):
    monkeypatch.setenv("SHADOWLENS_JUDGE_MAX_TOKENS", value)
    classify.classify_with_llm_judge("User: hi")
    assert judge["sent"][0]["max_tokens"] == expected


def test_an_answer_cut_by_the_limit_says_so(judge, monkeypatch):
    monkeypatch.delenv("SHADOWLENS_JUDGE_MAX_TOKENS", raising=False)
    judge["reply"].update(finish_reason="length", content='{"privacy_leak": {"flag": fal')
    with pytest.raises(classify.ClassificationError, match="cut at 300 tokens"):
        classify.classify_with_llm_judge("User: hi")
