# 05 — API Design

REST, versioned under `/api/v1`, fully described by OpenAPI (FastAPI auto-generates; the frontend's typed client is generated from the spec in CI, so drift fails the build). GraphQL intentionally deferred — see architecture doc §2.

## Conventions

- **Auth**: `Authorization: Bearer <JWT>` (sessions) or `X-API-Key` (programmatic). Every request resolves to `(user, workspace, role)`.
- **Workspace scoping**: `X-Workspace-Id` header on all tenant routes.
- **Errors**: RFC 7807 `application/problem+json` — `{type, title, status, detail, instance, errors[]}`.
- **Pagination**: cursor-based (`?cursor=...&limit=50`), `X-Next-Cursor` response header. Offset pagination is banned (dies at scale).
- **Async operations** return `202` with a `job` resource to poll, plus SSE for push.
- **Idempotency**: mutating endpoints accept `Idempotency-Key` header (stored 24h in Redis).
- **Rate limits**: per-workspace token bucket; `429` with `Retry-After`. Headers: `X-RateLimit-Limit/Remaining/Reset`.

## Endpoint Catalog

### Identity & Workspace
```
POST   /auth/token                    exchange provider credential for API JWT
GET    /me                            profile + memberships
POST   /workspaces                    create workspace
GET    /workspaces/{id}               details + settings
PATCH  /workspaces/{id}               update settings (admin)
GET    /workspaces/{id}/members       list members
POST   /workspaces/{id}/members       invite (admin)
PATCH  /workspaces/{id}/members/{uid} change role (admin)
POST   /api-keys                      create (returns plaintext once)
GET    /api-keys                      list (hashes only)
DELETE /api-keys/{id}                 revoke
```

### Notes & Content
```
POST   /notes                         create manual note
GET    /notes                         list (filters: tag, collection, source_type,
                                      importance, date range, status; cursor)
GET    /notes/{id}                    note + enrichment + tags + backlinks + attachments
PATCH  /notes/{id}                    update (creates note_version)
DELETE /notes/{id}                    soft delete
GET    /notes/{id}/versions           history
GET    /notes/{id}/backlinks          incoming edges
GET    /notes/{id}/related            similar_to neighbors + shared-entity notes
POST   /notes/{id}/links              manual link {dst_id, relation}
DELETE /links/{edge_id}               remove link

POST   /ingest/upload                 multipart file → 202 {note_id, job_id}
POST   /ingest/url                    {url} → 202
POST   /ingest/batch                  multiple files → 202 [{...}]
GET    /jobs/{id}                     pipeline status per stage
GET    /events                        SSE: job updates, new findings (workspace stream)

GET|POST         /tags                list / create
PATCH|DELETE     /tags/{id}
GET|POST         /collections         list / create
GET|PATCH|DELETE /collections/{id}
POST   /collections/{id}/notes        add note
DELETE /collections/{id}/notes/{nid}  remove note
GET    /attachments/{id}/download     presigned S3 URL (short TTL)
```

### Search
```
POST   /search                        {query, filters?, mode?: hybrid|vector|keyword, limit?}
                                      → results with score breakdown + highlight snippets
GET    /search/suggest?q=             typeahead: titles, tags, entities
```

### Knowledge Graph
```
GET    /graph                         viewport query: {center?, types?, relations?,
                                      depth≤3, limit} → {nodes[], edges[]}
GET    /graph/entities                list/search entities (type, query, cursor)
GET    /graph/entities/{id}           entity + mentioning notes + neighbors
PATCH  /graph/entities/{id}           rename, edit aliases/description
POST   /graph/entities/{id}/merge     merge duplicate entities (admin-confirmable)
POST   /graph/traverse                {start, relations?, depth, direction} → paths
```

### Chat & Agents
```
POST   /conversations                 create {agent?: research|writing|...}
GET    /conversations                 list (cursor)
GET    /conversations/{id}            with messages + citations
DELETE /conversations/{id}
POST   /conversations/{id}/messages   send → SSE stream (tokens, tool events, citations)
GET    /agents                        registry: names, descriptions, tool lists
```

### Smart Connections
```
GET    /findings                      inbox (kind, status filters; cursor)
POST   /findings/{id}/accept          apply (create edge / flag merge)
POST   /findings/{id}/dismiss         dismiss (never re-raised)
```

### Productivity
```
GET|POST         /tasks               list (status, due, project) / create
PATCH  /tasks/{id}                    update status/due/assign
GET    /reviews?kind=daily|weekly|monthly&period=   generated reviews
POST   /reviews/generate              on-demand generation → 202
GET    /calendar?from=&to=            notes, tasks, deadlines, detected dates in range
```

### Learning
```
GET    /flashcards                    list (note, state, due filters)
POST   /flashcards                    manual create
GET    /study/queue                   due cards (FSRS order)
POST   /study/review                  {flashcard_id, rating: 1..4} → next due
POST   /quizzes/generate              {topic | note_ids | collection_id} → quiz
POST   /quizzes/{id}/submit           answers → score + explanations
GET    /learning/progress             streaks, retention, weak topics
```

### Writing Assistant
```
POST   /writing/drafts                {kind: blog|article|doc|email|plan, topic,
                                      scope?: collection/tags/entities} → 202 job
                                      → draft note (draft=true) with per-section citations
```

### Analytics & Admin
```
GET    /analytics/overview            note counts, growth, top entities/tags, activity
GET    /analytics/usage               tokens, storage, searches (metering)
GET    /audit-log                     admin, cursor, filterable
GET    /healthz | /readyz             liveness/readiness
GET    /metrics                       Prometheus (internal network only)
```

## Streaming Contract (chat)

`POST /conversations/{id}/messages` responds `text/event-stream`:

```
event: message_start     data: {"message_id": "..."}
event: delta             data: {"text": "..."}
event: tool_call         data: {"tool": "search_notes", "args_preview": "..."}   (agents)
event: tool_result       data: {"tool": "search_notes", "summary": "8 notes"}
event: citation          data: {"marker": 1, "note_id": "...", "chunk_id": "...", "title": "..."}
event: message_end       data: {"tokens_in": n, "tokens_out": n, "stop_reason": "..."}
event: error             data: {"type": "...", "detail": "..."}
```

## Versioning & Deprecation

- Breaking changes → `/api/v2`; additive changes are non-breaking by contract (clients must ignore unknown fields).
- Deprecated endpoints emit `Deprecation` + `Sunset` headers for ≥ 90 days.
