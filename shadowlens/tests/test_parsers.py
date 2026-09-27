import json
from app.parsers import parse_chatgpt_export, parse_transcript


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