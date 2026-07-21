from datetime import UTC, datetime

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.logging import get_logger
from app.core.models import UsageEvent
from app.modules.enrichment.chunking import chunk_markdown
from app.modules.enrichment.models import Chunk, NoteEnrichment
from app.modules.enrichment.schemas import EnrichmentResult
from app.modules.identity.models import Workspace
from app.modules.notes.models import Note
from app.providers.base import ChatMessage, CompletionRequest
from app.providers.config import AIConfig, resolve_ai_config
from app.providers.factory import get_embedder, get_llm

log = get_logger("enrichment")

PIPELINE_VERSION = "p2.0"
EMBED_BATCH_SIZE = 32
ENRICH_MAX_CHARS = 6000

ENRICH_SYSTEM = """You extract structured knowledge from a user's personal note.
Be factual and concise. Only extract what the note actually contains:
- summary: 2-3 complete sentences describing what the note says and why it matters. \
Never just repeat the title.
- action_items only for real tasks/to-dos stated in the note
- entities only for genuinely named people, organizations, projects, technologies, \
concepts, locations, or products
- detected_dates only for concrete dates, normalized to ISO format (YYYY-MM-DD)
- questions: up to 5 questions a reader could answer using this note
Use empty lists when nothing applies. Write the summary in the note's language."""


class EnrichmentService:
    def __init__(self, db: Session):
        self.db = db

    def _ai_config(self, note: Note) -> AIConfig:
        workspace = self.db.get(Workspace, note.workspace_id)
        return resolve_ai_config(workspace.settings if workspace else None)

    def rechunk(self, note: Note) -> list[Chunk]:
        """Replace a note's chunks from its current markdown."""
        settings = get_settings()
        self.db.execute(delete(Chunk).where(Chunk.note_id == note.id))
        drafts = chunk_markdown(
            note.content_md, settings.chunk_target_chars, settings.chunk_overlap_chars
        )
        chunks = [
            Chunk(
                workspace_id=note.workspace_id,
                note_id=note.id,
                seq=draft.seq,
                heading_path=draft.heading_path,
                text=draft.text,
                token_count=draft.token_count,
            )
            for draft in drafts
        ]
        self.db.add_all(chunks)
        self.db.flush()
        return chunks

    def embed_pending(self, note: Note) -> int:
        """Embed all of the note's chunks that don't have an embedding yet."""
        embedder = get_embedder(self._ai_config(note))
        chunks = list(
            self.db.scalars(
                select(Chunk)
                .where(Chunk.note_id == note.id, Chunk.embedding.is_(None))
                .order_by(Chunk.seq)
            )
        )
        total_tokens = 0
        for start in range(0, len(chunks), EMBED_BATCH_SIZE):
            batch = chunks[start : start + EMBED_BATCH_SIZE]
            vectors = embedder.embed_documents([c.text for c in batch])
            for chunk, vector in zip(batch, vectors, strict=True):
                chunk.embedding = vector
                chunk.embedding_model = embedder.model_id
                total_tokens += chunk.token_count
        if chunks:
            self.db.add(
                UsageEvent(
                    workspace_id=note.workspace_id, kind="embedding_tokens",
                    quantity=total_tokens, model=embedder.model_id,
                )
            )
        self.db.flush()
        return len(chunks)

    def get_or_create_record(self, note: Note) -> NoteEnrichment:
        record = self.db.get(NoteEnrichment, note.id)
        if record is None:
            record = NoteEnrichment(note_id=note.id, workspace_id=note.workspace_id)
            self.db.add(record)
            self.db.flush()
        return record

    def enrich(self, note: Note) -> NoteEnrichment:
        """One structured LLM call → the full enrichment record."""
        llm = get_llm("enrichment", self._ai_config(note))
        record = self.get_or_create_record(note)
        text = note.content_text[:ENRICH_MAX_CHARS]
        prompt = f"Note title: {note.title}\n\nNote content:\n<<<\n{text}\n>>>"
        result = llm.structured(
            CompletionRequest(
                system=ENRICH_SYSTEM,
                messages=[ChatMessage(role="user", content=prompt)],
                max_tokens=1500,
                temperature=0.1,
            ),
            EnrichmentResult,
        )
        record.summary = result.summary
        record.keywords = result.keywords
        record.topics = result.topics
        record.category = result.category
        record.language = result.language
        record.action_items = [a.model_dump() for a in result.action_items]
        record.questions = result.questions
        record.entities = [e.model_dump() for e in result.entities]
        record.detected_dates = [d.model_dump() for d in result.detected_dates]
        record.pipeline_version = PIPELINE_VERSION
        record.model_used = llm.model_id
        record.status = "done"
        record.error = None
        record.enriched_at = datetime.now(UTC)
        self.db.add(
            UsageEvent(
                workspace_id=note.workspace_id, kind="llm_enrichment_calls",
                quantity=1, model=llm.model_id,
            )
        )
        self.db.flush()
        return record
