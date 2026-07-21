# 03 — Data Model

PostgreSQL 16 with `pgvector`, `pg_trgm`, and `uuid-ossp`. All primary keys are UUIDv7 (time-ordered — index-friendly). Every tenant-owned table carries `workspace_id` with a composite index leading on it. Soft deletes (`deleted_at`) on user-facing content; hard deletes via retention jobs.

## Entity-Relationship Overview

```mermaid
erDiagram
    WORKSPACE ||--o{ MEMBERSHIP : has
    USER ||--o{ MEMBERSHIP : has
    WORKSPACE ||--o{ NOTE : contains
    NOTE ||--o{ CHUNK : "split into"
    NOTE ||--|| NOTE_ENRICHMENT : "enriched as"
    NOTE ||--o{ ATTACHMENT : has
    NOTE }o--o{ TAG : tagged
    NOTE }o--o{ COLLECTION : "grouped in"
    WORKSPACE ||--o{ ENTITY : contains
    NOTE }o--o{ ENTITY : mentions
    ENTITY ||--o{ EDGE : "src/dst"
    NOTE ||--o{ EDGE : "src/dst"
    NOTE ||--o{ TASK : "extracted from"
    NOTE ||--o{ FLASHCARD : generates
    FLASHCARD ||--o{ REVIEW_LOG : reviewed
    WORKSPACE ||--o{ CONVERSATION : has
    CONVERSATION ||--o{ MESSAGE : has
    MESSAGE ||--o{ CITATION : cites
    NOTE ||--o{ INGESTION_JOB : "processed by"
```

## Identity & Tenancy

```sql
CREATE TABLE users (
    id              UUID PRIMARY KEY,
    email           CITEXT UNIQUE NOT NULL,
    display_name    TEXT NOT NULL,
    avatar_url      TEXT,
    auth_provider   TEXT NOT NULL,              -- 'credentials' | 'google' | 'github' | 'clerk'
    auth_subject    TEXT,                       -- provider subject id
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE workspaces (
    id              UUID PRIMARY KEY,
    name            TEXT NOT NULL,
    slug            CITEXT UNIQUE NOT NULL,
    settings        JSONB NOT NULL DEFAULT '{}',   -- default models, chunking params, etc.
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE memberships (
    workspace_id    UUID NOT NULL REFERENCES workspaces(id),
    user_id         UUID NOT NULL REFERENCES users(id),
    role            TEXT NOT NULL CHECK (role IN ('owner','admin','editor','viewer')),
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (workspace_id, user_id)
);

CREATE TABLE api_keys (
    id              UUID PRIMARY KEY,
    workspace_id    UUID NOT NULL REFERENCES workspaces(id),
    name            TEXT NOT NULL,
    key_hash        TEXT NOT NULL,              -- SHA-256; plaintext shown once
    scopes          TEXT[] NOT NULL,            -- e.g. {notes:write, search:read}
    last_used_at    TIMESTAMPTZ,
    expires_at      TIMESTAMPTZ,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now()
);
```

## Notes & Content

```sql
CREATE TABLE notes (
    id              UUID PRIMARY KEY,
    workspace_id    UUID NOT NULL REFERENCES workspaces(id),
    title           TEXT NOT NULL,
    content_md      TEXT NOT NULL DEFAULT '',     -- canonical markdown
    content_text    TEXT NOT NULL DEFAULT '',     -- plain text (search/embedding source)
    source_type     TEXT NOT NULL CHECK (source_type IN
                      ('manual','markdown','text','pdf','docx','html','url','image','audio','api')),
    source_url      TEXT,
    importance      SMALLINT NOT NULL DEFAULT 3 CHECK (importance BETWEEN 1 AND 5),
    status          TEXT NOT NULL DEFAULT 'pending' CHECK (status IN
                      ('pending','processing','ready','failed')),
    metadata        JSONB NOT NULL DEFAULT '{}',  -- user custom metadata
    tsv             TSVECTOR GENERATED ALWAYS AS
                      (setweight(to_tsvector('english', coalesce(title,'')), 'A') ||
                       setweight(to_tsvector('english', left(coalesce(content_text,''), 100000)), 'C')) STORED,
    created_by      UUID REFERENCES users(id),
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    deleted_at      TIMESTAMPTZ
);
CREATE INDEX idx_notes_ws_updated ON notes (workspace_id, updated_at DESC) WHERE deleted_at IS NULL;
CREATE INDEX idx_notes_tsv ON notes USING GIN (tsv);
CREATE INDEX idx_notes_metadata ON notes USING GIN (metadata jsonb_path_ops);

CREATE TABLE note_versions (                      -- append-only history
    id              UUID PRIMARY KEY,
    note_id         UUID NOT NULL REFERENCES notes(id),
    content_md      TEXT NOT NULL,
    title           TEXT NOT NULL,
    version         INTEGER NOT NULL,
    created_by      UUID,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (note_id, version)
);

CREATE TABLE attachments (
    id              UUID PRIMARY KEY,
    workspace_id    UUID NOT NULL,
    note_id         UUID NOT NULL REFERENCES notes(id),
    filename        TEXT NOT NULL,
    mime_type       TEXT NOT NULL,
    size_bytes      BIGINT NOT NULL,
    sha256          TEXT NOT NULL,                -- dedupe + integrity
    storage_key     TEXT NOT NULL,                -- s3 object key
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE tags (
    id              UUID PRIMARY KEY,
    workspace_id    UUID NOT NULL,
    name            CITEXT NOT NULL,
    color           TEXT,
    UNIQUE (workspace_id, name)
);
CREATE TABLE note_tags (
    note_id UUID REFERENCES notes(id),
    tag_id  UUID REFERENCES tags(id),
    source  TEXT NOT NULL DEFAULT 'user' CHECK (source IN ('user','ai')),
    PRIMARY KEY (note_id, tag_id)
);

CREATE TABLE collections (
    id UUID PRIMARY KEY, workspace_id UUID NOT NULL,
    name TEXT NOT NULL, description TEXT, icon TEXT,
    parent_id UUID REFERENCES collections(id),      -- nested collections
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE TABLE collection_notes (
    collection_id UUID REFERENCES collections(id),
    note_id UUID REFERENCES notes(id),
    position INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY (collection_id, note_id)
);
```

## Chunks & Embeddings (the scale-critical table)

```sql
CREATE TABLE chunks (
    id              UUID NOT NULL,
    workspace_id    UUID NOT NULL,
    note_id         UUID NOT NULL,
    seq             INTEGER NOT NULL,             -- order within note
    heading_path    TEXT,                         -- "Chapter 2 > Section 2.3"
    text            TEXT NOT NULL,
    token_count     INTEGER NOT NULL,
    embedding       VECTOR(1024),                 -- dimension of active model
    embedding_model TEXT NOT NULL,                -- enables re-embedding migrations
    tsv             TSVECTOR GENERATED ALWAYS AS (to_tsvector('english', text)) STORED,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (workspace_id, id)
) PARTITION BY HASH (workspace_id);
-- 16 partitions initially; per-partition indexes:
--   HNSW  ON (embedding vector_cosine_ops)
--   GIN   ON (tsv)
--   BTREE ON (workspace_id, note_id)
```

## Enrichment (AI-derived, versioned by pipeline)

```sql
CREATE TABLE note_enrichments (
    note_id           UUID PRIMARY KEY REFERENCES notes(id),
    workspace_id      UUID NOT NULL,
    summary           TEXT,
    keywords          TEXT[],
    topics            TEXT[],
    category          TEXT,                       -- meeting|reference|journal|idea|task|book|article|...
    questions         JSONB,                      -- ["What does X mean?", ...]
    action_items      JSONB,                      -- [{text, due_date?, assignee?}]
    detected_dates    JSONB,                      -- [{date, context}]
    language          TEXT,
    sentiment         TEXT,
    pipeline_version  TEXT NOT NULL,              -- re-run enrichment when pipeline evolves
    model_used        TEXT NOT NULL,
    enriched_at       TIMESTAMPTZ NOT NULL DEFAULT now()
);
```

## Knowledge Graph

```sql
CREATE TABLE entities (
    id              UUID PRIMARY KEY,
    workspace_id    UUID NOT NULL,
    type            TEXT NOT NULL CHECK (type IN
                      ('person','organization','project','concept','technology',
                       'book','meeting','event','location','product')),
    name            TEXT NOT NULL,
    canonical_key   TEXT NOT NULL,               -- normalized for resolution: "jaykumar-bharadwa"
    aliases         TEXT[] NOT NULL DEFAULT '{}',
    description     TEXT,
    metadata        JSONB NOT NULL DEFAULT '{}',
    embedding       VECTOR(1024),                -- for entity-similarity resolution
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (workspace_id, type, canonical_key)
);

CREATE TABLE note_entities (                     -- mention = implicit note→entity edge
    note_id     UUID REFERENCES notes(id),
    entity_id   UUID REFERENCES entities(id),
    mentions    INTEGER NOT NULL DEFAULT 1,
    confidence  REAL NOT NULL DEFAULT 1.0,
    PRIMARY KEY (note_id, entity_id)
);

CREATE TABLE edges (
    id           UUID PRIMARY KEY,
    workspace_id UUID NOT NULL,
    src_kind     TEXT NOT NULL CHECK (src_kind IN ('note','entity')),
    src_id       UUID NOT NULL,
    dst_kind     TEXT NOT NULL CHECK (dst_kind IN ('note','entity')),
    dst_id       UUID NOT NULL,
    relation     TEXT NOT NULL,       -- works_on | attended | discusses | depends_on | part_of |
                                      -- similar_to | contradicts | references | authored | uses | ...
    weight       REAL NOT NULL DEFAULT 1.0,
    provenance   TEXT NOT NULL CHECK (provenance IN ('user','ai','wikilink','import')),
    confidence   REAL,                            -- when provenance = 'ai'
    evidence     TEXT,                            -- snippet justifying an AI edge
    created_at   TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (workspace_id, src_kind, src_id, dst_kind, dst_id, relation)
);
CREATE INDEX idx_edges_src ON edges (workspace_id, src_kind, src_id);
CREATE INDEX idx_edges_dst ON edges (workspace_id, dst_kind, dst_id);
```

Backlinks are a query, not a table: `SELECT * FROM edges WHERE dst_id = :note_id`. Bidirectional links are two directed edges or a symmetric relation rendered both ways. `[[Wikilinks]]` typed in the editor create `provenance='wikilink'` edges on save.

Traversal uses bounded recursive CTEs (depth ≤ 3, fan-out capped, tenant-filtered) — see 04.

## Ingestion Pipeline State

```sql
CREATE TABLE ingestion_jobs (
    id              UUID PRIMARY KEY,
    workspace_id    UUID NOT NULL,
    note_id         UUID REFERENCES notes(id),
    status          TEXT NOT NULL DEFAULT 'queued' CHECK (status IN
                      ('queued','running','completed','failed','cancelled')),
    stages          JSONB NOT NULL DEFAULT '{}', -- {extract: done, chunk: done, embed: running, ...}
    error           TEXT,
    attempts        INTEGER NOT NULL DEFAULT 0,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT now()
);
```

## Chat & RAG

```sql
CREATE TABLE conversations (
    id UUID PRIMARY KEY, workspace_id UUID NOT NULL, user_id UUID NOT NULL,
    title TEXT, agent TEXT,                        -- null = plain RAG chat
    memory_summary TEXT,                           -- rolling compressed memory
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE messages (
    id UUID PRIMARY KEY, conversation_id UUID NOT NULL REFERENCES conversations(id),
    role TEXT NOT NULL CHECK (role IN ('user','assistant','tool')),
    content TEXT NOT NULL,
    tool_calls JSONB,                              -- agent tool invocations
    tokens_in INTEGER, tokens_out INTEGER, model TEXT, latency_ms INTEGER,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE citations (
    message_id UUID REFERENCES messages(id),
    marker INTEGER NOT NULL,                       -- [1], [2] in the answer
    note_id UUID NOT NULL, chunk_id UUID,
    snippet TEXT,
    PRIMARY KEY (message_id, marker)
);
```

## Productivity & Learning

```sql
CREATE TABLE tasks (
    id UUID PRIMARY KEY, workspace_id UUID NOT NULL,
    note_id UUID REFERENCES notes(id),             -- source note, if extracted
    title TEXT NOT NULL, description TEXT,
    status TEXT NOT NULL DEFAULT 'open' CHECK (status IN ('open','in_progress','done','cancelled')),
    due_date DATE, completed_at TIMESTAMPTZ,
    project_entity_id UUID REFERENCES entities(id),
    source TEXT NOT NULL DEFAULT 'user' CHECK (source IN ('user','ai')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE flashcards (
    id UUID PRIMARY KEY, workspace_id UUID NOT NULL,
    note_id UUID NOT NULL REFERENCES notes(id),
    front TEXT NOT NULL, back TEXT NOT NULL,
    -- FSRS scheduler state
    stability REAL, difficulty REAL,
    due_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    state TEXT NOT NULL DEFAULT 'new' CHECK (state IN ('new','learning','review','relearning')),
    suspended BOOLEAN NOT NULL DEFAULT false,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE review_logs (
    id UUID PRIMARY KEY, flashcard_id UUID NOT NULL REFERENCES flashcards(id),
    user_id UUID NOT NULL,
    rating SMALLINT NOT NULL CHECK (rating BETWEEN 1 AND 4),  -- again/hard/good/easy
    reviewed_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    elapsed_days REAL, scheduled_days REAL
);

CREATE TABLE generated_reviews (                   -- daily/weekly/monthly documents
    id UUID PRIMARY KEY, workspace_id UUID NOT NULL,
    kind TEXT NOT NULL CHECK (kind IN ('daily','weekly','monthly')),
    period_start DATE NOT NULL, period_end DATE NOT NULL,
    content_md TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (workspace_id, kind, period_start)
);
```

## Smart Connections & Platform

```sql
CREATE TABLE connection_findings (
    id UUID PRIMARY KEY, workspace_id UUID NOT NULL,
    kind TEXT NOT NULL CHECK (kind IN
      ('duplicate','similar','contradiction','outdated','orphan','missing_ref','gap','suggested_link')),
    note_ids UUID[] NOT NULL,
    detail JSONB NOT NULL,                         -- similarity score, contradiction excerpt, etc.
    status TEXT NOT NULL DEFAULT 'open' CHECK (status IN ('open','accepted','dismissed')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE audit_log (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    workspace_id UUID, user_id UUID,
    action TEXT NOT NULL,                          -- note.create, note.delete, member.invite, ...
    resource_kind TEXT, resource_id UUID,
    ip INET, user_agent TEXT, detail JSONB,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE usage_events (                        -- SaaS metering from day one
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    workspace_id UUID NOT NULL,
    kind TEXT NOT NULL,                            -- llm_tokens, embedding_tokens, storage_bytes, searches
    quantity BIGINT NOT NULL,
    model TEXT, detail JSONB,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
```

## Design Notes

- **`content_md` is canonical; `content_text` is derived** — every extractor normalizes to markdown, then a single markdown→text step feeds search and chunking. One normalization path, ten input formats.
- **Enrichment is separate from notes** — user edits never race with AI writes; `pipeline_version` lets us re-enrich the corpus when prompts improve.
- **AI provenance everywhere** — tags, edges, tasks, and findings record whether a human or the AI created them, with confidence and evidence for AI edges. This is what makes "suggest, user confirms" enforceable.
- **`embedding_model` per chunk** — embedding migrations are a background re-embed job, not a big-bang outage.
- **Row-Level Security** enabled on all tenant tables keyed to `current_setting('app.workspace_id')` as a second line of defense behind repository-level scoping.
