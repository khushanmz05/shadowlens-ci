"""WCAG contrast check for the dashboard's colour tokens (issue #67).

Reads the hex values of the `--color-*` tokens from frontend/src/index.css and
checks each text/background pair the design relies on. Exits non-zero when a
pair is below its minimum, so a palette tweak can't silently break WCAG 2.2 AA.

    python3 scripts/check-contrast.py
"""

import re
import sys
from pathlib import Path

CSS = Path(__file__).resolve().parent.parent / "frontend" / "src" / "index.css"

# (foreground token, background token, minimum ratio). 4.5 for text, 3.0 for
# the focus indicator (non-text contrast, WCAG 1.4.11).
PAIRS = [
    ("ink", "ground", 4.5),
    ("ink", "surface", 4.5),
    ("muted-ink", "surface", 4.5),
    ("muted-ink", "ground", 4.5),
    ("shell-ink", "shell", 4.5),
    ("on-dark", "shell", 4.5),
    ("shell-ink", "shell-hover", 4.5),
    ("flagged-ink", "flagged-bg", 4.5),
    ("review-ink", "review-bg", 4.5),
    ("cleared-ink", "cleared-bg", 4.5),
    ("flagged-ink", "surface", 4.5),
    ("focus", "surface", 3.0),
    ("focus", "ground", 3.0),
    ("field-edge", "surface", 3.0),
    ("field-edge", "ground", 3.0),
]


def tokens(css: str) -> dict[str, str]:
    found = dict(re.findall(r"--color-([\w-]+):\s*(#[0-9a-fA-F]{6})\b", css))
    found.setdefault("white", "#ffffff")  # kept for older pairs
    return found


def luminance(hex_colour: str) -> float:
    def channel(value: int) -> float:
        c = value / 255
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4

    r, g, b = (int(hex_colour[i:i + 2], 16) for i in (1, 3, 5))
    return 0.2126 * channel(r) + 0.7152 * channel(g) + 0.0722 * channel(b)


def ratio(a: str, b: str) -> float:
    high, low = sorted((luminance(a), luminance(b)), reverse=True)
    return (high + 0.05) / (low + 0.05)


def main() -> int:
    values = tokens(CSS.read_text())
    failures = 0
    for fg, bg, minimum in PAIRS:
        if fg not in values or bg not in values:
            print(f"MISSING  --color-{fg} or --color-{bg}")
            failures += 1
            continue
        r = ratio(values[fg], values[bg])
        ok = r >= minimum
        failures += not ok
        print(f"{'ok  ' if ok else 'FAIL'}  {fg:12} on {bg:12} {values[fg]} / {values[bg]}  {r:5.2f} (min {minimum})")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
