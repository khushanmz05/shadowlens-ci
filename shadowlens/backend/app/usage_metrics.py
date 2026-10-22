
"""Usage metrics for parsed ShadowLens transcripts."""


def calculate_usage_metrics(entries: list[dict]) -> dict:
    """Calculate metrics without inventing unavailable usage data."""
    user_chars = sum(
        len(entry.get("content", ""))
        for entry in entries
        if entry.get("role", "").lower() in ("user", "human")
    )
    ai_chars = sum(
        len(entry.get("content", ""))
        for entry in entries
        if entry.get("role", "").lower() in ("ai", "assistant")
    )
    total_chars = sum(
        len(entry.get("content", ""))
        for entry in entries
    )
    combined_chars = user_chars + ai_chars

    # Only report tool counts when the parser supplies structured
    # tool-call metadata. Text mentions alone are not sufficient.
    tool_entries = [
        entry for entry in entries
        if "tool_call" in entry
    ]

    tool_calls = (
        sum(entry["tool_call"] is True for entry in tool_entries)
        if tool_entries
        else None
    )
    external_tool_calls = (
        sum(
            entry.get("external_tool_call") is True
            for entry in tool_entries
            if entry.get("tool_call") is True
        )
        if tool_entries
        else None
    )

    tool_data_available = bool(entries) and all(
        entry.get("tool_call_data_available") is True
        for entry in entries
    )

    tool_calls = (
        sum(entry.get("tool_call") is True for entry in entries)
        if tool_data_available
        else None
    )

    external_tool_calls = (
        sum(
            entry.get("external_tool_call") is True
            for entry in entries
            if entry.get("tool_call") is True
        )
        if tool_data_available
        else None
    )


    return {
        "transcript_length": {
            "value": total_chars,
            "unit": "characters",
            "definition": (
                "Unicode characters across parsed message content, "
                "excluding role labels and metadata."
            ),
        },
        "human_content_chars": user_chars,
        "ai_content_chars": ai_chars,
        "human_share_percent": (
            round(user_chars / combined_chars * 100, 2)
            if combined_chars > 0
            else None
        ),
        "ai_share_percent": (
            round(ai_chars / combined_chars * 100, 2)
            if combined_chars > 0
            else None
        ),
        "tool_calls": tool_calls,
        "external_tool_calls": external_tool_calls,
        "token_usage": None,
        "estimated_cost": None,
    }
