"""Request-scoped dependencies: current user, workspace context, RBAC."""

from dataclasses import dataclass
from typing import Annotated
from uuid import UUID

import jwt as pyjwt
from fastapi import Depends, Header
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.errors import ForbiddenError, UnauthorizedError
from app.core.security import decode_access_token
from app.modules.identity.models import Membership, User, Workspace

_bearer = HTTPBearer(auto_error=False)

ROLE_ORDER = {"viewer": 0, "editor": 1, "admin": 2, "owner": 3}


def get_current_user(
    db: Annotated[Session, Depends(get_db)],
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)],
) -> User:
    if credentials is None:
        raise UnauthorizedError("Missing bearer token.")
    try:
        user_id = decode_access_token(credentials.credentials)
    except (pyjwt.InvalidTokenError, ValueError) as exc:
        raise UnauthorizedError("Invalid or expired token.") from exc
    user = db.get(User, user_id)
    if user is None:
        raise UnauthorizedError("User no longer exists.")
    return user


@dataclass
class WorkspaceContext:
    user: User
    workspace: Workspace
    role: str

    def has_role(self, minimum: str) -> bool:
        return ROLE_ORDER[self.role] >= ROLE_ORDER[minimum]


def get_workspace_context(
    db: Annotated[Session, Depends(get_db)],
    user: Annotated[User, Depends(get_current_user)],
    x_workspace_id: Annotated[UUID | None, Header()] = None,
) -> WorkspaceContext:
    if x_workspace_id is None:
        raise UnauthorizedError("Missing X-Workspace-Id header.")
    membership = db.get(Membership, (x_workspace_id, user.id))
    if membership is None:
        raise ForbiddenError("You are not a member of this workspace.")
    workspace = db.get(Workspace, x_workspace_id)
    if workspace is None:
        raise ForbiddenError("Workspace not found.")
    return WorkspaceContext(user=user, workspace=workspace, role=membership.role)


def require_role(minimum: str):
    """Dependency factory: require_role('editor') → WorkspaceContext or 403."""

    def dependency(
        ctx: Annotated[WorkspaceContext, Depends(get_workspace_context)],
    ) -> WorkspaceContext:
        if not ctx.has_role(minimum):
            raise ForbiddenError(f"This action requires the '{minimum}' role or higher.")
        return ctx

    return dependency
