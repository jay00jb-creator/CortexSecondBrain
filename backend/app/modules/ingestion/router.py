from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, UploadFile, status
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, ConfigDict, HttpUrl
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.db import get_db
from app.core.deps import WorkspaceContext, require_role
from app.core.errors import NotFoundError, PayloadTooLargeError
from app.core.ratelimit import rate_limit
from app.core.redis import get_redis
from app.core.storage import get_storage
from app.modules.ingestion.service import IngestionService
from app.modules.notes.models import Attachment

router = APIRouter(tags=["ingestion"])


class IngestAcceptedOut(BaseModel):
    note_id: UUID
    job_id: UUID


class IngestUrlIn(BaseModel):
    url: HttpUrl


class JobOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    note_id: UUID | None
    status: str
    stages: dict
    error: str | None
    attempts: int


@router.post(
    "/ingest/upload",
    response_model=IngestAcceptedOut,
    status_code=status.HTTP_202_ACCEPTED,
    dependencies=[Depends(rate_limit("ingest", per_minute=30))],
)
def ingest_upload(
    file: UploadFile,
    ctx: Annotated[WorkspaceContext, Depends(require_role("editor"))],
    db: Annotated[Session, Depends(get_db)],
):
    max_bytes = get_settings().max_upload_mb * 1024 * 1024
    # Read at most limit+1 bytes: oversized uploads are rejected without
    # buffering the whole body in memory first.
    data = file.file.read(max_bytes + 1)
    if len(data) > max_bytes:
        raise PayloadTooLargeError(
            f"File exceeds the {get_settings().max_upload_mb}MB upload limit."
        )
    return IngestionService(db).create_from_upload(
        ctx.workspace.id, ctx.user, file.filename or "upload", data
    )


@router.post(
    "/ingest/url",
    response_model=IngestAcceptedOut,
    status_code=status.HTTP_202_ACCEPTED,
    dependencies=[Depends(rate_limit("ingest", per_minute=30))],
)
def ingest_url(
    data: IngestUrlIn,
    ctx: Annotated[WorkspaceContext, Depends(require_role("editor"))],
    db: Annotated[Session, Depends(get_db)],
):
    return IngestionService(db).create_from_url(ctx.workspace.id, ctx.user, str(data.url))


@router.get("/jobs/{job_id}", response_model=JobOut)
def get_job(
    job_id: UUID,
    ctx: Annotated[WorkspaceContext, Depends(require_role("viewer"))],
    db: Annotated[Session, Depends(get_db)],
):
    return IngestionService(db).get_job(ctx.workspace.id, job_id)


@router.get("/attachments/{attachment_id}/download")
def download_attachment(
    attachment_id: UUID,
    ctx: Annotated[WorkspaceContext, Depends(require_role("viewer"))],
    db: Annotated[Session, Depends(get_db)],
):
    attachment = db.get(Attachment, attachment_id)
    if attachment is None or attachment.workspace_id != ctx.workspace.id:
        raise NotFoundError("Attachment not found.")
    chunks, content_type, content_length = get_storage().stream(attachment.storage_key)
    headers = {"Content-Disposition": f'attachment; filename="{attachment.filename}"'}
    if content_length:
        headers["Content-Length"] = str(content_length)
    return StreamingResponse(chunks, media_type=content_type, headers=headers)


@router.get("/events")
def workspace_events(
    ctx: Annotated[WorkspaceContext, Depends(require_role("viewer"))],
):
    """Server-sent events stream of ingestion updates for the workspace."""
    channel = f"ws:{ctx.workspace.id}:events"

    def stream():
        pubsub = get_redis().pubsub()
        pubsub.subscribe(channel)
        idle = 0
        try:
            while True:
                message = pubsub.get_message(ignore_subscribe_messages=True, timeout=1.0)
                if message is not None:
                    yield f"data: {message['data']}\n\n"
                    idle = 0
                else:
                    idle += 1
                    if idle >= 15:  # heartbeat comment keeps proxies from closing the stream
                        yield ": keepalive\n\n"
                        idle = 0
        finally:
            pubsub.close()

    return StreamingResponse(stream(), media_type="text/event-stream")
