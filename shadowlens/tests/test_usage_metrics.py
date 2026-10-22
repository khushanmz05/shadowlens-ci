
from app.usage_metrics import calculate_usage_metrics


def test_calculates_transcript_length_and_content_shares():
    entries = [
        {"role": "User", "content": "Hello"},
        {"role": "AI", "content": "Hi!"},
    ]

    metrics = calculate_usage_metrics(entries)

    assert metrics["transcript_length"]["value"] == 8
    assert metrics["transcript_length"]["unit"] == "characters"
    assert metrics["human_content_chars"] == 5
    assert metrics["ai_content_chars"] == 3
    assert metrics["human_share_percent"] == 62.5
    assert metrics["ai_share_percent"] == 37.5


def test_empty_entries_return_unavailable_shares():
    metrics = calculate_usage_metrics([])

    assert metrics["transcript_length"]["value"] == 0
    assert metrics["human_share_percent"] is None
    assert metrics["ai_share_percent"] is None


def test_missing_usage_data_is_not_reported_as_zero():
    metrics = calculate_usage_metrics([
        {"role": "User", "content": "I used a tool"}
    ])

    assert metrics["tool_calls"] is None
    assert metrics["external_tool_calls"] is None
    assert metrics["token_usage"] is None
    assert metrics["estimated_cost"] is None


def test_unknown_roles_count_toward_total_length_only():
    metrics = calculate_usage_metrics([
        {"role": "system", "content": "Rules"}
    ])

    assert metrics["transcript_length"]["value"] == 5
    assert metrics["human_content_chars"] == 0
    assert metrics["ai_content_chars"] == 0
    assert metrics["human_share_percent"] is None
    assert metrics["ai_share_percent"] is None


def test_counts_structured_tool_calls():
    entries = [
        {
            "role": "User",
            "content": "Hello",
            "tool_call_data_available": True,
            "tool_call": False,
        },
        {
            "role": "AI",
            "content": "print(1 + 1)",
            "tool_call_data_available": True,
            "tool_call": True,
            "tool_name": "python",
            "external_tool_call": False,
        },
        {
            "role": "AI",
            "content": "Search the web",
            "tool_call_data_available": True,
            "tool_call": True,
            "tool_name": "browser",
            "external_tool_call": True,
        },
    ]

    metrics = calculate_usage_metrics(entries)

    assert metrics["tool_calls"] == 2
    assert metrics["external_tool_calls"] == 1


def test_tool_counts_are_unavailable_without_metadata():
    entries = [
        {"role": "User", "content": "I used Python"},
        {"role": "AI", "content": "You could use a browser"},
    ]

    metrics = calculate_usage_metrics(entries)

    assert metrics["tool_calls"] is None
    assert metrics["external_tool_calls"] is None


def test_zero_tool_calls_when_structured_call_metadata_exists():
    entries = [
        {
            "role": "User",
            "content": "Hello",
            "tool_call_data_available": True,
            "tool_call": False,
        },
        {
            "role": "AI",
            "content": "Hi",
            "tool_call_data_available": True,
            "tool_call": False,
        },
    ]

    metrics = calculate_usage_metrics(entries)

    assert metrics["tool_calls"] == 0
    assert metrics["external_tool_calls"] == 0


def test_zero_tool_calls_when_data_is_available():
    entries = [
        {
            "role": "User",
            "content": "Hello",
            "tool_call_data_available": True,
            "tool_call": False,
        },
        {
            "role": "AI",
            "content": "Hi",
            "tool_call_data_available": True,
            "tool_call": False,
        },
    ]

    metrics = calculate_usage_metrics(entries)

    assert metrics["tool_calls"] == 0
    assert metrics["external_tool_calls"] == 0


def test_tool_counts_unavailable_without_availability_marker():
    entries = [
        {"role": "User", "content": "Hello"},
        {"role": "AI", "content": "Hi"},
    ]

    metrics = calculate_usage_metrics(entries)

    assert metrics["tool_calls"] is None
    assert metrics["external_tool_calls"] is None
