import io

from app.core.config import get_settings
from app.modules.ingestion.extractors.base import ExtractionError, ExtractResult

_model = None


def _get_model():
    """Lazy singleton — the whisper model loads once per worker process."""
    global _model
    if _model is None:
        from faster_whisper import WhisperModel

        _model = WhisperModel(get_settings().whisper_model, device="cpu", compute_type="int8")
    return _model


class AudioExtractor:
    """Speech-to-text via faster-whisper (CPU, int8). Paragraphs per ~30s of speech."""

    def extract(self, data: bytes, filename: str | None = None) -> ExtractResult:
        try:
            segments, info = _get_model().transcribe(io.BytesIO(data), vad_filter=True)
        except Exception as exc:
            raise ExtractionError(f"Transcription failed: {exc}") from exc

        paragraphs: list[str] = []
        current: list[str] = []
        window_start = 0.0
        for segment in segments:
            if segment.start - window_start > 30 and current:
                paragraphs.append(" ".join(current))
                current = []
                window_start = segment.start
            current.append(segment.text.strip())
        if current:
            paragraphs.append(" ".join(current))

        if not paragraphs:
            raise ExtractionError("No speech detected in this audio file.")
        header = f"*Transcribed audio ({info.language}, {info.duration:.0f}s)*\n\n"
        return ExtractResult(markdown=header + "\n\n".join(paragraphs))
