from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.deps import WorkspaceContext, require_role
from app.core.errors import NotFoundError
from app.modules.enrichment.models import NoteEnrichment
from app.modules.enrichment.schemas import EnrichmentOut
from app.modules.notes.repository import NoteRepository

router = APIRouter(tags=["enrichment"])


@router.get("/notes/{note_id}/enrichment", response_model=EnrichmentOut)
def get_enrichment(
    note_id: UUID,
    ctx: Annotated[WorkspaceContext, Depends(require_role("viewer"))],
    db: Annotated[Session, Depends(get_db)],
):
    if NoteRepository(db).get(ctx.workspace.id, note_id) is None:
        raise NotFoundError("Note not found.")
    record = db.get(NoteEnrichment, note_id)
    if record is None:
        raise NotFoundError("No enrichment for this note yet.")
    return record
