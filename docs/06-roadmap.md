# 06 — Development Roadmap

Seven phases. Each ends in a deployable, demoable increment (Docker Compose up → working product). Every phase delivers: goals, architecture deltas, schema migrations, endpoints, UI screens, sequence diagrams, source code, unit + integration tests, Docker setup, env vars, deployment notes, and future improvements — per the project's working agreement.

```mermaid
gantt
    dateFormat X
    axisFormat %s
    section Foundation
    P1 MVP (capture, notes, auth, jobs)        :p1, 0, 3
    section Intelligence
    P2 RAG (embeddings, hybrid search, chat)   :p2, after p1, 3
    P3 Knowledge Graph                         :p3, after p2, 2
    P4 AI Agents                               :p4, after p3, 2
    section Compounding
    P5 Productivity + Smart Connections        :p5, after p4, 2
    P6 Learning Mode                           :p6, after p5, 2
    section Ship
    P7 Production Deployment                   :p7, after p6, 2
```

---

## Phase 1 — MVP: Capture & Organize

**Goal**: a real notes product with async ingestion — before any AI.

- Monorepo scaffold; Docker Compose (Postgres+pgvector, Redis, MinIO, API, worker, web); Alembic baseline; CI (lint, typecheck, tests).
- `identity`: Auth.js sign-in, JWT verification, workspaces, memberships, RBAC middleware, API keys.
- `notes`: CRUD, versions, tags, collections, importance, custom metadata, soft delete.
- `ingestion`: upload + URL endpoints; extractors for **markdown, txt, PDF, DOCX, HTML/URL**; clean + normalize; Celery pipeline with stage checkpoints, retries, job status API + SSE. *(Images/OCR and audio land in Phase 2 with the rest of the heavier AI machinery.)*
- Frontend: app shell (sidebar, dark mode, responsive), notes list, TipTap markdown editor with `[[wikilink]]` support, note detail, tags/collections, upload with job progress, settings.
- Platform: structured logging, error taxonomy, rate limiting, audit log, config management.

**Exit criteria**: upload a 50-page PDF → readable markdown note in <60s; full CRUD; multi-user workspace with roles enforced; test suite green in CI.

## Phase 2 — RAG: Search & Chat

**Goal**: talk to your knowledge.

- `enrichment`: chunking, embedding (Voyage + provider abstraction), the single structured enrichment call (summary, keywords, topics, category, action items, questions, entity extraction — *stored*, graph comes in P3), OCR + audio transcription extractors.
- `search`: hybrid vector+FTS with RRF, metadata filters, query rewrite, suggest endpoint.
- `chat`: conversations, RAG loop, citations, SSE streaming, conversation memory.
- Frontend: ⌘K command palette + search page with filters and score explanations; chat UI with streaming and citation chips; enrichment panel on note detail (summary, keywords, action items).
- Backfill command: (re-)enrich existing corpus with progress tracking.

**Exit criteria**: natural-language questions get cited answers from your notes; search understands intent ("that article about vector databases I saved last month"); zero-result honesty in chat.

## Phase 3 — Knowledge Graph

**Goal**: the second brain becomes a *network*, not a pile.

- `knowledge`: entities table + resolution (exact/alias/embedding), edges with provenance/confidence/evidence, traversal API (bounded recursive CTEs), backlinks, wikilink → edge sync, entity merge.
- Pipeline gains `resolve_entities` + `link` stages; `similar_to` edges on ingest.
- Search gains graph expansion; chat retrieval gains entity-scoped mode ("summarize project X").
- Frontend: interactive graph view (react-force-graph — filter by type/relation, expand on click, jump to note), backlinks panel, entity pages (person/project/concept hubs).

**Exit criteria**: "show me everything connected to [project]" works visually and via API; entity pages aggregate all mentions; AI-created edges show evidence and are deletable.

## Phase 4 — AI Agents

**Goal**: knowledge that works for you.

- `agents`: generic tool-calling loop (step/token budgets, audit), tool registry over existing services, agent registry (Research, Writing, Meeting, Code Assistant first; Planning, PM, Learning Coach as their data arrives in P5/P6).
- Draft-mode note creation; tool-call transparency events in the streaming contract.
- Writing Assistant endpoint (grounded drafts with per-section citations).
- Frontend: agent picker in chat, tool-call activity display, draft review/publish flow.

**Exit criteria**: Research Agent produces a multi-source cited report including a "gaps" section; Writing Agent drafts an article traceable to your notes; every agent action visible and reversible.

## Phase 5 — Productivity & Smart Connections

**Goal**: the system compounds and keeps you on track.

- `productivity`: tasks (extracted action items → real tasks), deadlines from detected dates, Celery Beat daily/weekly/monthly reviews, meeting summaries, calendar aggregation.
- `connections`: full detection suite (duplicates, similar, contradictions, outdated, orphans, missing refs, gaps, suggested links) + findings inbox with accept/dismiss.
- Planning Agent + Project Manager agent activate.
- Frontend: dashboard (reviews, tasks, deadlines, findings inbox), tasks board, calendar view, projects view.

**Exit criteria**: morning dashboard shows yesterday's digest, due tasks, and new findings; contradiction detection catches a planted contradiction pair; reviews generate on schedule.

## Phase 6 — Learning Mode

**Goal**: retention, not just retrieval.

- `learning`: flashcards from enrichment candidates, FSRS scheduler, study queue, quizzes with scoring + explanations, progress analytics (retention, streaks, weak topics), revision reminders via reviews.
- Learning Coach agent activates.
- Frontend: study session UI (keyboard-first), quiz UI, learning dashboard.

**Exit criteria**: ingest a book's notes → study deck with a working FSRS schedule; quiz scores feed weak-topic recommendations.

## Phase 7 — Production Deployment & Hardening

**Goal**: SaaS-grade operations.

- Kubernetes manifests/Helm (API, workers by queue, beat, frontend), HPA, secrets via External Secrets.
- GitHub Actions: build → test → scan (SAST + dependency + container) → push → staged deploy with migration gate.
- Full OTel wiring, Grafana dashboards, alert rules, SLOs (search p95 < 500ms, ingestion p95 < 90s).
- Security hardening pass: RLS verification tests, rate-limit tuning, presigned-upload audit, penetration checklist, backup/restore drill + PITR.
- Load testing: seeded corpus of 10M chunks; partition and index tuning to meet SLOs.
- Docs: self-hosting guide, ops runbook.

**Exit criteria**: one-command self-host deploy; staging environment survives load test at target SLOs; restore drill documented and rehearsed.

---

## Working Agreement

- Implementation proceeds **one phase at a time**; each phase ends with a demo and explicit confirmation before the next begins.
- Every phase ships its own tests (unit: domain/application with fakes; integration: real Postgres/Redis via testcontainers; e2e: API flows + Playwright for critical UI).
- Migrations are forward-only and reversible-by-restore; every phase's Compose stack upgrades cleanly from the previous phase's data.
