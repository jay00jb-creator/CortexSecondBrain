import io

import mammoth
from markdownify import markdownify

from app.modules.ingestion.extractors.base import ExtractionError, ExtractResult


class DocxExtractor:
    def extract(self, data: bytes, filename: str | None = None) -> ExtractResult:
        try:
            result = mammoth.convert_to_html(io.BytesIO(data))
        except Exception as exc:
            raise ExtractionError(f"Could not parse DOCX: {exc}") from exc
        markdown = markdownify(result.value, heading_style="ATX", bullets="-")
        return ExtractResult(markdown=markdown)
