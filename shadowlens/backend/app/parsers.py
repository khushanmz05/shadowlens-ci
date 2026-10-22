
"""
Transcript parsers for different export formats.

Structured entries are stored separately, while parse_transcript()
continues returning plain text for the classifiers.
"""
import json
import re



def parse_chatgpt_entries(raw_json: str) -> list:
    """Extract ordered messages and tool-call metadata from a ChatGPT export."""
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
                if isinstance(node, dict) and node.get("parent") is None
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
                metadata = message.get("metadata") or {}
                recipient = message.get("recipient")
                content_obj = message.get("content") or {}
                parts = content_obj.get("parts", [])
                content = " ".join(
                    part for part in parts if isinstance(part, str)
                ).strip()

                if author == "user":
                    role = "User"
                elif author == "assistant":
                    role = "AI"
                else:
                    role = author

                # A recipient such as "python" or "browser" is a
                # structural signal; ordinary text mentions do not count.
                is_tool_call = (
                    author == "assistant"
                    and isinstance(recipient, str)
                    and recipient.startswith(("python", "browser", "tool."))
                )

                if content or is_tool_call or author not in ("user", "assistant"):
                    entry = {
                        "role": role,
                        "content": content,
                        "tool_call_data_available": True,
                        "tool_call": is_tool_call,
                    }

                    if is_tool_call:
                        entry["tool_call"] = True
                        entry["tool_name"] = recipient

                        # This is a conservative rule, not a universal
                        # definition of external tools.
                        entry["external_tool_call"] = recipient.startswith(
                            ("browser", "tool.")
                        )

                    entries.append(entry)

            children = node.get("children", [])
            node_id = children[0] if children else None

    return entries




def _plain_text_entries(text: str) -> list:
    """Extract labelled User/AI messages, including markdown role labels."""
    text = text.lstrip("\ufeff")
    entries = []
    current_role = None
    current_lines = []
    saw_role = False
    role_pattern = re.compile(
        r"^\s*\**\s*(User|Human|AI|Assistant)\s*:\s*\**\s*(.*)$",
        re.IGNORECASE,
    )

    def flush() -> None:
        if current_role is not None:
            content = "\n".join(current_lines).strip()
            if content:
                entries.append({"role": current_role, "content": content})

    for raw_line in text.splitlines():
        match = role_pattern.match(raw_line)
        if match:
            flush()
            label, first_content = match.groups()
            current_role = "User" if label.lower() in ("user", "human") else "AI"
            current_lines = [first_content] if first_content else []
            saw_role = True
        elif current_role is not None:
            current_lines.append(raw_line)
        elif raw_line.strip():
            return [{"role": "unknown", "content": text.strip()}]

    flush()
    return entries or ([{"role": "unknown", "content": text.strip()}] if text.strip() and not saw_role else [])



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
