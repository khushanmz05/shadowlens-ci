import json
import pytest

from app.parsers import (
    detect_format,
    is_chatgpt_export,
    parse_chatgpt_export,
    parse_stored_entries,
    parse_transcript,
    parse_transcript_entries,
)


def make_export(messages):
    mapping = {"root": {"parent": None, "children": [], "message": None}}
    prev_id = "root"
    for i, (role, text) in enumerate(messages):
        node_id = f"node{i}"
        mapping[prev_id]["children"] = [node_id]
        mapping[node_id] = {
            "parent": prev_id,
            "children": [],
            "message": {"author": {"role": role}, "content": {"parts": [text]}},
        }
        prev_id = node_id
    return json.dumps({"mapping": mapping})


def test_parses_simple_conversation():
    export = make_export([("user", "Hello"), ("assistant", "Hi there")])
    result = parse_chatgpt_export(export)
    assert "User: Hello" in result
    assert "AI: Hi there" in result


def test_parse_transcript_routes_json_by_extension():
    export = make_export([("user", "test message")])
    result = parse_transcript("conversations.json", export.encode("utf-8"))
    assert "User: test message" in result


def test_parse_transcript_passes_through_plain_text():
    result = parse_transcript("notes.txt", b"just plain text")
    assert result == "just plain text"


def test_invalid_json_raises_value_error():
    try:
        parse_transcript("bad.json", b"not valid json{{{")
        assert False, "should have raised"
    except ValueError:
        pass


def test_parse_plain_text_entries_preserves_message_order():
    entries = parse_transcript_entries(
        "notes.txt",
        b"User: Hello\nAI: Hi there\nUser: Thanks",
    )

    assert entries == [
        {"role": "User", "content": "Hello"},
        {"role": "AI", "content": "Hi there"},
        {"role": "User", "content": "Thanks"},
    ]


def test_parse_unlabelled_text_as_unknown_entry():
    entries = parse_transcript_entries(
        "notes.txt",
        b"Some unlabelled text",
    )

    assert entries == [
        {"role": "unknown", "content": "Some unlabelled text"},
    ]


def test_parse_chatgpt_export_into_structured_entries():
    export = make_export([
        ("user", "Hello"),
        ("assistant", "Hi there"),
    ])

    entries = parse_transcript_entries(
        "conversations.json",
        export.encode("utf-8"),
    )

    assert entries == [
        {
            "role": "User",
            "content": "Hello",
            "tool_call_data_available": True,
            "tool_call": False,
        },
        {
            "role": "AI",
            "content": "Hi there",
            "tool_call_data_available": True,
            "tool_call": False,
        },
    ]


def test_detects_structured_python_tool_call():
    export = json.dumps({
        "mapping": {
            "root": {
                "parent": None,
                "children": ["call"],
                "message": None,
            },
            "call": {
                "parent": "root",
                "children": [],
                "message": {
                    "author": {"role": "assistant"},
                    "recipient": "python",
                    "content": {"parts": ["print(1 + 1)"]},
                },
            },
        }
    })

    entries = parse_transcript_entries(
        "conversation.json",
        export.encode("utf-8"),
    )

    assert len(entries) == 1
    assert entries[0]["tool_call"] is True
    assert entries[0]["tool_name"] == "python"
    assert entries[0]["external_tool_call"] is False


def test_text_mention_of_tool_is_not_a_tool_call():
    export = make_export([
        ("user", "I used Python earlier"),
        ("assistant", "You could use a browser for that"),
    ])

    entries = parse_transcript_entries(
        "conversation.json",
        export.encode("utf-8"),
    )

    assert all(
        entry["tool_call"] is False
        for entry in entries
    )
    assert all(
        entry["tool_call_data_available"] is True
        for entry in entries
    )


# --- detecting ChatGPT exports by content (issue #52) -----------------------

def test_export_shape_accepts_one_conversation_and_a_list():
    one = json.loads(make_export([("user", "hi")]))
    assert is_chatgpt_export(one)
    assert is_chatgpt_export([one, one])


def test_export_shape_accepts_nodes_without_parent_keys():
    # Real exports and the validation fixtures do not always carry "parent".
    assert is_chatgpt_export({"mapping": {"a": {"message": {"author": {"role": "user"}, "content": {"parts": ["hi"]}}}}})


@pytest.mark.parametrize("data", [
    [1, 2, 3],
    {"messages": [{"role": "user", "content": "hi"}]},
    {"mapping": {}},
    {"mapping": {"a": {"parent": None, "children": [], "message": None}}},
    {"mapping": {"a": "not a node"}},
    [],
    "text",
    [{"mapping": {}}],
    [{"mapping": {"a": {"message": {"author": {"role": "user"}}}}}, "not a conversation"],
])
def test_export_shape_rejects_other_json(data):
    assert not is_chatgpt_export(data)


def test_txt_export_is_detected_as_json():
    export = make_export([("user", "hi"), ("assistant", "hello")])
    assert detect_format("export.txt", export) == "json"
    assert detect_format("export.txt", "\ufeff  \n" + export) == "json"
    assert detect_format(None, export) == "json"


def test_txt_json_of_another_shape_stays_text():
    assert detect_format("data.txt", json.dumps({"messages": ["hi"]})) == "text"
    assert detect_format("data.txt", "[1, 2, 3]") == "text"


def test_text_quoting_json_stays_text():
    export = make_export([("user", "hi")])
    assert detect_format("notes.txt", "User: look at this\n" + export) == "text"
    assert detect_format("notes.txt", "{not json at all") == "text"
    assert detect_format("notes.txt", "User: hello\nAI: hi") == "text"


def test_json_extension_stays_json():
    assert detect_format("export.json", make_export([("user", "hi")])) == "json"
    assert detect_format("EXPORT.JSON", "{}") == "json"


def test_txt_export_parses_like_the_json_upload():
    raw = make_export([("user", "Hello"), ("assistant", "Hi there"), ("user", "Bye")]).encode()
    assert parse_transcript("export.txt", raw) == parse_transcript("export.json", raw)
    assert parse_transcript_entries("export.txt", raw) == parse_transcript_entries("export.json", raw)
    assert [e["role"] for e in parse_transcript_entries("export.txt", raw)] == ["User", "AI", "User"]


def test_explicit_format_overrides_the_name():
    raw = make_export([("user", "Hello")]).encode()
    assert parse_transcript("export.txt", raw, fmt="text") == raw.decode()
    assert parse_transcript_entries("export.dat", raw, fmt="json")[0]["role"] == "User"


def test_stored_flattened_text_of_a_json_record_parses_as_text():
    # What is stored for a .json upload is the flattened text, not the JSON.
    entries = parse_stored_entries("export.json", b"User: Hello\nAI: Hi there")
    assert [e["role"] for e in entries] == ["User", "AI"]


def test_stored_raw_export_named_txt_parses_as_export():
    raw = make_export([("user", "Hello"), ("assistant", "Hi")]).encode()
    assert [e["role"] for e in parse_stored_entries("export.txt", raw)] == ["User", "AI"]


def test_a_list_export_with_an_empty_conversation_is_still_an_export():
    one = json.loads(make_export([("user", "hi")]))
    assert is_chatgpt_export([{"mapping": {}}, {"title": "no mapping"}, one])
    assert detect_format("conversations.txt", json.dumps([{"mapping": {}}, one])) == "json"


MALFORMED = '{"mapping":{"a":{"message":{"author":{"role":"user"},"content":"hi"}}}}'


def test_an_export_the_parser_cannot_read_stays_text():
    # Shaped like an export but unreadable: kept as text, as before #52.
    assert detect_format("odd.txt", MALFORMED) == "text"
    assert parse_transcript("odd.txt", MALFORMED.encode()) == MALFORMED
    assert parse_stored_entries("odd.txt", MALFORMED.encode())[0]["role"] == "unknown"


def test_deeply_nested_json_in_txt_stays_text():
    assert detect_format("deep.txt", "[" * 100000) == "text"


def test_multimodal_parts_keep_the_text():
    export = json.dumps({"mapping": {
        "r": {"parent": None, "children": ["u"], "message": None},
        "u": {"parent": "r", "children": [], "message": {"author": {"role": "user"}, "content": {"parts": [{"asset": "image"}, "What is in this picture?"]}}},
    }})
    assert detect_format("chat.txt", export) == "json"
    assert parse_transcript("chat.txt", export.encode()) == "User: What is in this picture?"
