import pytest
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