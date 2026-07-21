# Phase 1 — MVP: Capture & Organize (Delivered)

## 1. Goals

A real, deployable notes product with async document ingestion — before any AI: auth + multi-tenant workspaces with RBAC, notes CRUD with versions/tags/collections, file & URL ingestion through a checkpointed worker pipeline, full-text search, and a responsive dark-mode UI.

## 2. Architecture (as built)

- **API**: FastAPI (Python 3.12 in Docker), sync SQLAlchemy 2 + psycopg3, modular monolith (`identity`, `notes`, `ingestion` modules + `core` platform).
- **Worker**: Celery on Redis; one checkpointed task (`extract → clean → finalize`) with stage state in `ingestion_jobs.stages`, exponential-backoff retries for transient errors, no retry for permanent extraction failures.
- **Frontend**: Next.js 15 App Router, TypeScript strict, Tailwind v4, TanStack Query, TipTap editor, next-themes dark mode.
- **Data**: Postgres 16 (pgvector image; `citext`, `pg_trgm`, `vector` extensions enabled for later phases), MinIO for originals, Redis for queue/rate limits/events.
- Full system design: [02-architecture.md](../02-architecture.md).

## 3. Folder structure

```
backend/app/
  core/        config, db, security (argon2+JWT), errors (RFC7807), deps (RBAC),
               ratelimit (Redis), audit, storage (S3), text utils, logging (structlog)
  modules/
    identity/  users, workspaces, memberships, api_keys — register/token/me/members
    notes/     notes, versions, tags, collections, attachments — CRUD + FTS list
    ingestion/ jobs, extractors (pdf/docx/html/url/text), cleaning, url_fetch (SSRF
               guard), pipeline (celery), upload/url endpoints, SSE events
  api/v1/      router aggregation
frontend/
  app/(auth)/  signin, signup
  app/(app)/   dashboard, notes, notes/[id], notes/new, collections(+[id]), tags,
               import, settings
  components/  ui primitives, shell (sidebar/topbar), editor (TipTap), notes
  lib/         api client + types, hooks (TanStack Query), auth, workspace store
```

## 4. Database schema

14 tables — see migration [0001_phase1.py](../../backend/alembic/versions/0001_phase1.py) and [03-data-model.md](../03-data-model.md): users, workspaces, memberships, api_keys, notes (generated `tsv` column + GIN), note_versions, tags, note_tags, collections, collection_notes, attachments, ingestion_jobs, audit_log, usage_events.

## 5. API endpoints

Interactive OpenAPI docs at `http://localhost:8000/api/v1/docs`. Summary: auth (register/token/me), members, notes CRUD + versions + FTS/tag/collection/status filters + cursor pagination, tags CRUD, collections CRUD + membership, ingest upload/url, jobs, attachment download, SSE events. Details: [05-api-design.md](../05-api-design.md).

## 6–7. UI screens & components

Sign in/up · Dashboard (stats + recent) · Notes list (search/filters/load-more) · Note editor (TipTap markdown, autosave, importance, tags, versions, delete, processing banner with auto-refresh) · Import (drag-drop multi-file + URL clip, live per-stage job progress) · Collections (grid, detail, add/remove notes) · Tags (rename inline, color palette, delete) · Settings (profile/workspace/theme). Dark mode + responsive (sidebar collapses on mobile).

## 8–9. Sequence & data flow

Ingestion flow (as designed in [02-architecture.md §7](../02-architecture.md)): API stores original in MinIO + creates note(pending)/attachment/job rows → 202 → Celery worker extracts (PyMuPDF / mammoth / trafilatura / SSRF-guarded fetch) → cleans → finalizes (content_text, title, version 1, status ready) → publishes Redis event; UI polls the job endpoint and refreshes.

## 10–12. Code & tests

- **Unit tests (29)**: security (argon2/JWT), cleaning, md→text, cursors, upload magic-byte validation, SSRF URL guard. Run: `backend/.venv/Scripts/python -m pytest -q` (or in Docker).
- **Integration tests (7 flows)**: register→token→me, auth rejection, note CRUD+versions, FTS search, tags+collections, upload→pipeline→ready note, cross-workspace isolation (403). Run inside the stack: `docker compose exec api pytest -m integration`.
- Lint: `ruff check` clean.

## 13. Docker setup

`docker compose up -d --build` starts: postgres(pgvector), redis, minio (+bucket init), api (runs `alembic upgrade head` on boot), worker, web. **All dependencies live inside images/volumes — nothing is installed on the host.**

## 14. Environment variables

See [.env.example](../../.env.example). Compose runs with safe dev defaults without a `.env` file; create one to override (always set `AUTH_SECRET` outside dev).

## 15. Deployment guide (dev/self-host)

```powershell
cd NoteTalkingApp
docker compose up -d --build
# web:   http://localhost:3000
# api:   http://localhost:8000/api/v1/docs
# minio: http://localhost:9001
```

## 16. Future improvements / deviations from the docs

- **Auth.js deferred**: Phase 1 uses backend-issued JWT (argon2 credentials) held in a cookie; the identity module already isolates this so Auth.js/Clerk can replace the frontend session layer without backend changes.
- **Layering**: modules use pragmatic `models/schemas/repository/service/router` files rather than four physical layer directories; the dependency direction (router → service → repository) is preserved. Ports/adapters ceremony arrives in Phase 2 where vendors appear (LLM/embeddings).
- SSE endpoint exists but the UI uses polling; switch to SSE when chat lands in Phase 2.
- No workspace-switcher UI yet (API supports multiple workspaces).
- Rate limiting is fixed-window; upgrade to token bucket under load.
