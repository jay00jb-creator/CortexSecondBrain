# Phase 4 — Agent Studio + Runtime AI Settings (Delivered)

*(Phase 3, the Knowledge Graph, was deliberately skipped at the user's request and can slot back in later — agents lean on Phase 2's hybrid search instead of graph traversal.)*

## 1. Goals

1. **Agent Studio**: build custom AI agents in the UI — CrewAI's mental model (role / goal / backstory / task pipelines) executed natively by our own runtime, tenant-scoped and draft-safe. A deliberate decision *against* adopting CrewAI/Dify/Flowise: multi-agent delegation multiplies LLM calls beyond what CPU-local 3B models can afford, and external frameworks bypass our safety/audit layer. Agent definitions are data, so a heavier execution engine can be added later without changing what users built.
2. **Runtime AI settings**: select/configure the LLM endpoint and every model role from the UI — no `.env` edits, no restarts. Built for the planned hardware upgrade: point at a bigger Ollama box or pick larger models from a dropdown when they arrive.

## 2. Runtime AI settings (Phase 2 enhancement)

- `workspaces.settings["ai"]` overrides env defaults, resolved per request via `resolve_ai_config()` (`app/providers/config.py`). Env vars are now just defaults for fresh workspaces.
- Provider adapters take endpoint/keys explicitly; the factory caches per (provider, model, endpoint, key) so workspaces never share the wrong client.
- **Settings → AI Models card**: Ollama endpoint with live connectivity check and installed-model discovery (`GET /ai/models` proxies `/api/tags`), dropdowns for chat/agent/enrichment/fast roles, embedding model (dimension-validated at save; changing it triggers an automatic workspace-wide re-embed job), optional Anthropic key (masked, admin-only) which unlocks Claude entries in every dropdown, and test buttons (`POST /ai/test`) reporting latency.
- Guardrail: `embedding_dim` is fixed by the pgvector schema and not overridable; a mismatched embedding model is rejected at save time with the measured dimension.

## 3. Agent Studio

**Definition = data** (`agents` table): name/icon/description, role, goal, backstory, instructions, tool allowlist, knowledge scope (tag/collection), output type (`answer` | `draft`), optional sequential task pipeline (≤5 steps). Four templates (Research, Writing, Meeting, Code Assistant) seed per workspace on first use; editing a template makes it yours.

**Runtime** (`app/modules/agents/runtime.py`) — playbook-first, reliable on 3B, scales with bigger models:
```
plan queries (fast model, structured) → scoped hybrid retrieval → full-read top notes
→ sequential task pipeline (last step streams) → [n] citations → optional draft note
```
Every phase streams SSE events (`run_start`, `tool_call`/`tool_result`, `task_start`/`task_done`, `delta`, `citation`, `draft_created`, `run_end`); every run is recorded in `agent_runs` with steps and latency.

**Safety by construction**: tools are 3 tenant-scoped wrappers (`search_notes`, `read_note`, `create_draft_note`); agents can never modify or delete existing notes. Drafts (`notes.is_draft`) are excluded from search/RAG until the user publishes (which then triggers enrichment); the note page shows a Publish/Discard banner.

**UI**: `/agents` gallery (tool badges, pipeline badge, template badge) with form-based editor (tools checkboxes, scope pickers, task list) and a Run dialog streaming live activity; the chat composer has an agent picker — agent-bound conversations route through the runtime with 🔧 activity lines and draft chips in the thread.

## 4. API additions

```
GET/PATCH /ai/settings      effective config (keys masked) / admin update
GET  /ai/models             Ollama discovery (+Claude menu when key set)
POST /ai/test               {kind: chat|embedding, model?} → ok/latency/dims
GET/POST /agents            list (seeds templates, returns tool catalog) / create
GET/PATCH/DELETE /agents/{id}
POST /agents/{id}/run       SSE agent run
GET  /agents/runs           recent runs (observability)
POST /conversations         now accepts agent_id
GET  /notes?drafts=...      include | only | exclude
PATCH /notes/{id}           now accepts is_draft (publish)
```

## 5. Tests

- Unit (57 total): AI config resolution (overrides/fallbacks/dim lock), agent schema validation (tool allowlist, scope sanitization, task cap, **templates must pass user-agent validation**), plus all prior suites.
- Integration (`test_agents_flow.py`): settings defaults/discovery/update/clear/bad-input-422, embedding test (768 dims), template seeding, agent CRUD validation, **custom answer-agent run** (SSE completes, uses tools, answer contains planted fact), **draft-agent run** (draft created → excluded from search → publish flips it), agent-conversation binding.

## 6. Known limits

- Free-form tool-loop mode (model chooses tools dynamically) is deliberately absent — the playbook runtime is the honest fit for 3B models. The runtime is structured so a looped executor can be added as an alternative strategy when a stronger `model_agent` is configured.
- Agent runs are synchronous SSE (1–4 min on this hardware); background/queued runs with notification are a Phase 5 candidate.
- API keys stored in workspace settings are plaintext in Postgres (lab instance); envelope encryption is on the Phase 7 hardening list.
