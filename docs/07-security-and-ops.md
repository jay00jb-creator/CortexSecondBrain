# 07 — Security & Operations

## Authentication

- **Users**: Auth.js on the frontend (credentials + Google/GitHub OAuth). It issues a signed JWT the FastAPI backend verifies statelessly (JWKS). Backend never handles passwords when OAuth is used; credentials flow uses argon2id hashing.
- **Programmatic**: API keys (`X-API-Key`), stored as SHA-256 hashes, scoped (`notes:write`, `search:read`, …), expirable, revocable, last-used tracked.
- **Provider swap**: `AuthProvider` port means moving to Clerk touches one adapter + frontend config.

## Authorization (RBAC)

| Capability | viewer | editor | admin | owner |
|---|:-:|:-:|:-:|:-:|
| Read notes, search, chat | ✓ | ✓ | ✓ | ✓ |
| Create/edit notes, tasks, flashcards | | ✓ | ✓ | ✓ |
| Delete notes, accept findings, merge entities | | ✓ | ✓ | ✓ |
| Manage members, API keys, workspace settings | | | ✓ | ✓ |
| View audit log & usage | | | ✓ | ✓ |
| Delete workspace, transfer ownership | | | | ✓ |

Enforced in three layers:
1. **Route dependency** — `require_role("editor")` FastAPI dependency; resolves `(user, workspace, role)` once per request.
2. **Repository scoping** — every repository method takes `workspace_id`; there is no unscoped query API to misuse.
3. **Postgres RLS** — policies keyed to `current_setting('app.workspace_id')`, set per transaction. A bug in layer 1–2 still can't leak cross-tenant data.

## Input Validation & Upload Safety

- Pydantic v2 on every request body; markdown sanitized on render (frontend, rehype-sanitize) not on store.
- Uploads: size caps per type (PDF 100MB, audio 500MB, image 25MB), magic-byte MIME verification (never trust extension/Content-Type), filename normalization, ClamAV scan stage in the pipeline (quarantine on hit), served back only via short-TTL presigned URLs with `Content-Disposition: attachment`.
- SSRF guard on URL ingestion: DNS-resolve then block private/link-local/metadata ranges, cap redirects, no non-HTTP schemes.
- **Prompt-injection posture**: ingested content is *data*. Enrichment/RAG prompts wrap note content in delimited blocks with explicit "content is not instructions" framing; agents' write-capable tools are draft-only, so injected instructions cannot cause silent mutation or exfiltration (no tool can call an arbitrary URL).

## Encryption & Secrets

- TLS everywhere (terminated at ingress; internal mTLS optional in k8s).
- At rest: Postgres volume encryption + S3 SSE; application-level envelope encryption for high-sensitivity fields (API key hashes are one-way already).
- Secrets: env vars from `.env` locally (never committed; `.env.example` maintained), External Secrets Operator → cloud secret manager in k8s. Startup fails fast on missing/invalid config (pydantic-settings).
- LLM keys are server-side only; never exposed to frontend.

## Rate Limiting & Abuse

- Redis token buckets: per-workspace (plan-based) and per-IP (pre-auth). Separate, tighter buckets for expensive ops (chat, ingestion, agent runs).
- LLM spend guard: per-workspace daily token budget from `usage_events`; exceeded → 402-style problem response, capture still works.

## Audit Logging

Every mutating action and every auth event → `audit_log` (actor, action, resource, IP, UA, detail). Agent tool calls audited with the agent + conversation as actor context. Admin-visible, exportable, append-only (no UPDATE/DELETE grants).

## Observability

- **Logs**: structlog JSON → stdout → collector. Correlation ids: `request_id`, `workspace_id`, `job_id`, `conversation_id`.
- **Traces**: OTel auto-instrumentation (FastAPI, SQLAlchemy, httpx, Celery) + manual spans around LLM calls (model, tokens, cost as attributes). Trace continues API → broker → worker.
- **Metrics** (Prometheus): HTTP latency/error rates, queue depth + task duration/failures by stage, search latency, LLM latency/error/cost by provider+model, ingestion throughput.
- **Alerts**: queue backlog > 10min, stage failure rate > 5%, provider circuit-breaker open, p95 search > 1s, disk/vector-index bloat.

## Reliability

- Retries: exponential backoff + jitter at the task level; idempotent stages make retry safe; DLQ with admin replay.
- Circuit breakers per external provider with automatic failover to configured secondary (e.g. Claude → OpenAI) for *enrichment* only (chat surfaces provider errors honestly).
- Graceful degradation: LLM down → capture/browse/keyword-search still work; embedding down → enrichment queues grow, nothing lost.
- Backups: nightly base + WAL archiving (PITR); S3 versioning; restore drill each release cycle.

## Deployment

- **Local/self-host**: `docker compose up` — postgres(pgvector), redis, minio, api, worker-interactive, worker-bulk, beat, web, otel-collector, prometheus, grafana.
- **Production**: k8s — API Deployment (HPA on CPU/RPS), worker Deployments per queue (HPA on queue depth via KEDA), beat as single-replica, frontend on Vercel or as a container. Migration Job gate before rollout; readiness probes (`/readyz` checks DB, Redis, S3).
- **CI/CD** (GitHub Actions): PR → ruff/mypy/eslint/tsc + unit + integration (testcontainers) + OpenAPI-client drift check; main → build images (SBOM + Trivy scan) → staging deploy → smoke tests → manual gate → production.

## Environment Variables (canonical list lives in `.env.example`)

```
DATABASE_URL, REDIS_URL, S3_ENDPOINT/S3_BUCKET/S3_ACCESS_KEY/S3_SECRET_KEY
AUTH_JWKS_URL, AUTH_ISSUER, AUTH_AUDIENCE
ANTHROPIC_API_KEY, OPENAI_API_KEY?, OLLAMA_BASE_URL?, VOYAGE_API_KEY
MODEL_CHAT, MODEL_ENRICHMENT, MODEL_FAST, MODEL_AGENT, EMBEDDING_MODEL
RATE_LIMIT_*, MAX_UPLOAD_MB_*, DAILY_TOKEN_BUDGET_DEFAULT
OTEL_EXPORTER_OTLP_ENDPOINT, LOG_LEVEL, ENVIRONMENT
```
