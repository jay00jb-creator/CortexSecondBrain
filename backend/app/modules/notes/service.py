from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy.orm import Session

from app.core.audit import write_audit
from app.core.errors import ConflictError, NotFoundError
from app.core.text import md_to_text
from app.modules.identity.models import User
from app.modules.notes.models import Collection, Note, NoteVersion, Tag
from app.modules.notes.repository import (
    CollectionRepository,
    NoteFilters,
    NoteRepository,
    TagRepository,
)
from app.modules.notes.schemas import (
    AttachmentOut,
    CollectionCreateIn,
    CollectionUpdateIn,
    NoteCreateIn,
    NoteListOut,
    NoteOut,
    NoteSummaryOut,
    NoteUpdateIn,
    TagCreateIn,
    TagUpdateIn,
    VersionListOut,
    VersionOut,
)


def _note_out(note: Note, attachments=None) -> NoteOut:
    out = NoteOut.model_validate(note)
    if attachments is not None:
        out.attachments = [AttachmentOut.model_validate(a) for a in attachments]
    return out


class NotesService:
    def __init__(self, db: Session):
        self.db = db
        self.notes = NoteRepository(db)

    def create(self, workspace_id: UUID, user: User, data: NoteCreateIn) -> NoteOut:
        note = self.notes.add(
            Note(
                workspace_id=workspace_id,
                title=data.title,
                content_md=data.content_md,
                content_text=md_to_text(data.content_md),
                source_type="manual",
                importance=data.importance,
                metadata_=data.metadata,
                status="ready",
                created_by=user.id,
            )
        )
        self.notes.add_version(
            NoteVersion(
                note_id=note.id, version=1, title=note.title, content_md=note.content_md,
                created_by=user.id,
            )
        )
        if data.tag_ids:
            self.notes.set_tags(note, data.tag_ids, workspace_id)
        write_audit(
            self.db, action="note.create", workspace_id=workspace_id, user_id=user.id,
            resource_kind="note", resource_id=note.id,
        )
        # Mutations commit before the response is sent (get_db's teardown commit
        # runs after the response — too late for immediate read-after-write).
        self.db.commit()
        from app.modules.enrichment.tasks import enqueue_enrichment

        enqueue_enrichment(note.id)
        return _note_out(note, [])

    def get(self, workspace_id: UUID, note_id: UUID) -> NoteOut:
        note = self.notes.get(workspace_id, note_id)
        if note is None:
            raise NotFoundError("Note not found.")
        return _note_out(note, self.notes.attachments_for(note.id))

    def list(
        self, workspace_id: UUID, filters: NoteFilters, cursor: str | None, limit: int
    ) -> NoteListOut:
        notes, next_cursor = self.notes.list(workspace_id, filters, cursor, limit)
        return NoteListOut(
            items=[NoteSummaryOut.model_validate(n) for n in notes], next_cursor=next_cursor
        )

    def update(self, workspace_id: UUID, user: User, note_id: UUID, data: NoteUpdateIn) -> NoteOut:
        note = self.notes.get(workspace_id, note_id)
        if note is None:
            raise NotFoundError("Note not found.")

        content_changed = False
        published = False
        if data.is_draft is not None and data.is_draft != note.is_draft:
            published = note.is_draft and not data.is_draft
            note.is_draft = data.is_draft
        if data.title is not None and data.title != note.title:
            note.title = data.title
            content_changed = True
        if data.content_md is not None and data.content_md != note.content_md:
            note.content_md = data.content_md
            note.content_text = md_to_text(data.content_md)
            content_changed = True
        if data.importance is not None:
            note.importance = data.importance
        if data.metadata is not None:
            note.metadata_ = data.metadata
        if data.tag_ids is not None:
            self.notes.set_tags(note, data.tag_ids, workspace_id)

        if content_changed:
            next_version = self.notes.latest_version_number(note.id) + 1
            self.notes.add_version(
                NoteVersion(
                    note_id=note.id, version=next_version, title=note.title,
                    content_md=note.content_md, created_by=user.id,
                )
            )
        write_audit(
            self.db, action="note.update", workspace_id=workspace_id, user_id=user.id,
            resource_kind="note", resource_id=note.id,
        )
        self.db.commit()
        # Publishing a draft makes it part of the searchable knowledge base
        if content_changed or published:
            from app.modules.enrichment.tasks import enqueue_enrichment

            enqueue_enrichment(note.id)
        return _note_out(note, self.notes.attachments_for(note.id))

    def soft_delete(self, workspace_id: UUID, user: User, note_id: UUID) -> None:
        note = self.notes.get(workspace_id, note_id)
        if note is None:
            raise NotFoundError("Note not found.")
        note.deleted_at = datetime.now(UTC)
        write_audit(
            self.db, action="note.delete", workspace_id=workspace_id, user_id=user.id,
            resource_kind="note", resource_id=note.id,
        )
        self.db.commit()

    def bulk(self, workspace_id: UUID, user: User, data) -> int:
        """Apply one operation to many notes atomically. Unknown/foreign note ids
        are skipped, not errors — the UI may hold a slightly stale list."""
        from app.core.errors import InvalidInputError
        from app.modules.notes.models import NoteTag
        from app.modules.notes.repository import CollectionRepository, TagRepository

        if data.action in ("add_tag", "remove_tag"):
            if data.tag_id is None:
                raise InvalidInputError("tag_id is required for tag actions.")
            if TagRepository(self.db).get(workspace_id, data.tag_id) is None:
                raise NotFoundError("Tag not found.")
        collections = CollectionRepository(self.db)
        if data.action in ("add_to_collection", "remove_from_collection"):
            if data.collection_id is None:
                raise InvalidInputError("collection_id is required for collection actions.")
            if collections.get(workspace_id, data.collection_id) is None:
                raise NotFoundError("Collection not found.")
        if data.action == "set_importance" and data.importance is None:
            raise InvalidInputError("importance is required for set_importance.")

        published_ids = []
        affected = 0
        for note_id in dict.fromkeys(data.note_ids):  # dedupe, keep order
            note = self.notes.get(workspace_id, note_id)
            if note is None:
                continue
            if data.action == "delete":
                note.deleted_at = datetime.now(UTC)
            elif data.action == "publish":
                if note.is_draft:
                    note.is_draft = False
                    published_ids.append(note.id)
            elif data.action == "add_tag":
                if self.db.get(NoteTag, (note.id, data.tag_id)) is None:
                    self.db.add(NoteTag(note_id=note.id, tag_id=data.tag_id, source="user"))
            elif data.action == "remove_tag":
                link = self.db.get(NoteTag, (note.id, data.tag_id))
                if link is not None:
                    self.db.delete(link)
            elif data.action == "add_to_collection":
                collections.add_note(data.collection_id, note.id)
            elif data.action == "remove_from_collection":
                collections.remove_note(data.collection_id, note.id)
            elif data.action == "set_importance":
                note.importance = data.importance
            affected += 1

        write_audit(
            self.db, action=f"note.bulk_{data.action}", workspace_id=workspace_id,
            user_id=user.id, detail={"count": affected},
        )
        self.db.commit()
        # Published drafts join the knowledge base → enrich them now
        from app.modules.enrichment.tasks import enqueue_enrichment

        for note_id in published_ids:
            enqueue_enrichment(note_id)
        return affected

    def versions(self, workspace_id: UUID, note_id: UUID) -> VersionListOut:
        note = self.notes.get(workspace_id, note_id)
        if note is None:
            raise NotFoundError("Note not found.")
        return VersionListOut(items=[VersionOut.model_validate(v) for v in self.notes.versions(note.id)])


class TagsService:
    def __init__(self, db: Session):
        self.db = db
        self.tags = TagRepository(db)

    def list(self, workspace_id: UUID):
        return [
            {"id": t.id, "name": t.name, "color": t.color, "note_count": count}
            for t, count in self.tags.list_with_counts(workspace_id)
        ]

    def create(self, workspace_id: UUID, data: TagCreateIn) -> Tag:
        if self.tags.get_by_name(workspace_id, data.name) is not None:
            raise ConflictError("A tag with this name already exists.")
        tag = self.tags.add(Tag(workspace_id=workspace_id, name=data.name, color=data.color))
        self.db.commit()
        return tag

    def update(self, workspace_id: UUID, tag_id: UUID, data: TagUpdateIn) -> Tag:
        tag = self.tags.get(workspace_id, tag_id)
        if tag is None:
            raise NotFoundError("Tag not found.")
        if data.name is not None:
            existing = self.tags.get_by_name(workspace_id, data.name)
            if existing is not None and existing.id != tag.id:
                raise ConflictError("A tag with this name already exists.")
            tag.name = data.name
        if data.color is not None:
            tag.color = data.color
        self.db.commit()
        return tag

    def delete(self, workspace_id: UUID, tag_id: UUID) -> None:
        tag = self.tags.get(workspace_id, tag_id)
        if tag is None:
            raise NotFoundError("Tag not found.")
        self.tags.delete(tag)
        self.db.commit()


class CollectionsService:
    def __init__(self, db: Session):
        self.db = db
        self.collections = CollectionRepository(db)
        self.notes = NoteRepository(db)

    def list(self, workspace_id: UUID):
        return [
            {
                "id": c.id, "name": c.name, "description": c.description,
                "icon": c.icon, "note_count": count,
            }
            for c, count in self.collections.list_with_counts(workspace_id)
        ]

    def create(self, workspace_id: UUID, data: CollectionCreateIn) -> Collection:
        collection = self.collections.add(
            Collection(
                workspace_id=workspace_id, name=data.name,
                description=data.description, icon=data.icon,
            )
        )
        self.db.commit()
        return collection

    def get(self, workspace_id: UUID, collection_id: UUID) -> Collection:
        collection = self.collections.get(workspace_id, collection_id)
        if collection is None:
            raise NotFoundError("Collection not found.")
        return collection

    def update(self, workspace_id: UUID, collection_id: UUID, data: CollectionUpdateIn) -> Collection:
        collection = self.get(workspace_id, collection_id)
        if data.name is not None:
            collection.name = data.name
        if data.description is not None:
            collection.description = data.description
        if data.icon is not None:
            collection.icon = data.icon
        self.db.commit()
        return collection

    def delete(self, workspace_id: UUID, collection_id: UUID) -> None:
        self.collections.delete(self.get(workspace_id, collection_id))
        self.db.commit()

    def add_note(self, workspace_id: UUID, collection_id: UUID, note_id: UUID) -> None:
        self.get(workspace_id, collection_id)
        if self.notes.get(workspace_id, note_id) is None:
            raise NotFoundError("Note not found.")
        self.collections.add_note(collection_id, note_id)
        self.db.commit()

    def remove_note(self, workspace_id: UUID, collection_id: UUID, note_id: UUID) -> None:
        self.get(workspace_id, collection_id)
        self.collections.remove_note(collection_id, note_id)
        self.db.commit()
