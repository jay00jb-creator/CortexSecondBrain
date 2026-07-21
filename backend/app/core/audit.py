from uuid import UUID

from fastapi import Request
from sqlalchemy.orm import Session

from app.core.models import AuditLog


def write_audit(
    db: Session,
    *,
    action: str,
    workspace_id: UUID | None = None,
    user_id: UUID | None = None,
    resource_kind: str | None = None,
    resource_id: UUID | None = None,
    detail: dict | None = None,
    request: Request | None = None,
) -> None:
    db.add(
        AuditLog(
            workspace_id=workspace_id,
            user_id=user_id,
            action=action,
            resource_kind=resource_kind,
            resource_id=resource_id,
            ip=request.client.host if request and request.client else None,
            user_agent=request.headers.get("user-agent") if request else None,
            detail=detail,
        )
    )
