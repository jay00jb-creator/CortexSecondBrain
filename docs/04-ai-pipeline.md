# 04 — AI Pipeline

Four AI subsystems: the **ingestion/enrichment pipeline** (write path), **hybrid search** (read path), **RAG chat** (conversational read path), and **agents** (tool-calling read/write path). Plus the scheduled **smart connections** jobs.

## 1. Ingestion & Enrichment Pipeline

A Celery **chain** of idempotent stages. Each stage checkpoints to `ingestion_jobs.stages`, so a retry resumes at the failed stage instead of redoing the whole document. Every stage has exponential-backoff retry (3 attempts) and a dead-letter queue for permanent failures.

```
extract → clean → chunk → embed → enrich → resolve_entities → link → index_done
```

### Stage detail

| Stage | What it does | Implementation |
|---|---|---|
| **extract** | Original file/URL → raw markdown | Per-format extractors behind an `Extractor` port: PyMuPDF (PDF, incl. layout-aware tables), python-docx, trafilatura (HTML/URL — strips boilerplate), Tesseract or Claude vision (images/OCR), faster-whisper (audio). Pass-through for md/txt. |
| **clean** | Normalize whitespace, fix encoding, strip artifacts (page numbers, headers repeated per page), preserve heading structure | Pure functions in `enrichment/domain` — fully unit-testable, no I/O |
| **chunk** | Heading-aware recursive splitting: split on headings first, then paragraphs, targeting 512 tokens with 64-token overlap; each chunk stores its `heading_path` for context | Deterministic; same input → same chunks |
| **embed** | Batch-embed all chunks (Voyage batch API, ≤128/call), plus one whole-note embedding of `title + summary` for note-level similarity | `EmbeddingProvider` port |
| **enrich** | **One structured LLM call** returns the full enrichment object (schema-validated): summary, keywords, topics, category, entities (people/orgs/projects/tech/dates), action items, questions-answered, flashcard candidates | Claude Haiku-tier with JSON schema output; Pydantic-validated with one repair retry. One call, not fifteen — cheaper, faster, and the fields stay mutually consistent |
| **resolve_entities** | Match extracted entities to existing ones: exact `canonical_key` → alias match → embedding similarity > 0.92 → else create new. Ambiguous matches (0.80–0.92) become `suggested_link` findings for user confirmation | Deterministic-first, AI-assisted second |
| **link** | Create graph edges: note→entity mentions, entity→entity relations asserted by the enrichment (with `confidence` + `evidence`), and `similar_to` edges to top-k nearest notes above 0.85 cosine | Writes are UPSERTs — idempotent |
| **index_done** | Mark note `ready`, emit SSE event, record usage metrics | |

**Cost control**: enrichment model is per-workspace configurable; bulk imports can run "embed-only" mode with enrichment trickled through a low-priority queue.

## 2. Hybrid Search

```
query
 ├─ vector: pgvector HNSW cosine over chunks (top 50)
 ├─ keyword: Postgres FTS ts_rank over chunks + notes (top 50)
 └─ filters: tags, source_type, date range, importance, entities, collection
      ↓
 Reciprocal Rank Fusion (k=60) → top 30
      ↓
 rerank (Voyage rerank-2 or LLM listwise) → top 10        [Phase 2.5+]
      ↓
 graph expansion: 1-hop neighbors of top-3 notes appended
   as "related" results (clearly separated)                [Phase 3+]
```

- Both retrievers run **in one SQL round-trip each**, tenant-filtered, filters applied *inside* the index scans (pgvector supports filtered HNSW scans).
- **Intent understanding**: an optional fast-model query rewrite expands the query ("acronyms → expansions, add synonyms") and extracts structured filters from natural language ("my meeting notes from last week about Litmus" → `source filters + rewritten query`). Skipped for short keyword queries (latency guard).
- Search facade exposes one interface: `SearchService.search(query, filters, mode)` where mode ∈ `hybrid | vector | keyword` — used by the UI, RAG, agents, and connections jobs alike. **One retrieval implementation, four consumers.**

## 3. RAG Chat

```mermaid
sequenceDiagram
    participant U as User
    participant C as ChatService
    participant S as SearchService
    participant L as Claude

    U->>C: message (conversation_id)
    C->>C: load memory_summary + last N messages
    C->>L: rewrite/decompose question (fast model, skippable)
    C->>S: hybrid search (per sub-question)
    S-->>C: top chunks + note metadata
    C->>C: assemble context — chunks numbered [1..n],\nwith note titles, dates, heading paths
    C->>L: system prompt + context + history (streaming)
    L-->>U: SSE token stream with [n] citation markers
    C->>C: persist message + citations rows
    C->>C: if history > threshold → refresh memory_summary (async)
```

Key behaviors:

- **Citations are structural, not stylistic**: the model is instructed to cite `[n]` per claim; the UI resolves markers to `citations` rows and renders clickable chips to the exact chunk. Answers with no retrieval support say so ("I couldn't find this in your notes") rather than hallucinating.
- **Conversation memory**: rolling `memory_summary` compressed by a fast model when the window grows; long-term user memory (stable facts/preferences the user states) stored as special notes in the workspace itself — so memory is searchable, citable, and user-editable like everything else.
- **Capabilities** (compare notes, find contradictions, summarize a project, study guides, reports) are prompt-programs over the same RAG loop, sometimes with a scoped retrieval filter (e.g. "summarize project X" retrieves via the project entity's graph neighborhood first).
- **Context compression**: when retrieved context exceeds budget, chunks are trimmed to relevant sentences by the fast model before final assembly.

## 4. Agents

An agent = **system prompt + tool allowlist + retrieval scope + model tier**, executed by one generic tool-calling loop (max 12 steps, per-run token budget, every tool call audited and shown in the UI).

### Tool registry (all tenant-scoped, all reuse existing services)

| Tool | Effect |
|---|---|
| `search_notes(query, filters)` | Hybrid search |
| `get_note(id)` / `get_notes(ids)` | Full content |
| `traverse_graph(start, relation?, depth≤3)` | Graph neighborhood |
| `list_entities(type, query)` | Entity lookup |
| `list_tasks(filters)` / `create_task(...)` / `update_task(...)` | Task management |
| `create_note(draft=true, ...)` | **Always creates drafts** — user publishes |
| `suggest_link(src, dst, relation, evidence)` | Proposes an edge (a `connection_finding`) |
| `generate_flashcards(note_id)` | Learning pipeline |
| `get_calendar_window(from, to)` | Notes/tasks/meetings in a date range |

### Agent definitions

| Agent | Tools | Behavior sketch |
|---|---|---|
| **Research Agent** | search, get, traverse, entities | Multi-step: decompose question → search each facet → follow graph links → synthesize report with citations and an explicit "what your notes don't cover" section |
| **Writing Agent** | search, get, create_note(draft) | Outline from retrieved notes → draft grounded *only* in retrieved content → every paragraph traceable to sources |
| **Planning Agent** | search, tasks, calendar, create_note | Project notes + open tasks → plan with milestones; creates tasks (drafts) |
| **Meeting Agent** | search, get, tasks, entities | Meeting note → minutes, decisions, action items → tasks; links attendees/projects in graph |
| **Learning Coach** | search, flashcards, review logs | Reads FSRS stats → weak-topic quizzes, study plans, revision reminders |
| **Project Manager** | search, traverse, tasks, calendar | Status rollups, overdue/at-risk detection, weekly project digests |
| **Code Assistant** | search, get | Answers over code snippets/technical notes; explains with references to your own past solutions |

Write-capable agents operate in **propose mode**: drafts and suggestions, never silent mutations (product principle #3).

## 5. Smart Connections (scheduled + on-ingest)

| Detection | Method | Cadence |
|---|---|---|
| Duplicates | Note-level embedding cosine > 0.95 + trigram title similarity → LLM confirm | On ingest + nightly |
| Similar notes | Cosine 0.85–0.95 → `similar_to` edges | On ingest |
| Contradictions | For high-similarity pairs, LLM compares claims → excerpted contradiction finding | Nightly, budgeted |
| Outdated | Older note contradicted/superseded by newer on same entities | Nightly |
| Orphans | Notes with zero edges and zero tags | Nightly (SQL only) |
| Missing references | Entity mentioned ≥ N times with no dedicated note | Weekly |
| Knowledge gaps | Cluster topics (HDBSCAN over note embeddings); sparse clusters + questions-answered with no answering note | Weekly |
| Suggested links | High-confidence entity co-occurrence + embedding proximity without an existing edge | Nightly |

All findings land in `connection_findings` with status `open` → surfaced in the UI inbox → user accepts (edge/merge is created) or dismisses (recorded, not re-raised).

## 6. Productivity & Learning Generation

- **Daily/weekly/monthly reviews**: Celery Beat jobs assemble deterministic inputs (new notes, completed/overdue tasks, upcoming deadlines from `detected_dates`, review stats) → one LLM call renders the narrative → stored in `generated_reviews`, delivered to the dashboard.
- **Spaced repetition**: FSRS scheduler (pure Python, unit-tested) over `flashcards`; review answers update stability/difficulty and next `due_at`. Quizzes are generated on demand from a topic's notes; results feed Learning Coach context.

## 7. Provider Abstraction (ports)

```python
class LLMProvider(Protocol):
    async def complete(self, req: CompletionRequest) -> CompletionResponse: ...
    async def stream(self, req: CompletionRequest) -> AsyncIterator[Delta]: ...
    async def structured(self, req: CompletionRequest, schema: type[BaseModel]) -> BaseModel: ...

class EmbeddingProvider(Protocol):
    async def embed(self, texts: list[str], input_type: Literal["document","query"]) -> list[Vector]: ...
    @property
    def dimensions(self) -> int: ...
    @property
    def model_id(self) -> str: ...
```

- Adapters: `claude.py`, `openai.py`, `ollama.py` / `voyage.py`, `openai.py`, `bge.py` (BGE served via Ollama for the fully-local mode).
- **Model tiers in config, not code**: `MODEL_ENRICHMENT`, `MODEL_CHAT`, `MODEL_FAST` (rewrites/compression), `MODEL_AGENT` — each an env var like `claude:claude-haiku-4-5`.
- All calls wrapped with: timeout, retry with jitter on 429/5xx, circuit breaker per provider, token/cost accounting into `usage_events`, and OTel spans.
