from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.modules.agents.tools import VALID_TOOLS


class AgentTaskIn(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    instructions: str = Field(min_length=1, max_length=2000)


class AgentBaseIn(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    icon: str | None = Field(default=None, max_length=8)
    description: str | None = Field(default=None, max_length=500)
    role: str = Field(min_length=1, max_length=200)
    goal: str = Field(min_length=1, max_length=1000)
    backstory: str | None = Field(default=None, max_length=2000)
    instructions: str | None = Field(default=None, max_length=4000)
    tools: list[str] = Field(default_factory=lambda: ["search_notes"])
    scope: dict[str, Any] = Field(default_factory=dict)
    output_type: str = Field(default="answer", pattern="^(answer|draft)$")
    tasks: list[AgentTaskIn] = Field(default_factory=list, max_length=5)

    @field_validator("tools")
    @classmethod
    def tools_must_exist(cls, tools: list[str]) -> list[str]:
        unknown = set(tools) - VALID_TOOLS
        if unknown:
            raise ValueError(f"Unknown tools: {sorted(unknown)}")
        return tools

    @field_validator("scope")
    @classmethod
    def scope_keys(cls, scope: dict) -> dict:
        allowed = {"tag_id", "collection_id"}
        return {k: v for k, v in scope.items() if k in allowed and v}


class AgentCreateIn(AgentBaseIn):
    pass


class AgentUpdateIn(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    icon: str | None = Field(default=None, max_length=8)
    description: str | None = Field(default=None, max_length=500)
    role: str | None = Field(default=None, min_length=1, max_length=200)
    goal: str | None = Field(default=None, min_length=1, max_length=1000)
    backstory: str | None = Field(default=None, max_length=2000)
    instructions: str | None = Field(default=None, max_length=4000)
    tools: list[str] | None = None
    scope: dict[str, Any] | None = None
    output_type: str | None = Field(default=None, pattern="^(answer|draft)$")
    tasks: list[AgentTaskIn] | None = None

    @field_validator("tools")
    @classmethod
    def tools_must_exist(cls, tools: list[str] | None) -> list[str] | None:
        if tools is not None:
            unknown = set(tools) - VALID_TOOLS
            if unknown:
                raise ValueError(f"Unknown tools: {sorted(unknown)}")
        return tools


class AgentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    icon: str | None
    description: str | None
    role: str
    goal: str
    backstory: str | None
    instructions: str | None
    tools: list[str]
    scope: dict[str, Any]
    output_type: str
    tasks: list[dict]
    is_template: bool
    created_at: datetime
    updated_at: datetime


class AgentListOut(BaseModel):
    items: list[AgentOut]
    tool_catalog: dict[str, dict]


class AgentRunIn(BaseModel):
    input: str = Field(min_length=1, max_length=8000)
    conversation_id: UUID | None = None


class AgentRunOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    agent_id: UUID
    input: str
    status: str
    steps: list
    result_note_id: UUID | None
    error: str | None
    latency_ms: int | None
    created_at: datetime
