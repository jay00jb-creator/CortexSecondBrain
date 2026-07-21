from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, status
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.deps import WorkspaceContext, require_role
from app.core.ratelimit import rate_limit
from app.modules.agents.runtime import AgentRuntime
from app.modules.agents.schemas import (
    AgentCreateIn,
    AgentListOut,
    AgentOut,
    AgentRunIn,
    AgentRunOut,
    AgentUpdateIn,
)
from app.modules.agents.service import AgentsService
from app.modules.agents.tools import TOOL_CATALOG

router = APIRouter(tags=["agents"])


@router.get("/agents", response_model=AgentListOut)
def list_agents(
    ctx: Annotated[WorkspaceContext, Depends(require_role("viewer"))],
    db: Annotated[Session, Depends(get_db)],
):
    agents = AgentsService(db).list(ctx.workspace.id)
    return AgentListOut(
        items=[AgentOut.model_validate(a) for a in agents], tool_catalog=TOOL_CATALOG
    )


@router.post("/agents", response_model=AgentOut, status_code=status.HTTP_201_CREATED)
def create_agent(
    data: AgentCreateIn,
    ctx: Annotated[WorkspaceContext, Depends(require_role("editor"))],
    db: Annotated[Session, Depends(get_db)],
):
    return AgentsService(db).create(ctx.workspace.id, ctx.user, data)


@router.get("/agents/runs", response_model=list[AgentRunOut])
def recent_runs(
    ctx: Annotated[WorkspaceContext, Depends(require_role("viewer"))],
    db: Annotated[Session, Depends(get_db)],
):
    return AgentsService(db).recent_runs(ctx.workspace.id)


@router.get("/agents/{agent_id}", response_model=AgentOut)
def get_agent(
    agent_id: UUID,
    ctx: Annotated[WorkspaceContext, Depends(require_role("viewer"))],
    db: Annotated[Session, Depends(get_db)],
):
    return AgentsService(db).get(ctx.workspace.id, agent_id)


@router.patch("/agents/{agent_id}", response_model=AgentOut)
def update_agent(
    agent_id: UUID,
    data: AgentUpdateIn,
    ctx: Annotated[WorkspaceContext, Depends(require_role("editor"))],
    db: Annotated[Session, Depends(get_db)],
):
    return AgentsService(db).update(ctx.workspace.id, ctx.user, agent_id, data)


@router.delete("/agents/{agent_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_agent(
    agent_id: UUID,
    ctx: Annotated[WorkspaceContext, Depends(require_role("editor"))],
    db: Annotated[Session, Depends(get_db)],
):
    AgentsService(db).delete(ctx.workspace.id, ctx.user, agent_id)


@router.post(
    "/agents/{agent_id}/run",
    dependencies=[Depends(rate_limit("agent_run", per_minute=10))],
)
def run_agent(
    agent_id: UUID,
    data: AgentRunIn,
    ctx: Annotated[WorkspaceContext, Depends(require_role("viewer"))],
    db: Annotated[Session, Depends(get_db)],
):
    """Streams the agent run as SSE: run_start, tool_call/tool_result, task events,
    delta, citation, draft_created, run_end."""
    agent = AgentsService(db).get(ctx.workspace.id, agent_id)
    stream = AgentRuntime(db).stream_run(
        agent, ctx.user.id, data.input, conversation_id=data.conversation_id
    )
    return StreamingResponse(
        stream,
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )
