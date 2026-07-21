from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.deps import WorkspaceContext, require_role
from app.core.errors import InvalidInputError
from app.modules.aiconfig.schemas import (
    AIModelsOut,
    AISettingsIn,
    AISettingsOut,
    AITestIn,
    AITestOut,
)
from app.modules.aiconfig.service import AIConfigService

router = APIRouter(tags=["ai-settings"])


@router.get("/ai/settings", response_model=AISettingsOut)
def get_ai_settings(
    ctx: Annotated[WorkspaceContext, Depends(require_role("viewer"))],
    db: Annotated[Session, Depends(get_db)],
):
    return AIConfigService(db).get(ctx.workspace)


@router.patch("/ai/settings", response_model=AISettingsOut)
def update_ai_settings(
    data: AISettingsIn,
    ctx: Annotated[WorkspaceContext, Depends(require_role("admin"))],
    db: Annotated[Session, Depends(get_db)],
):
    try:
        return AIConfigService(db).update(ctx.workspace, ctx.user, data)
    except ValueError as exc:
        raise InvalidInputError(str(exc)) from exc


@router.get("/ai/models", response_model=AIModelsOut)
def list_ai_models(
    ctx: Annotated[WorkspaceContext, Depends(require_role("viewer"))],
    db: Annotated[Session, Depends(get_db)],
    base_url: str | None = None,
):
    return AIConfigService(db).list_models(ctx.workspace, base_url)


@router.post("/ai/test", response_model=AITestOut)
def test_ai_model(
    data: AITestIn,
    ctx: Annotated[WorkspaceContext, Depends(require_role("admin"))],
    db: Annotated[Session, Depends(get_db)],
):
    try:
        return AIConfigService(db).test(ctx.workspace, data)
    except ValueError as exc:
        raise InvalidInputError(str(exc)) from exc
