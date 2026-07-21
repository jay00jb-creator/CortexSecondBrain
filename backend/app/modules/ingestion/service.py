import hashlib
import io
import mimetypes
import re
import zipfile
from uuid import UUID

from sqlalchemy.orm import Session

from app.core.audit import write_audit
from app.core.config import get_settings
from app.core.errors import InvalidInputError, NotFoundError, PayloadTooLargeError
from app.core.storage import get_storage
from app.modules.identity.models import User
from app.modules.ingestion.models import IngestionJob
from app.modules.ingestion.url_fetch import UrlFetchError, validate_public_http_url
from app.modules.notes.models import Attachment, Note

ALLOWED_EXTENSIONS = {
    ".md": "markdown",
    ".markdown": "markdown",
    ".txt": "text",
    ".pdf": "pdf",
    ".docx": "docx",
    ".html": "html",
    ".htm": "html",
    ".png": "image",
    ".jpg": "image",
    ".jpeg": "image",
    ".webp": "image",
    ".tiff": "image",
    ".mp3": "audio",
    ".wav": "audio",
    ".m4a": "audio",
    ".ogg": "audio",
    ".flac": "audio",
}

MIME_BY_SOURCE = {
    "markdown": "text/markdown",
    "text": "text/plain",
    "pdf": "application/pdf",
    "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "html": "text/html",
    "image": "application/octet-stream",  # refined per-extension below
    "audio": "application/octet-stream",
}


def _sniff_and_validate(data: bytes, source_type: str) -> None:
    """Verify magic bytes match the claimed type — never trust the extension alone."""
    if source_type == "pdf" and not data.lstrip()[:5].startswith(b"%PDF-"):
        raise InvalidInputError("File does not look like a valid PDF.")
    if source_type == "docx":
        if not data[:2] == b"PK":
            raise InvalidInputError("File does not look like a valid DOCX.")
        try:
            with zipfile.ZipFile(io.BytesIO(data)) as zf:
                if "[Content_Types].xml" not in zf.namelist():
                    raise InvalidInputError("File does not look like a valid DOCX.")
        except zipfile.BadZipFile as exc:
            raise InvalidInputError("File does not look like a valid DOCX.") from exc


def _safe_filename(filename: str) -> str:
    name = filename.replace("\\", "/").split("/")[-1]
    name = re.sub(r"[^\w.\- ]", "_", name).strip() or "upload"
    return name[:200]


class IngestionService:
    def __init__(self, db: Session):
        self.db = db

    def _enqueue(self, job: IngestionJob) -> None:
        # send_task by name: the API process never imports the heavy pipeline module
        from app.worker import celery_app

        celery_app.send_task("ingestion.process_document", args=[str(job.id)])

    def create_from_upload(
        self, workspace_id: UUID, user: User, filename: str, data: bytes
    ) -> dict:
        settings = get_settings()
        if len(data) > settings.max_upload_mb * 1024 * 1024:
            raise PayloadTooLargeError(f"File exceeds the {settings.max_upload_mb}MB upload limit.")
        if not data:
            raise InvalidInputError("Uploaded file is empty.")

        safe_name = _safe_filename(filename)
        extension = "." + safe_name.rsplit(".", 1)[-1].lower() if "." in safe_name else ""
        source_type = ALLOWED_EXTENSIONS.get(extension)
        if source_type is None:
            allowed = ", ".join(sorted(ALLOWED_EXTENSIONS))
            raise InvalidInputError(f"Unsupported file type '{extension}'. Allowed: {allowed}")
        _sniff_and_validate(data, source_type)

        note = Note(
            workspace_id=workspace_id,
            title=safe_name.rsplit(".", 1)[0],
            source_type=source_type,
            status="pending",
            created_by=user.id,
        )
        self.db.add(note)
        self.db.flush()

        attachment = Attachment(
            workspace_id=workspace_id,
            note_id=note.id,
            filename=safe_name,
            mime_type=mimetypes.guess_type(safe_name)[0] or MIME_BY_SOURCE[source_type],
            size_bytes=len(data),
            sha256=hashlib.sha256(data).hexdigest(),
            storage_key="",
        )
        self.db.add(attachment)
        self.db.flush()
        attachment.storage_key = f"ws/{workspace_id}/attachments/{attachment.id}/{safe_name}"
        get_storage().put_bytes(attachment.storage_key, data, attachment.mime_type)

        job = IngestionJob(workspace_id=workspace_id, note_id=note.id)
        self.db.add(job)
        self.db.flush()

        write_audit(
            self.db, action="ingest.upload", workspace_id=workspace_id, user_id=user.id,
            resource_kind="note", resource_id=note.id,
            detail={"filename": safe_name, "size": len(data)},
        )
        self.db.commit()  # commit before enqueue so the worker can see the rows
        self._enqueue(job)
        return {"note_id": note.id, "job_id": job.id}

    def create_from_url(self, workspace_id: UUID, user: User, url: str) -> dict:
        try:
            validate_public_http_url(url)
        except UrlFetchError as exc:
            raise InvalidInputError(str(exc)) from exc

        note = Note(
            workspace_id=workspace_id,
            title=url[:500],
            source_type="url",
            source_url=url,
            status="pending",
            created_by=user.id,
        )
        self.db.add(note)
        self.db.flush()
        job = IngestionJob(workspace_id=workspace_id, note_id=note.id)
        self.db.add(job)
        self.db.flush()
        write_audit(
            self.db, action="ingest.url", workspace_id=workspace_id, user_id=user.id,
            resource_kind="note", resource_id=note.id, detail={"url": url},
        )
        self.db.commit()
        self._enqueue(job)
        return {"note_id": note.id, "job_id": job.id}

    def get_job(self, workspace_id: UUID, job_id: UUID) -> IngestionJob:
        job = self.db.get(IngestionJob, job_id)
        if job is None or job.workspace_id != workspace_id:
            raise NotFoundError("Job not found.")
        return job
