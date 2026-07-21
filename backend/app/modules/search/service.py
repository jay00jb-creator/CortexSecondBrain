"""Hybrid retrieval: pgvector cosine + Postgres FTS, fused with Reciprocal Rank Fusion.

One retrieval implementation, many consumers: the /search endpoint, RAG chat,
and (in later phases) agents and smart connections all call SearchService.
"""

from dataclasses import dataclass
from uuid import UUID

from sqlalchemy import exists, select
from sqlalchemy import text as sql_text
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.logging import get_logger
from app.modules.enrichment.models import Chunk
from app.modules.identity.models import Workspace
from app.modules.notes.models import CollectionNote, Note, NoteTag
from app.modules.search.schemas import SearchFilters, SearchHit, SearchIn, SearchOut
from app.providers.base import ProviderError
from app.providers.config import resolve_ai_config
from app.providers.factory import get_embedder

log = get_logger("search")


@dataclass
class _Candidate:
    chunk: Chunk
    note: Note
    vector_rank: int | None = None
    keyword_rank: int | None = None

    @property
    def matched_by(self) -> list[str]:
        matched = []
        if self.vector_rank is not None:
            matched.append("vector")
        if self.keyword_rank is not None:
            matched.append("keyword")
        return matched


def rrf_score(ranks: list[int | None], k: int) -> float:
    """Reciprocal Rank Fusion over one item's ranks in each result list."""
    return sum(1.0 / (k + rank) for rank in ranks if rank is not None)


class SearchService:
    def __init__(self, db: Session):
        self.db = db
        self.settings = get_settings()

    def _base_query(self, workspace_id: UUID, filters: SearchFilters):
        stmt = (
            select(Chunk, Note)
            .join(Note, Note.id == Chunk.note_id)
            .where(
                Chunk.workspace_id == workspace_id,
                Note.deleted_at.is_(None),
                Note.is_draft.is_(False),  # drafts join the KB only when published
            )
        )
        if filters.source_type:
            stmt = stmt.where(Note.source_type == filters.source_type)
        if filters.tag_id:
            stmt = stmt.where(
                exists().where(NoteTag.note_id == Note.id, NoteTag.tag_id == filters.tag_id)
            )
        if filters.collection_id:
            stmt = stmt.where(
                exists().where(
                    CollectionNote.note_id == Note.id,
                    CollectionNote.collection_id == filters.collection_id,
                )
            )
        return stmt

    def _vector_candidates(
        self, workspace_id: UUID, query: str, filters: SearchFilters
    ) -> list[tuple[Chunk, Note]]:
        workspace = self.db.get(Workspace, workspace_id)
        config = resolve_ai_config(workspace.settings if workspace else None)
        query_vector = get_embedder(config).embed_query(query)
        stmt = (
            self._base_query(workspace_id, filters)
            .where(Chunk.embedding.is_not(None))
            .order_by(Chunk.embedding.cosine_distance(query_vector))
            .limit(self.settings.search_candidates)
        )
        return [(c, n) for c, n in self.db.execute(stmt)]

    def _keyword_candidates(
        self, workspace_id: UUID, query: str, filters: SearchFilters
    ) -> list[tuple[Chunk, Note]]:
        match = sql_text("chunks.tsv @@ websearch_to_tsquery('english', :q)").bindparams(q=query)
        rank = sql_text(
            "ts_rank(chunks.tsv, websearch_to_tsquery('english', :q)) DESC"
        ).bindparams(q=query)
        stmt = (
            self._base_query(workspace_id, filters)
            .where(match)
            .order_by(rank)
            .limit(self.settings.search_candidates)
        )
        return [(c, n) for c, n in self.db.execute(stmt)]

    def search(self, workspace_id: UUID, request: SearchIn) -> SearchOut:
        mode_used = request.mode
        vector_results: list[tuple[Chunk, Note]] = []
        keyword_results: list[tuple[Chunk, Note]] = []

        if request.mode in ("hybrid", "keyword"):
            keyword_results = self._keyword_candidates(workspace_id, request.query, request.filters)
        if request.mode in ("hybrid", "vector"):
            try:
                vector_results = self._vector_candidates(workspace_id, request.query, request.filters)
            except ProviderError as exc:
                # Embedding host down → degrade to keyword-only instead of failing
                log.warning("vector_search_unavailable", error=str(exc))
                if request.mode == "vector":
                    keyword_results = self._keyword_candidates(
                        workspace_id, request.query, request.filters
                    )
                mode_used = "keyword_fallback"

        # Merge both lists into per-chunk candidates with ranks
        candidates: dict[UUID, _Candidate] = {}
        for rank, (chunk, note) in enumerate(vector_results, start=1):
            candidates.setdefault(chunk.id, _Candidate(chunk=chunk, note=note)).vector_rank = rank
        for rank, (chunk, note) in enumerate(keyword_results, start=1):
            candidates.setdefault(chunk.id, _Candidate(chunk=chunk, note=note)).keyword_rank = rank

        # RRF-score chunks, then keep only the best chunk per note
        k = self.settings.rrf_k
        scored = sorted(
            candidates.values(),
            key=lambda c: rrf_score([c.vector_rank, c.keyword_rank], k),
            reverse=True,
        )
        best_per_note: dict[UUID, _Candidate] = {}
        for candidate in scored:
            if candidate.note.id not in best_per_note:
                best_per_note[candidate.note.id] = candidate

        hits = [
            SearchHit(
                note_id=c.note.id,
                chunk_id=c.chunk.id,
                title=c.note.title,
                source_type=c.note.source_type,
                importance=c.note.importance,
                updated_at=c.note.updated_at,
                snippet=c.chunk.text[:280],
                heading_path=c.chunk.heading_path,
                score=round(rrf_score([c.vector_rank, c.keyword_rank], k), 5),
                matched_by=c.matched_by,
            )
            for c in list(best_per_note.values())[: request.limit]
        ]
        return SearchOut(query=request.query, mode_used=mode_used, items=hits)

    def retrieve_chunks(
        self, workspace_id: UUID, query: str, limit: int, filters: SearchFilters | None = None
    ) -> list[tuple[Chunk, Note]]:
        """RAG retrieval: top chunks (not deduped per note) for context assembly."""
        filters = filters or SearchFilters()
        keyword_results = self._keyword_candidates(workspace_id, query, filters)
        try:
            vector_results = self._vector_candidates(workspace_id, query, filters)
        except ProviderError:
            vector_results = []

        candidates: dict[UUID, _Candidate] = {}
        for rank, (chunk, note) in enumerate(vector_results, start=1):
            candidates.setdefault(chunk.id, _Candidate(chunk=chunk, note=note)).vector_rank = rank
        for rank, (chunk, note) in enumerate(keyword_results, start=1):
            candidates.setdefault(chunk.id, _Candidate(chunk=chunk, note=note)).keyword_rank = rank
        scored = sorted(
            candidates.values(),
            key=lambda c: rrf_score([c.vector_rank, c.keyword_rank], self.settings.rrf_k),
            reverse=True,
        )
        return [(c.chunk, c.note) for c in scored[:limit]]
