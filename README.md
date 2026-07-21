# Cortex — Your Second Brain

Cortex is a personal knowledge platform that ingests everything you write, read, hear, and clip — then lets you search it semantically, chat with it, visualize it as a knowledge graph, and turn it into flashcards, reviews, reports, and new writing.

Designed from day one as a multi-tenant SaaS-grade system, targeting tens of millions of notes.

## Documentation

| Doc | Contents |
|-----|----------|
| [01 — Product Vision](docs/01-product-vision.md) | What we're building, features, non-goals |
| [02 — Architecture](docs/02-architecture.md) | System design, stack decisions and rationale, module map, folder structure |
| [03 — Data Model](docs/03-data-model.md) | Full PostgreSQL schema: notes, chunks, entities, graph, learning, chat |
| [04 — AI Pipeline](docs/04-ai-pipeline.md) | Ingestion pipeline, hybrid search, RAG chat, agents, smart connections |
| [05 — API Design](docs/05-api-design.md) | REST endpoint catalog, conventions, streaming, errors |
| [06 — Roadmap](docs/06-roadmap.md) | Phases 1–7, each independently deployable |
| [07 — Security & Operations](docs/07-security-and-ops.md) | AuthN/Z, RBAC, rate limiting, observability, deployment |

## Stack at a Glance

- **Frontend** — Next.js (App Router), React, TypeScript, TailwindCSS, shadcn/ui
- **Backend** — FastAPI (Python 3.12), SQLAlchemy 2, Pydantic v2
- **Data** — PostgreSQL 16 + pgvector (vectors, full-text, and graph edges in one store)
- **Queue** — Celery + Redis
- **Storage** — S3-compatible (MinIO locally)
- **LLM** — Claude (primary) behind a provider-abstraction layer; OpenAI and Ollama as alternates
- **Embeddings** — Voyage (primary) behind the same abstraction; OpenAI / BGE-via-Ollama as alternates
- **Deploy** — Docker Compose locally; Kubernetes-ready images; GitHub Actions CI/CD
- **Observability** — OpenTelemetry, Prometheus, Grafana, structured logging

## Repository Layout (target)

```
cortex/
├── backend/          # FastAPI app + Celery workers (clean architecture)
├── frontend/         # Next.js app
├── infra/            # docker-compose, k8s manifests, grafana dashboards
├── docs/             # architecture documentation (this set)
└── .github/          # CI/CD workflows
```

## Quick Start

Everything runs in Docker — no dependencies are installed on your host machine.

```powershell
docker compose up -d --build
```

| Service | URL |
|---|---|
| Web app | http://localhost:3000 |
| API docs (OpenAPI) | http://localhost:8000/api/v1/docs |
| MinIO console | http://localhost:9001 |

Create an account at http://localhost:3000/signup — a personal workspace is provisioned automatically.

**Tests**

```powershell
# Unit tests (fast, uses the project-local venv, no services needed)
backend\.venv\Scripts\python -m pytest -q

# Integration tests (against the running stack)
docker compose exec api pytest -m integration
```

## AI Setup (local-first)

Cortex runs fully local by default using **Ollama on your host machine**:

```powershell
# One-time: install Ollama (ollama.com), then pull the models
ollama pull nomic-embed-text   # embeddings (768-dim)
ollama pull qwen2.5:3b         # chat + enrichment
```

Containers reach it at `host.docker.internal:11434`. To use cloud models instead, set
`ANTHROPIC_API_KEY` and e.g. `MODEL_CHAT=anthropic:claude-haiku-4-5` in `.env`.

## Status

- **Phase 1 (MVP: Capture & Organize) — delivered.** [docs/phases/phase-1.md](docs/phases/phase-1.md)
- **Phase 2 (RAG: hybrid search + cited chat, local Ollama) — delivered.** [docs/phases/phase-2.md](docs/phases/phase-2.md)
- **Phase 4 (Agent Studio + runtime AI settings) — delivered.** [docs/phases/phase-4.md](docs/phases/phase-4.md)
- Phase 3 (Knowledge Graph) deliberately deferred; next candidates: Phase 3 or Phase 5 (Productivity) per the [roadmap](docs/06-roadmap.md).
