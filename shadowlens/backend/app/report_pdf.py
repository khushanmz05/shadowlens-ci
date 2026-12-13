"""Small dependency-free PDF writer for the findings report."""
from datetime import datetime, timezone

from . import filters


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


# Hazard labels and order, the same as the app (frontend/src/components/HazardLabel.tsx).
HAZARD_LABELS = {
    "privacy_leak": "Privacy leak",
    "fraud": "Fraud",
    "illegal_content": "Illegal content",
    "policy_violation": "Policy violation",
    "other": "Other illegal request",
}
LEVEL_LABELS = {"flagged": "Flagged", "needs_review": "Needs review", "cleared": "Cleared"}


def _plural(count: int, word: str) -> str:
    return f"{count} {word}{'' if count == 1 else 's'}"


def build_findings_pdf(transcripts: list[dict]) -> bytes:
    """Findings report (issue #67): the real verdict counts the Reports page shows,
    predicted vs confirmed per hazard, then every transcript. No conversation text."""
    assessed = [(item, filters.assess(item) or {}) for item in transcripts]
    verdict_of = lambda item: (item.get("verdict") or {}).get("verdict")  # noqa: E731
    confirmed = sum(1 for item in transcripts if verdict_of(item) == "confirmed")
    false_alarms = sum(1 for item in transcripts if verdict_of(item) == "false_alarm")
    awaiting = sum(
        1 for item, a in assessed
        if a.get("level") in ("flagged", "needs_review") and not item.get("verdict")
    )

    generated = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    lines: list[tuple[str, int]] = [
        ("ShadowLens Findings Report", 18),
        (f"Generated: {generated}", 10),
        ("", 10),
        (f"Analysed transcripts: {len(transcripts)}", 12),
        (f"Confirmed incidents: {confirmed}", 12),
        (f"False alarms: {false_alarms}", 12),
        (f"Awaiting a verdict: {awaiting}", 12),
    ]
    partial = sum(1 for item in transcripts if partial_text(item))
    if partial:
        lines.append((f"Partially analysed transcripts: {partial}", 12))
    lines.extend([
        ("Predictions come from the classifier; only an admin's confirmation makes a transcript an incident.", 10),
        ("", 10),
        ("By hazard", 14),
    ])
    for hazard, label in HAZARD_LABELS.items():
        matching = [item for item, a in assessed if a.get("hazard") == hazard]
        hazard_confirmed = sum(1 for item in matching if verdict_of(item) == "confirmed")
        hazard_false = sum(1 for item in matching if verdict_of(item) == "false_alarm")
        hazard_awaiting = sum(1 for item in matching if not item.get("verdict"))
        lines.append((
            f"- {label}: {len(matching)} predicted, {hazard_confirmed} confirmed, "
            f"{_plural(hazard_false, 'false alarm')}, {hazard_awaiting} awaiting a verdict",
            10,
        ))
    lines.extend([("", 10), ("Transcripts", 14)])

    if not transcripts:
        lines.append(("No analysed transcripts are available.", 10))
    else:
        for item, a in assessed:
            level = LEVEL_LABELS.get(a.get("level"), "Not available")
            hazard = HAZARD_LABELS.get(a.get("hazard"), a.get("hazard") or "none")
            lines.extend([
                (f"Transcript {item.get('id', 'Not available')}: {item.get('filename', 'Not available')}", 11),
                (f"- Level: {level}; hazard: {hazard}; confidence: {_confidence(a.get('confidence'))}", 10),
                (f"- Verdict: {_verdict_text(item.get('verdict'))}", 10),
            ])
            if partial_text(item):
                lines.append((f"- {partial_text(item)}", 10))
            if item.get("classifier_version_name"):
                lines.append((f"- Classifier: {item['classifier_version_name']}", 10))
            lines.append(("", 10))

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


def partial_text(record: dict) -> str:
    """'Partially analysed: the first 60,000 of 84,512 characters' when the
    classifiers did not see the whole transcript (#53), else ''."""
    classified, total = record.get("classified_chars"), record.get("total_chars")
    if classified is None or total is None or classified >= total:
        return ""
    return f"Partially analysed: the first {classified:,} of {total:,} characters"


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
