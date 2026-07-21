import io

import pytesseract
from PIL import Image

from app.modules.ingestion.extractors.base import ExtractionError, ExtractResult

# Hard cap so a decompression-bomb image (tiny file, enormous pixel dimensions)
# cannot exhaust worker RAM. PIL only *warns* past its default threshold; we
# turn that into a hard error at ~64 megapixels — far above any real document scan.
Image.MAX_IMAGE_PIXELS = 64_000_000


class ImageExtractor:
    """OCR via Tesseract. Produces plain paragraphs of recognized text."""

    def extract(self, data: bytes, filename: str | None = None) -> ExtractResult:
        try:
            image = Image.open(io.BytesIO(data))
            image.load()
        except Image.DecompressionBombError as exc:
            raise ExtractionError("Image dimensions exceed the safe limit.") from exc
        except Exception as exc:
            raise ExtractionError(f"Could not open image: {exc}") from exc
        try:
            text = pytesseract.image_to_string(image)
        except pytesseract.TesseractError as exc:
            raise ExtractionError(f"OCR failed: {exc}") from exc
        text = text.strip()
        if not text:
            raise ExtractionError("OCR found no readable text in this image.")
        return ExtractResult(markdown=text)
