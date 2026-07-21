from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.deps import WorkspaceContext, require_role
from app.core.ratelimit import rate_limit
from app.modules.search.schemas import SearchIn, SearchOut
from app.modules.search.service import SearchService

router = APIRouter(tags=["search"])


@router.post(
    "/search",
    response_model=SearchOut,
    dependencies=[Depends(rate_limit("search", per_minute=120))],
)
def search(
    request: SearchIn,
    ctx: Annotated[WorkspaceContext, Depends(require_role("viewer"))],
    db: Annotated[Session, Depends(get_db)],
):
    return SearchService(db).search(ctx.workspace.id, request)
