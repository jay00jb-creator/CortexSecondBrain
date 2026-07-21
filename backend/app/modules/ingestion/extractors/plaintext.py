from app.modules.ingestion.extractors.base import ExtractResult


class PlainTextExtractor:
    def __init__(self, is_markdown: bool = True):
        self.is_markdown = is_markdown

    def extract(self, data: bytes, filename: str | None = None) -> ExtractResult:
        text = data.decode("utf-8", errors="replace")
        return ExtractResult(markdown=text)
