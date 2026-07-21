from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class TagOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    color: str | None = None


class TagWithCountOut(TagOut):
    note_count: int = 0


class TagCreateIn(BaseModel):
    name: str = Field(min_length=1, max_length=64)
    color: str | None = Field(default=None, max_length=16)


class TagUpdateIn(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=64)
    color: str | None = Field(default=None, max_length=16)


class NoteCreateIn(BaseModel):
    title: str = Field(min_length=1, max_length=500)
    content_md: str = Field(default="", max_length=2_000_000)
    importance: int = Field(default=3, ge=1, le=5)
    metadata: dict[str, Any] = Field(default_factory=dict)
    tag_ids: list[UUID] = Field(default_factory=list)


class NoteUpdateIn(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=500)
    content_md: str | None = Field(default=None, max_length=2_000_000)
    importance: int | None = Field(default=None, ge=1, le=5)
    metadata: dict[str, Any] | None = None
    tag_ids: list[UUID] | None = None
    is_draft: bool | None = None  # set false to publish an agent draft


class NoteSummaryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    title: str
    source_type: str
    status: str
    importance: int
    is_draft: bool = False
    created_at: datetime
    updated_at: datetime
    tags: list[TagOut] = []


class AttachmentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    filename: str
    mime_type: str
    size_bytes: int


class NoteOut(NoteSummaryOut):
    content_md: str
    source_url: str | None = None
    metadata: dict[str, Any] = Field(default_factory=dict, validation_alias="metadata_")
    attachments: list[AttachmentOut] = []


class NoteListOut(BaseModel):
    items: list[NoteSummaryOut]
    next_cursor: str | None = None


class VersionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    version: int
    title: str
    created_at: datetime


class VersionListOut(BaseModel):
    items: list[VersionOut]


class CollectionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    description: str | None = None
    icon: str | None = None


class CollectionWithCountOut(CollectionOut):
    note_count: int = 0


class CollectionCreateIn(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    description: str | None = Field(default=None, max_length=2000)
    icon: str | None = Field(default=None, max_length=16)


class CollectionUpdateIn(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    description: str | None = Field(default=None, max_length=2000)
    icon: str | None = Field(default=None, max_length=16)


class CollectionAddNoteIn(BaseModel):
    note_id: UUID


BULK_ACTIONS = (
    "delete",
    "publish",
    "add_tag",
    "remove_tag",
    "add_to_collection",
    "remove_from_collection",
    "set_importance",
)


class BulkNotesIn(BaseModel):
    note_ids: list[UUID] = Field(min_length=1, max_length=100)
    action: str = Field(pattern=f"^({'|'.join(BULK_ACTIONS)})$")
    tag_id: UUID | None = None
    collection_id: UUID | None = None
    importance: int | None = Field(default=None, ge=1, le=5)


class BulkNotesOut(BaseModel):
    affected: int


class ItemsOut(BaseModel):
    items: list
