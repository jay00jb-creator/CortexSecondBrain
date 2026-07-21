from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.deps import WorkspaceContext, get_current_user, require_role
from app.core.ratelimit import rate_limit_ip
from app.modules.identity.models import User
from app.modules.identity.schemas import (
    InviteMemberIn,
    MemberOut,
    MeOut,
    RegisterIn,
    RegisterOut,
    TokenIn,
    TokenOut,
    UpdateMemberIn,
)
from app.modules.identity.service import IdentityService

router = APIRouter(tags=["identity"])


@router.post(
    "/auth/register",
    response_model=RegisterOut,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(rate_limit_ip("auth_register", per_minute=10))],
)
def register(data: RegisterIn, db: Annotated[Session, Depends(get_db)]):
    return IdentityService(db).register(data)


@router.post(
    "/auth/token",
    response_model=TokenOut,
    dependencies=[Depends(rate_limit_ip("auth_token", per_minute=20))],
)
def issue_token(data: TokenIn, db: Annotated[Session, Depends(get_db)]):
    return IdentityService(db).issue_token(data.email, data.password)


@router.get("/me", response_model=MeOut)
def me(
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
):
    return IdentityService(db).me(user)


@router.get("/members", response_model=list[MemberOut])
def list_members(
    ctx: Annotated[WorkspaceContext, Depends(require_role("viewer"))],
    db: Annotated[Session, Depends(get_db)],
):
    return IdentityService(db).list_members(ctx.workspace.id)


@router.post("/members", response_model=MemberOut, status_code=status.HTTP_201_CREATED)
def invite_member(
    data: InviteMemberIn,
    ctx: Annotated[WorkspaceContext, Depends(require_role("admin"))],
    db: Annotated[Session, Depends(get_db)],
):
    return IdentityService(db).invite_member(ctx.workspace.id, ctx.user, data)


@router.patch("/members/{user_id}", response_model=MemberOut)
def update_member(
    user_id: UUID,
    data: UpdateMemberIn,
    ctx: Annotated[WorkspaceContext, Depends(require_role("admin"))],
    db: Annotated[Session, Depends(get_db)],
):
    return IdentityService(db).update_member(ctx.workspace.id, ctx.user, user_id, data)
