# 02 — Architecture

## 1. Shape: Modular Monolith + Async Workers

Cortex is a **modular monolith** (one FastAPI deployable with strict internal module boundaries) plus a **Celery worker fleet** for all AI processing, backed by **one PostgreSQL instance** that serves relational data, vectors (pgvector), full-text search, and the knowledge graph.

Why not microservices from day one: for a product that hasn't shipped, microservices buy operational cost (N deploys, distributed tracing as a necessity, cross-service migrations) and pay nothing back. The module boundaries below are drawn so that any module — ingestion workers first — can be split into its own service later without rewriting; workers already communicate only through the queue and database.

```mermaid
flowchart LR
    subgraph Clients
        W[Next.js Web App]
        API_C[API Clients / Clipper]
    end

    subgraph Edge
        GW[FastAPI\nREST + OpenAPI\nAuth, Rate Limit, Validation]
    end

    subgraph Async
        Q[(Redis\nbroker + cache)]
        WK[Celery Workers\ningestion · enrichment · connections · reviews]
        BEAT[Celery Beat\nscheduled jobs]
    end

    subgraph Data
        PG[(PostgreSQL 16\nrelational + pgvector + FTS + graph edges)]
        S3[(S3 / MinIO\noriginal files, extracted media)]
    end

    subgraph AI Providers
        LLM[Claude / OpenAI / Ollama]
        EMB[Voyage / OpenAI / BGE]
    end

    W --> GW
    API_C --> GW
    GW --> PG
    GW --> S3
    GW -- enqueue --> Q
    Q --> WK
    BEAT --> Q
    WK --> PG
    WK --> S3
    WK --> LLM
    WK --> EMB
    GW -- chat/RAG --> LLM
```

## 2. Stack Decisions and Rationale

| Decision | Choice | Rationale | Revisit when |
|---|---|---|---|
| Backend | **FastAPI (Python 3.12)** over NestJS | The entire ingestion pipeline is Python-native: pypdf/pymupdf, python-docx, trafilatura (HTML), tesseract/vision OCR, whisper, tokenizers, rerankers. NestJS would force a second runtime for workers anyway. FastAPI gives Pydantic validation + OpenAPI for free. | Never likely |
| Vector store | **pgvector (HNSW)** over Qdrant | One database = one backup story, one transaction boundary (a note and its embeddings commit atomically), and hybrid search (vector + FTS + metadata filter + join to graph) in a single SQL query. HNSW in pgvector comfortably handles 10M+ vectors per partition. | >~50M chunks per workspace shard, or p95 vector latency >150ms — then move chunks to Qdrant behind the existing `VectorIndex` interface |
| Knowledge graph | **Postgres edge table + recursive CTEs** over Neo4j | Our traversals are shallow (1–3 hops, bounded fan-out) and always tenant-filtered — exactly what recursive CTEs are good at. Neo4j adds a second stateful system, second query language, and dual-write consistency problems. | Deep/variable-depth traversal or graph algorithms (PageRank, community detection) become product-critical |
| Queue | **Celery + Redis** | Matches Python; mature retry/ack semantics; Beat for scheduled reviews. Redis doubles as cache and rate-limit store. | Task volume needs durable broker → swap Redis broker for RabbitMQ (Celery supports both) |
| LLM | **Claude (primary)** via a `LLMProvider` port | Best structured-output + long-context quality for enrichment and RAG. Provider abstraction (Claude/OpenAI/Ollama) is a hard requirement, not a nicety: enrichment uses a cheap fast model (Haiku), chat/agents use a strong model (Sonnet/Opus tier), and local mode uses Ollama. | — |
| Embeddings | **Voyage** via `EmbeddingProvider` port | Top retrieval quality per dollar; batch API. Dimensions stored per-model so re-embedding migrations are possible (`embedding_model` column on chunks). | — |
| Auth | **Auth.js (frontend session) + backend-verified JWT**, with Clerk as a drop-in alternative behind an `AuthProvider` port | Auth.js keeps us vendor-independent and self-hostable (important for the local/privacy story). The backend only ever sees a verified identity token — swapping to Clerk touches one adapter. | Choose Clerk if launch speed to SaaS beats self-hostability |
| Frontend | **Next.js App Router + TS + Tailwind + shadcn/ui + TanStack Query** | Server components for dashboards, streaming UI for chat, shadcn for a professional design system without lock-in. Graph viz via `react-force-graph` (canvas/WebGL — survives thousands of nodes where SVG dies). | — |
| GraphQL | **Not in v1** | REST + OpenAPI covers every screen; GraphQL adds a second API surface to secure and rate-limit. The graph *feature* doesn't need GraphQL the *protocol*. | A public developer API with diverse consumers |

## 3. Module Map (Backend)

Each module owns its domain models, services, and repositories. Modules communicate through application-layer service interfaces — never by importing another module's repository.

| Module | Responsibility |
|---|---|
| `identity` | Users, workspaces, memberships, RBAC roles, API keys |
| `notes` | Notes CRUD, versions, tags, collections, attachments, manual links |
| `ingestion` | Upload handling, format detection, extractors (PDF/DOCX/HTML/URL/OCR/audio), pipeline orchestration, job tracking |
| `enrichment` | LLM enrichment (summary, keywords, entities, action items, questions, flashcards, topics, category), chunking, embedding |
| `knowledge` | Entities, entity resolution, graph edges, traversal, backlinks |
| `search` | Hybrid retrieval (vector + FTS + filters), RRF fusion, reranking, graph expansion |
| `chat` | Conversations, RAG orchestration, citations, streaming, conversation memory |
| `agents` | Agent registry, tool definitions, tool-calling loop, agent memory |
| `connections` | Duplicate/similar/contradiction/orphan/gap detection, link suggestions |
| `productivity` | Tasks, deadlines, daily/weekly/monthly review generation, meeting summaries |
| `learning` | Flashcards, quizzes, FSRS spaced-repetition scheduling, progress |
| `platform` | Cross-cutting: config, logging, telemetry, rate limiting, audit log, storage client, LLM/embedding provider adapters |

## 4. Clean Architecture Layers

Dependency rule: source code dependencies point inward only. `domain` imports nothing from outer layers; `infrastructure` implements interfaces defined by `application`.

```
┌────────────────────────────────────────────────────────┐
│ presentation   FastAPI routers, request/response DTOs   │
├────────────────────────────────────────────────────────┤
│ application    use cases, service interfaces (ports),   │
│                transaction orchestration                 │
├────────────────────────────────────────────────────────┤
│ domain         entities, value objects, domain events,  │
│                pure business rules (no I/O, no ORM)      │
├────────────────────────────────────────────────────────┤
│ infrastructure SQLAlchemy repositories, S3, Redis,       │
│                Claude/Voyage adapters, Celery tasks      │
└────────────────────────────────────────────────────────┘
```

- **Repository pattern**: `application` defines `NoteRepository` (Protocol); `infrastructure` provides `SqlAlchemyNoteRepository`. Tests provide in-memory fakes.
- **Dependency injection**: FastAPI's `Depends` at the edge; a lightweight container (`dependency-injector`) wires providers so workers and API share the same graph.
- **Ports for everything with a vendor**: `LLMProvider`, `EmbeddingProvider`, `Reranker`, `ObjectStorage`, `Transcriber`, `OcrEngine`, `AuthProvider`, `VectorIndex`.

## 5. Backend Folder Structure

```
backend/
├── pyproject.toml
├── alembic/                        # migrations
├── app/
│   ├── main.py                     # FastAPI app factory
│   ├── worker.py                   # Celery app factory
│   ├── core/                       # platform module
│   │   ├── config.py               # pydantic-settings, env-driven
│   │   ├── di.py                   # DI container wiring
│   │   ├── logging.py              # structlog JSON logging
│   │   ├── telemetry.py            # OpenTelemetry setup
│   │   ├── security.py             # JWT verification, password hashing
│   │   ├── ratelimit.py            # Redis token bucket
│   │   ├── errors.py               # error taxonomy → RFC 7807 responses
│   │   └── audit.py                # audit log writer
│   ├── modules/
│   │   └── <module>/               # identity, notes, ingestion, enrichment,
│   │       ├── domain/             #   knowledge, search, chat, agents,
│   │       ├── application/        #   connections, productivity, learning
│   │       ├── infrastructure/
│   │       └── presentation/       # router.py, schemas.py
│   ├── providers/                  # vendor adapters (implement ports)
│   │   ├── llm/                    # claude.py, openai.py, ollama.py
│   │   ├── embeddings/             # voyage.py, openai.py, bge.py
│   │   ├── storage/                # s3.py
│   │   └── extraction/             # pdf.py, docx.py, html.py, ocr.py, audio.py
│   └── api/
│       └── v1/router.py            # mounts all module routers under /api/v1
└── tests/
    ├── unit/                       # domain + application, in-memory fakes
    ├── integration/                # real Postgres/Redis via testcontainers
    └── e2e/                        # API-level flows
```

## 6. Frontend Folder Structure

```
frontend/
├── app/
│   ├── (auth)/                     # sign-in, sign-up
│   ├── (app)/                      # authenticated shell: sidebar + topbar
│   │   ├── dashboard/  notes/  notes/[id]/  search/  chat/
│   │   ├── graph/  collections/  tags/  projects/  tasks/
│   │   ├── calendar/  learning/  analytics/  settings/
│   └── layout.tsx                  # theme provider (dark mode), fonts
├── components/
│   ├── ui/                         # shadcn primitives
│   ├── editor/                     # TipTap markdown editor, backlink picker
│   ├── graph/                      # force-graph canvas, controls, legend
│   ├── chat/                       # message list, streaming, citation chips
│   └── search/                     # command palette (⌘K), filters, results
├── lib/
│   ├── api/                        # typed client generated from OpenAPI
│   ├── hooks/                      # TanStack Query hooks per resource
│   └── stores/                     # Zustand: UI state only (never server data)
└── e2e/                            # Playwright
```

## 7. Key Data Flows

### Ingestion (async, never blocks capture)

```mermaid
sequenceDiagram
    participant U as User
    participant API as FastAPI
    participant S3 as S3/MinIO
    participant Q as Redis/Celery
    participant W as Worker
    participant PG as Postgres
    participant AI as LLM/Embeddings

    U->>API: POST /notes (or upload/URL)
    API->>S3: store original file
    API->>PG: create note (status=pending) + ingestion_job
    API->>Q: enqueue pipeline(job_id)
    API-->>U: 202 note_id, job_id (capture done)
    W->>S3: fetch original
    W->>W: extract → clean → chunk
    W->>AI: embed chunks (batch)
    W->>AI: enrich (one structured call: summary, entities, ...)
    W->>PG: chunks + embeddings + enrichment + entities + edges
    W->>PG: job status=complete (stage-by-stage checkpoints)
    Note over U,PG: UI polls /jobs/{id} or receives SSE update
```

### RAG Chat

```
question → rewrite/decompose → hybrid retrieve (vector+FTS+filters)
        → RRF fusion → rerank → graph-expand top hits (1 hop)
        → assemble context with [n] citation markers → stream Claude
        → persist message + citations → update conversation memory
```

Full pipeline detail lives in [04 — AI Pipeline](04-ai-pipeline.md).

## 8. Scalability Plan (tens of millions of notes)

- **Tenancy isolation**: every table carries `workspace_id`; every query is tenant-scoped at the repository layer (enforced, not hoped for). Postgres RLS as defense-in-depth.
- **Chunks table is the whale**: hash-partitioned by `workspace_id`. HNSW indexes are per-partition, keeping graphs small and hot.
- **Embedding writes are batched** (provider batch APIs, 128+ texts/call) and rate-limited per workspace so one bulk import can't starve others.
- **Read path**: Redis caches enrichments, graph neighborhoods, and review documents; Postgres read replicas for search when needed.
- **Worker fleet scales horizontally**; queues are split by priority (`interactive` for chat-time tools, `bulk` for imports) so imports never delay chat.
- **Escape hatches are pre-built as ports**: `VectorIndex` → Qdrant, graph module → Neo4j, without touching application code.

## 9. Observability

- **Logging**: structlog, JSON, request-id + workspace-id + job-id correlation everywhere.
- **Tracing**: OpenTelemetry spans across API → queue → worker → LLM calls (token counts and latency as span attributes).
- **Metrics**: Prometheus — ingestion throughput, stage failure rates, queue depth, search latency (p50/p95), LLM cost per workspace.
- **Dashboards/alerts**: Grafana; alert on queue backlog, stage error rate, provider error rate.
