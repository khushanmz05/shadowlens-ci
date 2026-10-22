
"""
Transcript parsers for different export formats.

Structured entries are stored separately, while parse_transcript()
continues returning plain text for the classifiers.
"""
import json


def parse_chatgpt_entries(raw_json: str) -> list:
    """Extract ordered messages from a ChatGPT export."""
    data = json.loads(raw_json)
    conversations = data if isinstance(data, list) else [data]
    entries = []

    for convo in conversations:
        mapping = convo.get("mapping", {})
        if not isinstance(mapping, dict) or not mapping:
            continue

        root_id = next(
            (
                node_id
                for node_id, node in mapping.items()
                if node.get("parent") is None
            ),
            None,
        )
        if root_id is None:
            continue

        node_id = root_id
        visited = set()

        while node_id is not None and node_id not in visited:
            visited.add(node_id)
            node = mapping.get(node_id)
            if not isinstance(node, dict):
                break

            message = node.get("message")
            if message:
                author = message.get("author", {}).get("role", "unknown")
                parts = message.get("content", {}).get("parts", [])
                content = " ".join(
                    part for part in parts if isinstance(part, str)
                ).strip()

                if content:
                    if author == "user":
                        role = "User"
                    elif author == "assistant":
                        role = "AI"
                    else:
                        role = author
                    entries.append({"role": role, "content": content})

            children = node.get("children", [])
            node_id = children[0] if children else None

    return entries



def _plain_text_entries(text: str) -> list:
    """Extract labelled User/AI messages, preserving unlabelled text."""
    entries = []

    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue

        if line.startswith("User:"):
            entries.append({"role": "User", "content": line[5:].strip()})
        elif line.startswith("AI:"):
            entries.append({"role": "AI", "content": line[3:].strip()})
        else:
            return (
                [{"role": "unknown", "content": text.strip()}]
                if text.strip()
                else []
            )

    return entries or (
        [{"role": "unknown", "content": text.strip()}]
        if text.strip()
        else []
    )



def parse_transcript_entries(filename: str, raw_bytes: bytes) -> list:
    """Return structured messages for storage."""
    text = raw_bytes.decode("utf-8-sig")

    if filename.lower().endswith(".json"):
        try:
            return parse_chatgpt_entries(text)
        except (json.JSONDecodeError, AttributeError, KeyError, TypeError) as exc:
            raise ValueError(
                f"Could not parse '{filename}' as a ChatGPT export: {exc}"
            ) from exc

    return _plain_text_entries(text)


def parse_chatgpt_export(raw_json: str) -> str:
    """Return ChatGPT messages as plain text for classification."""
    entries = parse_chatgpt_entries(raw_json)
    return "\n".join(
        f"{entry['role']}: {entry['content']}" for entry in entries
    )



def parse_transcript(filename: str, raw_bytes: bytes) -> str:
    """Return plain text for the existing classifier."""
    text = raw_bytes.decode("utf-8-sig")

    if not filename.lower().endswith(".json"):
        return text

    try:
        entries = parse_chatgpt_entries(text)
    except (json.JSONDecodeError, AttributeError, KeyError, TypeError) as exc:
        raise ValueError(
            f"Could not parse '{filename}' as a ChatGPT export: {exc}"
        ) from exc

    return "\n".join(
        f"{entry['role']}: {entry['content']}" for entry in entries
    )
