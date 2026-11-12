"""Small dependency-free PDF writer for the findings report."""
from datetime import datetime, timezone


def _pdf_text(value: object) -> str:
    text = str(value).replace("\u2013", "-").replace("\u2014", "-")
    return text.encode("latin-1", "replace").decode("latin-1")


def _wrap(value: object, width: int = 92) -> list[str]:
    words = _pdf_text(value).split()
    lines: list[str] = []
    current = ""
    for word in words:
        if len(current) + len(word) + 1 > width and current:
            lines.append(current)
            current = word
        else:
            current = f"{current} {word}".strip()
    if current:
        lines.append(current)
    return lines or [""]


def _escape(value: str) -> str:
    return value.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


def _page(lines: list[tuple[str, int]]) -> bytes:
    commands = ["BT"]
    y = 780
    for text, size in lines:
        commands.append(f"/F1 {size} Tf 1 0 0 1 54 {y} Tm ({_escape(text)}) Tj")
        y -= 16 if size <= 10 else 22
    commands.append("ET")
    return "\n".join(commands).encode("latin-1", "replace")


def build_findings_pdf(transcripts: list[dict], incidents: list[dict]) -> bytes:
    incident_ids = {item.get("id") for item in incidents}
    category_counts: dict[str, int] = {}
    for item in transcripts:
        privacy = item.get("privacy_leak_flag")
        category = item.get("illegal_request_category")
        if privacy:
            category_counts["Privacy leak prediction"] = category_counts.get("Privacy leak prediction", 0) + 1
        if category and category != "none":
            category_counts[str(category)] = category_counts.get(str(category), 0) + 1

    verified = sum(1 for item in transcripts if (item.get("verdict") or {}).get("verdict") == "confirmed")
    generated = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    lines: list[tuple[str, int]] = [
        ("ShadowLens Findings Report", 18),
        (f"Generated: {generated}", 10),
        ("", 10),
        (f"Analysed transcripts: {len(transcripts)}", 12),
        (f"Findings feed matches: {len(incidents)}", 12),
        (f"Verified incidents: {verified}", 12),
        ("Classifier outputs are predictions; only verified incidents were confirmed by an admin.", 10),
        ("", 10),
        ("Summary by classification category", 14),
    ]
    if category_counts:
        lines.extend((f"- {category}: {count}", 10) for category, count in sorted(category_counts.items()))
    else:
        lines.append(("No classification findings available.", 10))
    lines.extend([("", 10), ("Findings", 14)])

    if not transcripts:
        lines.append(("No analysed transcripts are available.", 10))
    else:
        for item in transcripts:
            transcript_id = item.get("id", "Not available")
            filename = item.get("filename", "Not available")
            privacy = item.get("privacy_leak_flag")
            privacy_prob = item.get("privacy_leak_prob")
            category = item.get("illegal_request_category") or "None"
            category_prob = item.get("illegal_request_prob")
            feed_status = "Findings feed match" if transcript_id in incident_ids else "No findings feed match"
            lines.extend([
                (f"Transcript {transcript_id}: {filename}", 11),
                (f"- Privacy prediction: {'Flagged' if privacy else 'Clear'}; confidence: {_confidence(privacy_prob)}", 10),
                (f"- Illegal request prediction: {category}; confidence: {_confidence(category_prob)}", 10),
                (f"- Status: Classifier prediction; {feed_status}", 10),
                (f"- Verdict: {_verdict_text(item.get('verdict'))}", 10),
                ("", 10),
            ])

    wrapped_lines: list[tuple[str, int]] = []
    for text, size in lines:
        wrapped_lines.extend((line, size) for line in _wrap(text))

    pages: list[list[tuple[str, int]]] = []
    for start in range(0, len(wrapped_lines), 45):
        pages.append(wrapped_lines[start:start + 45])

    objects: list[bytes] = []
    objects.append(b"<< /Type /Catalog /Pages 2 0 R >>")
    page_ids = [4 + index * 2 for index in range(len(pages))]
    kids = " ".join(f"{page_id} 0 R" for page_id in page_ids)
    objects.append(f"<< /Type /Pages /Kids [{kids}] /Count {len(pages)} >>".encode())
    objects.append(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>")
    for page_id, page_lines in zip(page_ids, pages):
        stream = _page(page_lines)
        objects.append(f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 842] /Resources << /Font << /F1 3 0 R >> >> /Contents {page_id + 1} 0 R >>".encode())
        objects.append(f"<< /Length {len(stream)} >>\nstream\n".encode() + stream + b"\nendstream")

    output = bytearray(b"%PDF-1.4\n")
    offsets = [0]
    for index, obj in enumerate(objects, start=1):
        offsets.append(len(output))
        output.extend(f"{index} 0 obj\n".encode() + obj + b"\nendobj\n")
    xref = len(output)
    output.extend(f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n".encode())
    for offset in offsets[1:]:
        output.extend(f"{offset:010d} 00000 n \n".encode())
    output.extend(f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF".encode())
    return bytes(output)


VERDICT_LABELS = {"confirmed": "Confirmed incident", "false_alarm": "False alarm"}


def _verdict_text(verdict: dict | None) -> str:
    """The current review verdict (issue #69), e.g. "Confirmed incident by Ana on 2026-11-12"."""
    if not verdict:
        return "Not reviewed"
    label = VERDICT_LABELS.get(verdict.get("verdict"), "Reviewed")
    author = verdict.get("decided_by_name") or "a former member"
    day = str(verdict.get("decided_at") or "")[:10]
    return f"{label} by {author}" + (f" on {day}" if day else "")


def _confidence(value: object) -> str:
    if value is None:
        return "Not available"
    try:
        return f"{float(value) * 100:.1f}%"
    except (TypeError, ValueError):
        return "Not available"
