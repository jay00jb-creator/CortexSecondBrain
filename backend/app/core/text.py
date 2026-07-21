"""Text utilities: markdown→plain-text derivation and slugs."""

import re
import unicodedata
from html.parser import HTMLParser

from markdown_it import MarkdownIt

_md = MarkdownIt("commonmark")


class _TextExtractor(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.parts: list[str] = []

    def handle_data(self, data: str) -> None:
        self.parts.append(data)

    def handle_starttag(self, tag: str, attrs) -> None:
        if tag in {"p", "br", "li", "h1", "h2", "h3", "h4", "h5", "h6", "tr", "div"}:
            self.parts.append("\n")


def md_to_text(markdown: str) -> str:
    """Derive plain text from canonical markdown (feeds full-text search)."""
    html = _md.render(markdown)
    extractor = _TextExtractor()
    extractor.feed(html)
    text = "".join(extractor.parts)
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def slugify(value: str, max_length: int = 48) -> str:
    value = unicodedata.normalize("NFKD", value).encode("ascii", "ignore").decode("ascii")
    value = re.sub(r"[^\w\s-]", "", value).strip().lower()
    value = re.sub(r"[-\s]+", "-", value)
    return value[:max_length].strip("-") or "untitled"
