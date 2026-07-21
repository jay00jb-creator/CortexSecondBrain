"""Celery ingestion pipeline: extract → clean → finalize.

One task processes a document through idempotent, checkpointed stages. A retry
resumes at the first stage not yet marked done (checkpoints live in
ingestion_jobs.stages). ExtractionError / UrlFetchError are permanent — no retry.
"""

import json
from uuid import UUID

from celery import shared_task
from sqlalchemy.orm.attributes import flag_modified

from app.core.db import get_session_factory
from app.core.logging import get_logger
from app.core.models import UsageEvent
from app.core.redis import get_redis
from app.core.storage import get_storage
from app.core.text import md_to_text
from app.modules.ingestion.cleaning import clean_markdown, derive_title
from app.modules.ingestion.extractors import ExtractionError, get_extractor
from app.modules.ingestion.models import IngestionJob
from app.modules.ingestion.url_fetch import UrlFetchError, fetch_url
from app.modules.notes.models import Attachment, Note, NoteVersion

log = get_logger("ingestion")

STAGES = ("extract", "clean", "finalize")


def _publish_event(workspace_id: UUID, payload: dict) -> None:
    try:
        get_redis().publish(f"ws:{workspace_id}:events", json.dumps(payload, default=str))
    except Exception:  # noqa: BLE001 — events are best-effort, never fail the pipeline
        log.warning("event_publish_failed", workspace_id=str(workspace_id))


def _load_source_bytes(db, note: Note) -> tuple[bytes, str | None]:
    """Returns (raw bytes, filename)."""
    if note.source_type == "url":
        body, final_url = fetch_url(note.source_url)
        return body, None
    attachment = (
        db.query(Attachment).filter(Attachment.note_id == note.id).order_by(Attachment.created_at).first()
    )
    if attachment is None:
        raise ExtractionError("No attachment found for this note.")
    return get_storage().get_bytes(attachment.storage_key), attachment.filename


@shared_task(
    name="ingestion.process_document",
    bind=True,
    max_retries=3,
    acks_late=True,
)
def process_document(self, job_id: str) -> None:
    session_factory = get_session_factory()
    db = session_factory()
    try:
        job = db.get(IngestionJob, UUID(job_id))
        if job is None or job.status == "completed":
            return
        note = db.get(Note, job.note_id)
        if note is None:
            job.status = "failed"
            job.error = "Note no longer exists."
            db.commit()
            return

        job.status = "running"
        job.attempts += 1
        note.status = "processing"
        db.commit()

        def checkpoint(stage: str) -> None:
            job.stages = {**(job.stages or {}), stage: "done"}
            flag_modified(job, "stages")
            db.commit()
            _publish_event(job.workspace_id, {"type": "job.stage", "job_id": job_id, "stage": stage})

        stages = job.stages or {}

        if stages.get("extract") != "done":
            data, filename = _load_source_bytes(db, note)
            result = get_extractor(note.source_type).extract(data, filename)
            note.content_md = result.markdown
            if result.title:
                note.title = result.title[:500]
            checkpoint("extract")

        if (job.stages or {}).get("clean") != "done":
            note.content_md = clean_markdown(note.content_md)
            note.title = derive_title(note.content_md, fallback=note.title)
            checkpoint("clean")

        if (job.stages or {}).get("finalize") != "done":
            note.content_text = md_to_text(note.content_md)
            note.status = "ready"
            db.add(
                NoteVersion(
                    note_id=note.id, version=1, title=note.title, content_md=note.content_md
                )
            )
            db.add(
                UsageEvent(workspace_id=job.workspace_id, kind="ingested_docs", quantity=1,
                           detail={"source_type": note.source_type})
            )
            job.status = "completed"
            checkpoint("finalize")
            _publish_event(
                job.workspace_id,
                {"type": "job.completed", "job_id": job_id, "note_id": str(note.id)},
            )
            log.info("ingestion_completed", job_id=job_id, note_id=str(note.id))
            # Capture is done — AI enrichment continues as its own decoupled task.
            from app.modules.enrichment.tasks import enqueue_enrichment

            enqueue_enrichment(note.id)

    except (ExtractionError, UrlFetchError) as exc:
        # Permanent failure — retrying cannot succeed.
        db.rollback()
        _mark_failed(db, job_id, str(exc))
    except Exception as exc:  # noqa: BLE001 — transient (network, S3, DB): retry with backoff
        db.rollback()
        if self.request.retries >= self.max_retries:
            _mark_failed(db, job_id, f"Failed after {self.max_retries} retries: {exc}")
        else:
            db.close()
            raise self.retry(exc=exc, countdown=5 * (2**self.request.retries)) from exc
    finally:
        db.close()


def _mark_failed(db, job_id: str, error: str) -> None:
    job = db.get(IngestionJob, UUID(job_id))
    if job is None:
        return
    job.status = "failed"
    job.error = error[:2000]
    note = db.get(Note, job.note_id) if job.note_id else None
    if note is not None:
        note.status = "failed"
    db.commit()
    _publish_event(job.workspace_id, {"type": "job.failed", "job_id": job_id, "error": error[:500]})
    log.warning("ingestion_failed", job_id=job_id, error=error)
