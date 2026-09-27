"""
Transcript parsers for different export formats.

parse_transcript() is the single entry point -- it looks at the filename
to decide which parser to use, and always returns plain 'User: ... / AI: ...'
text, since that's what the classifiers expect.
"""
import json


def parse_chatgpt_export(raw_json: str) -> str:
    """Parses a ChatGPT 'conversations.json' export (or a single conversation
    object from one). ChatGPT exports store messages as a tree (mapping of
    node id -> node, with parent/children pointers) to support edits and
    regenerated responses, not a flat list -- so we have to walk it."""
    data = json.loads(raw_json)

    if isinstance(data, list):
        conversations = data
    else:
        conversations = [data]

    lines = []
    for convo in conversations:
        mapping = convo.get("mapping", {})
        if not mapping:
            continue

        root_id = next((nid for nid, node in mapping.items() if node.get("parent") is None), None)
        if root_id is None:
            continue

        node_id = root_id
        while node_id is not None:
            node = mapping.get(node_id)
            if node is None:
                break

            message = node.get("message")
            if message:
                author = message.get("author", {}).get("role", "unknown")
                parts = message.get("content", {}).get("parts", [])
                text = " ".join(p for p in parts if isinstance(p, str)).strip()
                if text:
                    role = "User" if author == "user" else "AI"
                    lines.append(f"{role}: {text}")

            children = node.get("children", [])
            node_id = children[0] if children else None

        lines.append("")

    return "\n".join(lines).strip()


def parse_transcript(filename: str, raw_bytes: bytes) -> str:
    """Entry point: detect format from filename and return plain text."""
    text = raw_bytes.decode("utf-8")

    if filename.lower().endswith(".json"):
        try:
            return parse_chatgpt_export(text)
        except (json.JSONDecodeError, AttributeError, KeyError) as e:
            raise ValueError(f"Could not parse '{filename}' as a ChatGPT export: {e}")

    return text