from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class ActionItem(BaseModel):
    text: str
    due_date: str | None = None  # ISO date if the note states one


class EntityMention(BaseModel):
    type: Literal[
        "person", "organization", "project", "technology", "concept", "location", "product"
    ]
    name: str


class DetectedDate(BaseModel):
    date: str  # ISO date
    context: str


class EnrichmentResult(BaseModel):
    """The single structured enrichment call's output schema."""

    summary: str = Field(description="2-3 sentence summary of the note")
    keywords: list[str] = Field(default_factory=list, max_length=8)
    topics: list[str] = Field(default_factory=list, max_length=5)
    category: Literal[
        "meeting", "idea", "reference", "journal", "task", "article", "book", "technical", "other"
    ] = "other"
    language: str = "en"
    action_items: list[ActionItem] = Field(default_factory=list)
    questions: list[str] = Field(
        default_factory=list, max_length=5, description="Questions this note answers"
    )
    entities: list[EntityMention] = Field(default_factory=list)
    detected_dates: list[DetectedDate] = Field(default_factory=list)


class EnrichmentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    status: str
    error: str | None = None
    summary: str | None = None
    keywords: list[str] | None = None
    topics: list[str] | None = None
    category: str | None = None
    language: str | None = None
    questions: list | None = None
    action_items: list | None = None
    detected_dates: list | None = None
    entities: list | None = None
    model_used: str | None = None
    enriched_at: datetime | None = None
