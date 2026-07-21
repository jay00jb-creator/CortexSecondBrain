# Phase 2 — RAG: Search & Chat (Delivered)

## 1. Goals

Talk to your knowledge: every note is chunked, embedded, and enriched by AI after capture; hybrid semantic+keyword search understands intent; chat answers questions from your notes with citations — **fully local by default** via the host's Ollama.

## 2. Architecture additions

- **Provider layer** (`app/providers/`): `LLMProvider` and `EmbeddingProvider` ports with adapters for **Ollama** (default), **Anthropic** and **Voyage** (optional, key-activated). Model strings are `provider:model` env values; one 3B model (`qwen2.5:3b`) serves chat/enrichment/fast roles so only one model stays resident in RAM; `nomic-embed-text` (768-dim) does embeddings. Containers reach the host's native Ollama at `host.docker.internal:11434`.
- **Enrichment pipeline** (`enrichment` module): decoupled Celery task `chunk → embed → enrich` fired after capture completes and after content edits. Capture never blocks on AI: notes are `ready` before enrichment starts; failures land on `note_enrichments.status`, never on the note.
- **Chunking**: heading-aware recursive splitter (~1800 chars, 200 overlap, heading-path context, code-fence aware) — deterministic and unit-tested.
- **Enrichment**: ONE schema-constrained LLM call (Ollama's `format` JSON-schema mode, validation + one repair retry) returning summary, keywords, topics, category, language, action items, questions-answered, entities, detected dates.
- **Hybrid search** (`search` module): pgvector HNSW cosine + Postgres FTS over chunks, fused with Reciprocal Rank Fusion (k=60), tenant-filtered, metadata filters (tag/collection/source), best-chunk-per-note grouping. **Degrades to keyword-only when Ollama is down** (`mode_used: keyword_fallback`).
- **RAG chat** (`chat` module): conversations + messages + citations; retrieval → numbered context blocks → streaming SSE reply; `[n]` markers the model uses are resolved into citation rows and clickable chips; honesty rule ("couldn't find this in your notes"); prompt-injection framing (note content is data, not instructions).
- **New extractors**: images via Tesseract OCR, audio via faster-whisper (CPU/int8, model cached in a Docker volume).

## 3. Schema (migration 0002)

- `chunks` — **hash-partitioned by workspace_id (8 partitions)**, `vector(768)` embeddings (dim from `EMBEDDING_DIM` at migration time), generated `tsv`, HNSW + GIN indexes, `embedding_model` per row for future re-embedding migrations.
- `note_enrichments` — one row per note, `status` pending|running|done|failed, versioned by `pipeline_version`.
- `conversations`, `messages`, `citations`.

## 4. API additions

```
GET  /notes/{id}/enrichment       AI insights for a note
POST /search                      {query, mode: hybrid|vector|keyword, filters, limit}
POST /conversations               create chat
GET  /conversations[/{id}]        list / detail with messages+citations
DELETE /conversations/{id}
POST /conversations/{id}/messages SSE stream: message_start, delta, citation, message_end, error
```

## 5. UI additions

- **Search page** (`/search`): natural-language input, Hybrid/Semantic/Keyword mode pills, result cards with heading path, snippet, match-type icons, RRF score; fallback badge when semantic is unavailable. Topbar search now lands here.
- **Chat page** (`/chat`): conversation list, streaming bubbles, clickable citation chips → notes, local-model latency expectations set in the empty state.
- **Note page**: "AI Insights" panel (summary, category, keywords, action items, questions) with live polling while enrichment runs.

## 6. Tests

- Unit (45 total): chunking (heading paths, overlap, code fences, determinism), RRF fusion math, model-string parsing, plus all Phase 1 suites.
- Integration (`test_rag_flow.py`, skips if Ollama unreachable): create fact-note → wait for enrichment `done` → semantic search finds it without keyword overlap → keyword mode works → chat answer contains the fact (MQTT port 1883) with persisted user/assistant messages.

## 7. Configuration

New env vars (see `.env.example`): `OLLAMA_BASE_URL`, `MODEL_CHAT/ENRICHMENT/FAST`, `EMBEDDING_MODEL`, `EMBEDDING_DIM`, `WHISPER_MODEL`, optional `ANTHROPIC_API_KEY`/`VOYAGE_API_KEY`. Switching chat to Claude later is one env change: `MODEL_CHAT=anthropic:claude-haiku-4-5`.

## 8. Known limits / deferred

- No reranker yet (planned P2.5+ per architecture doc) — RRF-only fusion.
- Query rewrite/decomposition deferred (3B latency budget); retrieval uses the raw question.
- Conversation memory summarization task is scaffolded in the schema (`memory_summary`) but not yet auto-refreshed; history window is the last 10 messages.
- Whisper `base` model downloads (~74MB) on first audio ingest — first transcription is slow.
- Backfill: editing any pre-Phase-2 note re-enriches it; a bulk backfill command ships with Phase 3's entity work (which will need a full re-pass anyway).
