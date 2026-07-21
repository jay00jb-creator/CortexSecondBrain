from __future__ import annotations

import base64
from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from sqlalchemy import func, select, text, tuple_
from sqlalchemy.orm import Session

from app.core.errors import InvalidInputError
from app.modules.notes.models import (
    Attachment,
    Collection,
    CollectionNote,
    Note,
    NoteTag,
    NoteVersion,
    Tag,
)


def encode_cursor(created_at: datetime, note_id: UUID) -> str:
    raw = f"{created_at.isoformat()}|{note_id}"
    return base64.urlsafe_b64encode(raw.encode()).decode()


def decode_cursor(cursor: str) -> tuple[datetime, UUID]:
    try:
        raw = base64.urlsafe_b64decode(cursor.encode()).decode()
        ts, note_id = raw.split("|", 1)
        return datetime.fromisoformat(ts), UUID(note_id)
    except Exception as exc:
        raise InvalidInputError("Invalid pagination cursor.") from exc


@dataclass
class NoteFilters:
    q: str | None = None
    tag_id: UUID | None = None
    collection_id: UUID | None = None
    source_type: str | None = None
    status: str | None = None
    drafts: str = "include"  # include | only | exclude


class NoteRepository:
    def __init__(self, db: Session):
        self.db = db

    def get(self, workspace_id: UUID, note_id: UUID) -> Note | None:
        note = self.db.get(Note, note_id)
        if note is None or note.workspace_id != workspace_id or note.deleted_at is not None:
            return None
        return note

    def add(self, note: Note) -> Note:
        self.db.add(note)
        self.db.flush()
        return note

    def list(
        self, workspace_id: UUID, filters: NoteFilters, cursor: str | None, limit: int
    ) -> tuple[list[Note], str | None]:
        stmt = (
            select(Note)
            .where(Note.workspace_id == workspace_id, Note.deleted_at.is_(None))
            .order_by(Note.created_at.desc(), Note.id.desc())
            .limit(limit + 1)
        )
        if filters.q:
            stmt = stmt.where(
                text("notes.tsv @@ websearch_to_tsquery('english', :q)").bindparams(q=filters.q)
            )
        if filters.source_type:
            stmt = stmt.where(Note.source_type == filters.source_type)
        if filters.status:
            stmt = stmt.where(Note.status == filters.status)
        if filters.drafts == "only":
            stmt = stmt.where(Note.is_draft.is_(True))
        elif filters.drafts == "exclude":
            stmt = stmt.where(Note.is_draft.is_(False))
        if filters.tag_id:
            stmt = stmt.join(NoteTag, NoteTag.note_id == Note.id).where(NoteTag.tag_id == filters.tag_id)
        if filters.collection_id:
            stmt = stmt.join(CollectionNote, CollectionNote.note_id == Note.id).where(
                CollectionNote.collection_id == filters.collection_id
            )
        if cursor:
            ts, nid = decode_cursor(cursor)
            stmt = stmt.where(tuple_(Note.created_at, Note.id) < (ts, nid))

        notes = list(self.db.scalars(stmt).unique())
        next_cursor = None
        if len(notes) > limit:
            notes = notes[:limit]
            last = notes[-1]
            next_cursor = encode_cursor(last.created_at, last.id)
        return notes, next_cursor

    def latest_version_number(self, note_id: UUID) -> int:
        return (
            self.db.scalar(select(func.max(NoteVersion.version)).where(NoteVersion.note_id == note_id))
            or 0
        )

    def add_version(self, version: NoteVersion) -> None:
        self.db.add(version)

    def versions(self, note_id: UUID) -> list[NoteVersion]:
        return list(
            self.db.scalars(
                select(NoteVersion)
                .where(NoteVersion.note_id == note_id)
                .order_by(NoteVersion.version.desc())
            )
        )

    def set_tags(self, note: Note, tag_ids: list[UUID], workspace_id: UUID) -> None:
        valid_ids = set(
            self.db.scalars(
                select(Tag.id).where(Tag.workspace_id == workspace_id, Tag.id.in_(tag_ids))
            )
        )
        if len(valid_ids) != len(set(tag_ids)):
            raise InvalidInputError("One or more tag ids do not exist in this workspace.")
        self.db.query(NoteTag).filter(NoteTag.note_id == note.id).delete()
        for tag_id in valid_ids:
            self.db.add(NoteTag(note_id=note.id, tag_id=tag_id, source="user"))
        self.db.flush()
        self.db.refresh(note)

    def attachments_for(self, note_id: UUID) -> list[Attachment]:
        return list(self.db.scalars(select(Attachment).where(Attachment.note_id == note_id)))


class TagRepository:
    def __init__(self, db: Session):
        self.db = db

    def get(self, workspace_id: UUID, tag_id: UUID) -> Tag | None:
        tag = self.db.get(Tag, tag_id)
        return tag if tag and tag.workspace_id == workspace_id else None

    def get_by_name(self, workspace_id: UUID, name: str) -> Tag | None:
        return self.db.scalar(select(Tag).where(Tag.workspace_id == workspace_id, Tag.name == name))

    def add(self, tag: Tag) -> Tag:
        self.db.add(tag)
        self.db.flush()
        return tag

    def delete(self, tag: Tag) -> None:
        self.db.delete(tag)

    def list_with_counts(self, workspace_id: UUID) -> list[tuple[Tag, int]]:
        rows = self.db.execute(
            select(Tag, func.count(NoteTag.note_id))
            .outerjoin(NoteTag, NoteTag.tag_id == Tag.id)
            .where(Tag.workspace_id == workspace_id)
            .group_by(Tag.id)
            .order_by(Tag.name)
        )
        return [(t, c) for t, c in rows]


class CollectionRepository:
    def __init__(self, db: Session):
        self.db = db

    def get(self, workspace_id: UUID, collection_id: UUID) -> Collection | None:
        collection = self.db.get(Collection, collection_id)
        return collection if collection and collection.workspace_id == workspace_id else None

    def add(self, collection: Collection) -> Collection:
        self.db.add(collection)
        self.db.flush()
        return collection

    def delete(self, collection: Collection) -> None:
        self.db.delete(collection)

    def list_with_counts(self, workspace_id: UUID) -> list[tuple[Collection, int]]:
        rows = self.db.execute(
            select(Collection, func.count(CollectionNote.note_id))
            .outerjoin(CollectionNote, CollectionNote.collection_id == Collection.id)
            .where(Collection.workspace_id == workspace_id)
            .group_by(Collection.id)
            .order_by(Collection.name)
        )
        return [(c, n) for c, n in rows]

    def add_note(self, collection_id: UUID, note_id: UUID) -> None:
        exists = self.db.get(CollectionNote, (collection_id, note_id))
        if exists is None:
            self.db.add(CollectionNote(collection_id=collection_id, note_id=note_id))

    def remove_note(self, collection_id: UUID, note_id: UUID) -> None:
        link = self.db.get(CollectionNote, (collection_id, note_id))
        if link is not None:
            self.db.delete(link)
