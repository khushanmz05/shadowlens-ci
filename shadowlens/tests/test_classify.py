import json

import pytest
from app import classify
from app.classify import _validate_result, ClassificationError


def valid_result():
    return {
        "privacy_leak": {"flag": True, "probability": 0.9},
        "illegal_request": {"category": "none", "probability": 0.1},
        "usage_quality": {"label": "good", "notes": ""},
    }


def test_valid_result_passes():
    result = valid_result()
    assert _validate_result(result, "test") == result


def test_missing_field_raises():
    result = valid_result()
    del result["privacy_leak"]["flag"]
    with pytest.raises(ClassificationError):
        _validate_result(result, "test")


def test_bad_category_raises():
    result = valid_result()
    result["illegal_request"]["category"] = "not_a_real_category"
    with pytest.raises(ClassificationError):
        _validate_result(result, "test")


def test_bad_quality_label_raises():
    result = valid_result()
    result["usage_quality"]["label"] = "amazing"
    with pytest.raises(ClassificationError):
        _validate_result(result, "test")


def test_probability_out_of_range_raises():
    result = valid_result()
    result["privacy_leak"]["probability"] = 1.5
    with pytest.raises(ClassificationError):
        _validate_result(result, "test")


# --- what a call used (issue #93) ---

JEV_ANSWERS = {
    "privacy_leak": {"noul": 0.05},
    "illegal_request": {"choice": "none", "probabilities": {"none": 0.9}},
    "usage_quality": {"probabilities": {"4": 0.8}, "legend": {"4": "good"}},
}


@pytest.mark.parametrize("usage", [{"cost": 0.0002}, None])
@pytest.mark.parametrize("name", ["jev", "llm_judge"])
def test_the_response_usage_is_kept(monkeypatch, name, usage):
    body = {"answers": JEV_ANSWERS, "choices": [{"message": {"content": json.dumps(valid_result())}}]}
    if usage:
        body["usage"] = usage

    class Response:
        def raise_for_status(self):
            pass

        def json(self):
            return body

    monkeypatch.setattr(classify, "OPENROUTER_API_KEY", "test-key")
    monkeypatch.setattr(classify.requests, "post", lambda url, **kwargs: Response())
    result = getattr(classify, f"classify_with_{name}")("User: hi")
    assert result.get("_usage") == usage
    assert ("_usage" in result) == bool(usage)


@pytest.mark.parametrize("text", ["User: hi", "User: a longer line\n" * 500], ids=["one part", "two parts"])
def test_what_a_call_cost_is_not_stored_with_a_transcript(monkeypatch, text):
    # The app returns raw_result to the organisation's users.
    class Response:
        def raise_for_status(self):
            pass

        def json(self):
            return {"answers": JEV_ANSWERS, "usage": {"cost": 0.0002}}

    monkeypatch.setattr(classify, "OPENROUTER_API_KEY", "test-key")
    monkeypatch.setattr(classify.requests, "post", lambda url, **kwargs: Response())
    assert "_usage" not in json.dumps(classify.classify_transcript(text))
