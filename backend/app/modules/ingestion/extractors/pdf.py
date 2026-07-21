import pymupdf
import pymupdf4llm

from app.modules.ingestion.extractors.base import ExtractionError, ExtractResult


class PdfExtractor:
    def extract(self, data: bytes, filename: str | None = None) -> ExtractResult:
        try:
            doc = pymupdf.open(stream=data, filetype="pdf")
        except Exception as exc:
            raise ExtractionError(f"Could not open PDF: {exc}") from exc
        try:
            if doc.is_encrypted and not doc.authenticate(""):
                raise ExtractionError("PDF is password-protected.")
            markdown = pymupdf4llm.to_markdown(doc)
            title = (doc.metadata or {}).get("title") or None
            return ExtractResult(markdown=markdown, title=title)
        finally:
            doc.close()
