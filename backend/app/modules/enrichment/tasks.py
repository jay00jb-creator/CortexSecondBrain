"""AI enrichment task: chunk → embed → enrich, decoupled from capture.

Capture (the ingestion pipeline) never depends on this task succeeding — a note
is 'ready' before enrichment starts, and enrichment failures are recorded on
note_enrichments.status, never on the note itself (product principle: capture
never blocks on AI; degrade gracefully when the model host is down).
"""

from uuid import UUID

from celery import shared_task
from celery.exceptions import MaxRetriesExceededError

from app.core.db import get_session_factory
from app.core.logging import get_logger
from app.modules.enrichment.service import EnrichmentService
from app.modules.notes.models import Note
from app.providers.base import ProviderError

log = get_logger("enrichment.tasks")


@shared_task(
    name="enrichment.process_note",
    bind=True,
    max_retries=3,
    acks_late=True,
)
def process_note(self, note_id: str) -> None:
    db = get_session_factory()()
    try:
        note = db.get(Note, UUID(note_id))
        if note is None or note.deleted_at is not None or note.status != "ready":
            return
        service = EnrichmentService(db)
        record = service.get_or_create_record(note)
        record.status = "running"
        db.commit()

        service.rechunk(note)
        db.commit()

        try:
            service.embed_pending(note)
            db.commit()
        except ProviderError as exc:
            # Embeddings unavailable (e.g. Ollama down): keyword search still works.
            log.warning("embedding_failed", note_id=note_id, error=str(exc))
            db.rollback()
            _mark_failed(db, note_id, f"embedding: {exc}")
            raise self.retry(exc=exc, countdown=30 * (2**self.request.retries)) from exc

        try:
            service.enrich(note)
            db.commit()
            log.info("enrichment_done", note_id=note_id)
        except ProviderError as exc:
            log.warning("enrichment_failed", note_id=note_id, error=str(exc))
            db.rollback()
            _mark_failed(db, note_id, f"enrichment: {exc}")
            raise self.retry(exc=exc, countdown=30 * (2**self.request.retries)) from exc

    except MaxRetriesExceededError:
        log.error("enrichment_gave_up", note_id=note_id)
    finally:
        db.close()


@shared_task(name="enrichment.reembed_workspace", acks_late=True)
def reembed_workspace(workspace_id: str) -> None:
    """After an embedding-model switch: wipe and regenerate every vector in the
    workspace (mixed embedding spaces make cosine similarity meaningless)."""
    from sqlalchemy import select, update

    from app.modules.enrichment.models import Chunk

    db = get_session_factory()()
    try:
        db.execute(
            update(Chunk).where(Chunk.workspace_id == UUID(workspace_id)).values(
                embedding=None, embedding_model=None
            )
        )
        db.commit()
        note_ids = list(
            db.scalars(
                select(Chunk.note_id).where(Chunk.workspace_id == UUID(workspace_id)).distinct()
            )
        )
        service = EnrichmentService(db)
        done = 0
        for note_id in note_ids:
            note = db.get(Note, note_id)
            if note is None or note.deleted_at is not None:
                continue
            try:
                service.embed_pending(note)
                db.commit()
                done += 1
            except ProviderError as exc:
                db.rollback()
                log.warning("reembed_note_failed", note_id=str(note_id), error=str(exc))
        log.info("reembed_workspace_done", workspace_id=workspace_id, notes=done)
    finally:
        db.close()


def _mark_failed(db, note_id: str, error: str) -> None:
    from app.modules.enrichment.models import NoteEnrichment

    record = db.get(NoteEnrichment, UUID(note_id))
    if record is not None:
        record.status = "failed"
        record.error = error[:2000]
        db.commit()


def enqueue_enrichment(note_id) -> None:
    """Fire-and-forget dispatch, importable from any module without loading Celery tasks."""
    from app.worker import celery_app

    celery_app.send_task("enrichment.process_note", args=[str(note_id)])
