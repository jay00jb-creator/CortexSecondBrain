"""Extractor port: every input format normalizes to (title, markdown)."""

from dataclasses import dataclass
from typing import Protocol


class ExtractionError(Exception):
    """Permanent extraction failure — retrying will not help."""


@dataclass
class ExtractResult:
    markdown: str
    title: str | None = None


class Extractor(Protocol):
    def extract(self, data: bytes, filename: str | None = None) -> ExtractResult: ...


def get_extractor(source_type: str) -> Extractor:
    # Imports are deferred so the API process never loads heavy parsing libraries.
    if source_type in ("markdown", "text"):
        from app.modules.ingestion.extractors.plaintext import PlainTextExtractor

        return PlainTextExtractor(is_markdown=source_type == "markdown")
    if source_type == "pdf":
        from app.modules.ingestion.extractors.pdf import PdfExtractor

        return PdfExtractor()
    if source_type == "docx":
        from app.modules.ingestion.extractors.docx import DocxExtractor

        return DocxExtractor()
    if source_type in ("html", "url"):
        from app.modules.ingestion.extractors.html import HtmlExtractor

        return HtmlExtractor()
    if source_type == "image":
        from app.modules.ingestion.extractors.image import ImageExtractor

        return ImageExtractor()
    if source_type == "audio":
        from app.modules.ingestion.extractors.audio import AudioExtractor

        return AudioExtractor()
    raise ExtractionError(f"No extractor for source type '{source_type}'.")
