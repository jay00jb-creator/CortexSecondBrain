import trafilatura
from markdownify import markdownify

from app.modules.ingestion.extractors.base import ExtractionError, ExtractResult


class HtmlExtractor:
    def extract(self, data: bytes, filename: str | None = None) -> ExtractResult:
        html = data.decode("utf-8", errors="replace")

        title = None
        metadata = trafilatura.extract_metadata(html)
        if metadata is not None:
            title = metadata.title or None

        # trafilatura strips boilerplate (nav, ads, footers) and keeps the article body
        markdown = trafilatura.extract(
            html, output_format="markdown", include_links=True, include_tables=True
        )
        if not markdown:
            # Fallback: naive whole-page conversion
            markdown = markdownify(html, heading_style="ATX", bullets="-").strip()
        if not markdown:
            raise ExtractionError("No readable content found in HTML.")
        return ExtractResult(markdown=markdown, title=title)
