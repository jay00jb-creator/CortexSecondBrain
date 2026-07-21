from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, status
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.deps import WorkspaceContext, require_role
from app.core.ratelimit import rate_limit
from app.modules.chat.schemas import (
    ConversationCreateIn,
    ConversationDetailOut,
    ConversationListOut,
    ConversationOut,
    SendMessageIn,
)
from app.modules.chat.service import ChatService

router = APIRouter(tags=["chat"])


@router.post("/conversations", response_model=ConversationOut, status_code=status.HTTP_201_CREATED)
def create_conversation(
    data: ConversationCreateIn,
    ctx: Annotated[WorkspaceContext, Depends(require_role("viewer"))],
    db: Annotated[Session, Depends(get_db)],
):
    if data.agent_id is not None:
        from app.modules.agents.service import AgentsService

        AgentsService(db).get(ctx.workspace.id, data.agent_id)  # 404 if not in workspace
    return ChatService(db).create(ctx.workspace.id, ctx.user.id, data.title, data.agent_id)


@router.get("/conversations", response_model=ConversationListOut)
def list_conversations(
    ctx: Annotated[WorkspaceContext, Depends(require_role("viewer"))],
    db: Annotated[Session, Depends(get_db)],
):
    return ChatService(db).list(ctx.workspace.id, ctx.user.id)


@router.get("/conversations/{conversation_id}", response_model=ConversationDetailOut)
def get_conversation(
    conversation_id: UUID,
    ctx: Annotated[WorkspaceContext, Depends(require_role("viewer"))],
    db: Annotated[Session, Depends(get_db)],
):
    return ChatService(db).detail(ctx.workspace.id, ctx.user.id, conversation_id)


@router.delete("/conversations/{conversation_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_conversation(
    conversation_id: UUID,
    ctx: Annotated[WorkspaceContext, Depends(require_role("viewer"))],
    db: Annotated[Session, Depends(get_db)],
):
    ChatService(db).delete(ctx.workspace.id, ctx.user.id, conversation_id)


@router.post(
    "/conversations/{conversation_id}/messages",
    dependencies=[Depends(rate_limit("chat", per_minute=30))],
)
def send_message(
    conversation_id: UUID,
    data: SendMessageIn,
    ctx: Annotated[WorkspaceContext, Depends(require_role("viewer"))],
    db: Annotated[Session, Depends(get_db)],
):
    """Streams the assistant reply as Server-Sent Events. Conversations bound to
    an agent route through the agent runtime instead of plain RAG."""
    service = ChatService(db)
    agent_id = service.agent_id_for(ctx.workspace.id, ctx.user.id, conversation_id)
    agent = None
    if agent_id is not None:
        from app.core.errors import NotFoundError
        from app.modules.agents.service import AgentsService

        try:
            agent = AgentsService(db).get(ctx.workspace.id, agent_id)
        except NotFoundError:
            agent = None  # agent was deleted — degrade to plain RAG chat
    if agent is not None:
        from app.modules.agents.runtime import AgentRuntime

        stream = AgentRuntime(db).stream_run(
            agent, ctx.user.id, data.content, conversation_id=conversation_id
        )
    else:
        stream = service.stream_reply(ctx.workspace.id, ctx.user.id, conversation_id, data.content)
    return StreamingResponse(
        stream,
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )
