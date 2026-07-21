from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class ConversationCreateIn(BaseModel):
    title: str | None = Field(default=None, max_length=200)
    agent_id: UUID | None = None  # bind this conversation to an agent


class ConversationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    title: str | None
    agent: str | None = None
    created_at: datetime
    updated_at: datetime


class ConversationListOut(BaseModel):
    items: list[ConversationOut]


class CitationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    marker: int
    note_id: UUID
    chunk_id: UUID | None = None
    note_title: str | None = None
    snippet: str | None = None


class MessageOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    role: str
    content: str
    model: str | None = None
    latency_ms: int | None = None
    created_at: datetime
    citations: list[CitationOut] = []


class ConversationDetailOut(ConversationOut):
    messages: list[MessageOut] = []


class SendMessageIn(BaseModel):
    content: str = Field(min_length=1, max_length=8000)
