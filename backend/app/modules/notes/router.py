from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.deps import WorkspaceContext, require_role
from app.core.ratelimit import rate_limit
from app.modules.notes.repository import NoteFilters
from app.modules.notes.schemas import (
    BulkNotesIn,
    BulkNotesOut,
    CollectionAddNoteIn,
    CollectionCreateIn,
    CollectionOut,
    CollectionUpdateIn,
    CollectionWithCountOut,
    NoteCreateIn,
    NoteListOut,
    NoteOut,
    NoteUpdateIn,
    TagCreateIn,
    TagOut,
    TagUpdateIn,
    TagWithCountOut,
    VersionListOut,
)
from app.modules.notes.service import CollectionsService, NotesService, TagsService

router = APIRouter(tags=["notes"], dependencies=[Depends(rate_limit("default"))])


# --- Notes ---

@router.get("/notes", response_model=NoteListOut)
def list_notes(
    ctx: Annotated[WorkspaceContext, Depends(require_role("viewer"))],
    db: Annotated[Session, Depends(get_db)],
    q: str | None = None,
    tag_id: UUID | None = None,
    collection_id: UUID | None = None,
    source_type: str | None = None,
    status_filter: Annotated[str | None, Query(alias="status")] = None,
    drafts: Annotated[str, Query(pattern="^(include|only|exclude)$")] = "include",
    cursor: str | None = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
):
    filters = NoteFilters(
        q=q, tag_id=tag_id, collection_id=collection_id,
        source_type=source_type, status=status_filter, drafts=drafts,
    )
    return NotesService(db).list(ctx.workspace.id, filters, cursor, limit)


@router.post("/notes", response_model=NoteOut, status_code=status.HTTP_201_CREATED)
def create_note(
    data: NoteCreateIn,
    ctx: Annotated[WorkspaceContext, Depends(require_role("editor"))],
    db: Annotated[Session, Depends(get_db)],
):
    return NotesService(db).create(ctx.workspace.id, ctx.user, data)


@router.post("/notes/bulk", response_model=BulkNotesOut)
def bulk_notes(
    data: BulkNotesIn,
    ctx: Annotated[WorkspaceContext, Depends(require_role("editor"))],
    db: Annotated[Session, Depends(get_db)],
):
    affected = NotesService(db).bulk(ctx.workspace.id, ctx.user, data)
    return BulkNotesOut(affected=affected)


@router.get("/notes/{note_id}", response_model=NoteOut)
def get_note(
    note_id: UUID,
    ctx: Annotated[WorkspaceContext, Depends(require_role("viewer"))],
    db: Annotated[Session, Depends(get_db)],
):
    return NotesService(db).get(ctx.workspace.id, note_id)


@router.patch("/notes/{note_id}", response_model=NoteOut)
def update_note(
    note_id: UUID,
    data: NoteUpdateIn,
    ctx: Annotated[WorkspaceContext, Depends(require_role("editor"))],
    db: Annotated[Session, Depends(get_db)],
):
    return NotesService(db).update(ctx.workspace.id, ctx.user, note_id, data)


@router.delete("/notes/{note_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_note(
    note_id: UUID,
    ctx: Annotated[WorkspaceContext, Depends(require_role("editor"))],
    db: Annotated[Session, Depends(get_db)],
):
    NotesService(db).soft_delete(ctx.workspace.id, ctx.user, note_id)


@router.get("/notes/{note_id}/versions", response_model=VersionListOut)
def note_versions(
    note_id: UUID,
    ctx: Annotated[WorkspaceContext, Depends(require_role("viewer"))],
    db: Annotated[Session, Depends(get_db)],
):
    return NotesService(db).versions(ctx.workspace.id, note_id)


# --- Tags ---

@router.get("/tags")
def list_tags(
    ctx: Annotated[WorkspaceContext, Depends(require_role("viewer"))],
    db: Annotated[Session, Depends(get_db)],
) -> dict:
    return {"items": [TagWithCountOut(**t).model_dump() for t in TagsService(db).list(ctx.workspace.id)]}


@router.post("/tags", response_model=TagOut, status_code=status.HTTP_201_CREATED)
def create_tag(
    data: TagCreateIn,
    ctx: Annotated[WorkspaceContext, Depends(require_role("editor"))],
    db: Annotated[Session, Depends(get_db)],
):
    return TagsService(db).create(ctx.workspace.id, data)


@router.patch("/tags/{tag_id}", response_model=TagOut)
def update_tag(
    tag_id: UUID,
    data: TagUpdateIn,
    ctx: Annotated[WorkspaceContext, Depends(require_role("editor"))],
    db: Annotated[Session, Depends(get_db)],
):
    return TagsService(db).update(ctx.workspace.id, tag_id, data)


@router.delete("/tags/{tag_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_tag(
    tag_id: UUID,
    ctx: Annotated[WorkspaceContext, Depends(require_role("editor"))],
    db: Annotated[Session, Depends(get_db)],
):
    TagsService(db).delete(ctx.workspace.id, tag_id)


# --- Collections ---

@router.get("/collections")
def list_collections(
    ctx: Annotated[WorkspaceContext, Depends(require_role("viewer"))],
    db: Annotated[Session, Depends(get_db)],
) -> dict:
    items = CollectionsService(db).list(ctx.workspace.id)
    return {"items": [CollectionWithCountOut(**c).model_dump() for c in items]}


@router.post("/collections", response_model=CollectionOut, status_code=status.HTTP_201_CREATED)
def create_collection(
    data: CollectionCreateIn,
    ctx: Annotated[WorkspaceContext, Depends(require_role("editor"))],
    db: Annotated[Session, Depends(get_db)],
):
    return CollectionsService(db).create(ctx.workspace.id, data)


@router.get("/collections/{collection_id}", response_model=CollectionOut)
def get_collection(
    collection_id: UUID,
    ctx: Annotated[WorkspaceContext, Depends(require_role("viewer"))],
    db: Annotated[Session, Depends(get_db)],
):
    return CollectionsService(db).get(ctx.workspace.id, collection_id)


@router.patch("/collections/{collection_id}", response_model=CollectionOut)
def update_collection(
    collection_id: UUID,
    data: CollectionUpdateIn,
    ctx: Annotated[WorkspaceContext, Depends(require_role("editor"))],
    db: Annotated[Session, Depends(get_db)],
):
    return CollectionsService(db).update(ctx.workspace.id, collection_id, data)


@router.delete("/collections/{collection_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_collection(
    collection_id: UUID,
    ctx: Annotated[WorkspaceContext, Depends(require_role("editor"))],
    db: Annotated[Session, Depends(get_db)],
):
    CollectionsService(db).delete(ctx.workspace.id, collection_id)


@router.post("/collections/{collection_id}/notes", status_code=status.HTTP_204_NO_CONTENT)
def add_note_to_collection(
    collection_id: UUID,
    data: CollectionAddNoteIn,
    ctx: Annotated[WorkspaceContext, Depends(require_role("editor"))],
    db: Annotated[Session, Depends(get_db)],
):
    CollectionsService(db).add_note(ctx.workspace.id, collection_id, data.note_id)


@router.delete("/collections/{collection_id}/notes/{note_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_note_from_collection(
    collection_id: UUID,
    note_id: UUID,
    ctx: Annotated[WorkspaceContext, Depends(require_role("editor"))],
    db: Annotated[Session, Depends(get_db)],
):
    CollectionsService(db).remove_note(ctx.workspace.id, collection_id, note_id)
