"""Pure text-cleaning functions for extracted markdown. No I/O — fully unit-testable."""

import re


def clean_markdown(markdown: str) -> str:
    text = markdown.replace("\r\n", "\n").replace("\r", "\n")
    text = text.replace("﻿", "").replace("\x00", "")
    # Join words hyphenated across line breaks (PDF artifact): "exam-\nple" -> "example"
    text = re.sub(r"([a-z])-\n([a-z])", r"\1\2", text)
    # Strip trailing whitespace per line
    text = re.sub(r"[ \t]+$", "", text, flags=re.MULTILINE)
    # Collapse 3+ blank lines to one blank line
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip() + "\n" if text.strip() else ""


def derive_title(markdown: str, fallback: str) -> str:
    """First markdown heading, else first non-empty line, else the fallback."""
    for line in markdown.splitlines():
        stripped = line.strip()
        if not stripped:
            continue
        heading = re.match(r"^#{1,6}\s+(.+)$", stripped)
        if heading:
            return heading.group(1).strip()[:500]
        # First real content line: use it only if it looks like a plausible title
        if len(stripped) <= 120 and not stripped.startswith(("|", "!", "```", "---")):
            return stripped.lstrip("#*>- ").strip()[:500] or fallback
        break
    return fallback
