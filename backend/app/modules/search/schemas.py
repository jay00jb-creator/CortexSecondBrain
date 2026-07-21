from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field


class SearchFilters(BaseModel):
    tag_id: UUID | None = None
    collection_id: UUID | None = None
    source_type: str | None = None


class SearchIn(BaseModel):
    query: str = Field(min_length=1, max_length=1000)
    mode: Literal["hybrid", "vector", "keyword"] = "hybrid"
    filters: SearchFilters = Field(default_factory=SearchFilters)
    limit: int = Field(default=10, ge=1, le=50)


class SearchHit(BaseModel):
    note_id: UUID
    chunk_id: UUID | None = None
    title: str
    source_type: str
    importance: int
    updated_at: datetime
    snippet: str
    heading_path: str | None = None
    score: float
    matched_by: list[str]  # subset of ["vector", "keyword"]


class SearchOut(BaseModel):
    query: str
    mode_used: str  # may differ from requested (e.g. keyword fallback)
    items: list[SearchHit]
