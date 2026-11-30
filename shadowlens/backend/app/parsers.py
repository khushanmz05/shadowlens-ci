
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



# --- format detection (issue #52) --------------------------------------------
#
# A ChatGPT export renamed to .txt must be parsed as an export, not sent to
# the classifier as raw JSON. Only a whole file in the export's shape counts:
# plain text that quotes some JSON, or other JSON in a .txt file, stays text.


def is_chatgpt_export(data) -> bool:
    """True for a ChatGPT export: a conversation, or a list of them.

    Every item is an object; those with a non-empty `mapping` (empty ones are
    skipped, as the parser skips them) hold only node objects, and at least
    one node holds a message with an author role.
    """
    conversations = data if isinstance(data, list) else [data]
    found_message = False
    for convo in conversations:
        if not isinstance(convo, dict):
            return False
        mapping = convo.get("mapping")
        # An empty conversation in conversations.json is skipped, as the parser does.
        if not isinstance(mapping, dict) or not mapping:
            continue
        for node in mapping.values():
            if not isinstance(node, dict):
                return False
            message = node.get("message")
            author = message.get("author") if isinstance(message, dict) else None
            if isinstance(author, dict) and isinstance(author.get("role"), str):
                found_message = True
    return found_message


def _looks_like_export(text: str) -> bool:
    stripped = text.lstrip("\ufeff").strip()
    if not stripped.startswith(("{", "[")):
        return False
    try:
        if not is_chatgpt_export(json.loads(stripped)):
            return False
        # Only a file the export parser can read counts: otherwise it stays
        # text, as before (no new upload error, no failing startup backfill).
        parse_chatgpt_entries(stripped)
        return True
    except (json.JSONDecodeError, RecursionError, AttributeError, KeyError, TypeError):
        return False


def detect_format(filename: str | None, text: str) -> str:
    """"json" for a .json file or a whole-file ChatGPT export, else "text"."""
    if (filename or "").lower().endswith(".json"):
        return "json"
    return "json" if _looks_like_export(text) else "text"


def parse_transcript_entries(filename: str, raw_bytes: bytes, fmt: str | None = None) -> list:
    """Return structured messages for storage.

    `fmt` is the format validation detected; without it, it is detected here.
    """
    text = raw_bytes.decode("utf-8-sig")
    fmt = fmt or detect_format(filename, text)

    if fmt == "json":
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



def parse_transcript(filename: str, raw_bytes: bytes, fmt: str | None = None) -> str:
    """Return plain text for the existing classifier (see `fmt` above)."""
    text = raw_bytes.decode("utf-8-sig")
    fmt = fmt or detect_format(filename, text)

    if fmt != "json":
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


def parse_stored_entries(filename: str, raw_bytes: bytes) -> list:
    """Entries for a stored transcript (startup backfill).

    What is stored for an export is its flattened "User: … / AI: …" text, so
    the name cannot be trusted here: parse as an export only when the stored
    text itself is one (a .txt export saved before issue #52), else as text.
    """
    text = raw_bytes.decode("utf-8-sig")
    return parse_transcript_entries(filename, raw_bytes, fmt="json" if _looks_like_export(text) else "text")
