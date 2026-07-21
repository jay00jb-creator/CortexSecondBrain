"""Phase 2: chunks (partitioned, pgvector), enrichments, conversations.

Revision ID: 0002_phase2_rag
Revises: 0001_phase1
Create Date: 2026-07-19
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

from app.core.config import get_settings

revision = "0002_phase2_rag"
down_revision = "0001_phase1"
branch_labels = None
depends_on = None

CHUNK_PARTITIONS = 8


def upgrade() -> None:
    dim = get_settings().embedding_dim

    # --- chunks: hash-partitioned by workspace_id, the scale-critical table ---
    op.execute(
        f"""
        CREATE TABLE chunks (
            workspace_id  uuid NOT NULL,
            id            uuid NOT NULL,
            note_id       uuid NOT NULL REFERENCES notes(id) ON DELETE CASCADE,
            seq           integer NOT NULL,
            heading_path  text,
            text          text NOT NULL,
            token_count   integer NOT NULL,
            embedding     vector({dim}),
            embedding_model text,
            tsv           tsvector GENERATED ALWAYS AS (to_tsvector('english', text)) STORED,
            created_at    timestamptz NOT NULL DEFAULT now(),
            PRIMARY KEY (workspace_id, id)
        ) PARTITION BY HASH (workspace_id)
        """
    )
    for remainder in range(CHUNK_PARTITIONS):
        op.execute(
            f"CREATE TABLE chunks_p{remainder} PARTITION OF chunks "
            f"FOR VALUES WITH (MODULUS {CHUNK_PARTITIONS}, REMAINDER {remainder})"
        )
    op.execute("CREATE INDEX idx_chunks_note ON chunks (note_id)")
    op.execute("CREATE INDEX idx_chunks_tsv ON chunks USING gin (tsv)")
    op.execute(
        "CREATE INDEX idx_chunks_embedding ON chunks "
        "USING hnsw (embedding vector_cosine_ops) WITH (m = 16, ef_construction = 64)"
    )

    op.create_table(
        "note_enrichments",
        sa.Column("note_id", sa.Uuid(), sa.ForeignKey("notes.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("workspace_id", sa.Uuid(), nullable=False),
        sa.Column("status", sa.Text(), nullable=False, server_default="pending"),
        sa.Column("error", sa.Text()),
        sa.Column("summary", sa.Text()),
        sa.Column("keywords", postgresql.ARRAY(sa.Text())),
        sa.Column("topics", postgresql.ARRAY(sa.Text())),
        sa.Column("category", sa.Text()),
        sa.Column("language", sa.Text()),
        sa.Column("questions", postgresql.JSONB()),
        sa.Column("action_items", postgresql.JSONB()),
        sa.Column("detected_dates", postgresql.JSONB()),
        sa.Column("entities", postgresql.JSONB()),
        sa.Column("pipeline_version", sa.Text(), nullable=False, server_default="p2.0"),
        sa.Column("model_used", sa.Text()),
        sa.Column("enriched_at", sa.DateTime(timezone=True)),
        sa.CheckConstraint(
            "status IN ('pending','running','done','failed')", name="ck_note_enrichments_status"
        ),
    )
    op.create_index("idx_note_enrichments_ws", "note_enrichments", ["workspace_id"])

    op.create_table(
        "conversations",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("workspace_id", sa.Uuid(), sa.ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False),
        sa.Column("user_id", sa.Uuid(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("title", sa.Text()),
        sa.Column("agent", sa.Text()),
        sa.Column("memory_summary", sa.Text()),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index(
        "idx_conversations_ws_user", "conversations",
        ["workspace_id", "user_id", sa.text("updated_at DESC")],
    )

    op.create_table(
        "messages",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("conversation_id", sa.Uuid(), sa.ForeignKey("conversations.id", ondelete="CASCADE"), nullable=False),
        sa.Column("role", sa.Text(), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("tool_calls", postgresql.JSONB()),
        sa.Column("tokens_in", sa.Integer()),
        sa.Column("tokens_out", sa.Integer()),
        sa.Column("model", sa.Text()),
        sa.Column("latency_ms", sa.Integer()),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.CheckConstraint("role IN ('user','assistant','tool')", name="ck_messages_role"),
    )
    op.create_index("idx_messages_conversation", "messages", ["conversation_id", "created_at"])

    op.create_table(
        "citations",
        sa.Column("message_id", sa.Uuid(), sa.ForeignKey("messages.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("marker", sa.Integer(), primary_key=True),
        sa.Column("note_id", sa.Uuid(), nullable=False),
        sa.Column("chunk_id", sa.Uuid()),
        sa.Column("note_title", sa.Text()),
        sa.Column("snippet", sa.Text()),
    )


def downgrade() -> None:
    op.drop_table("citations")
    op.drop_table("messages")
    op.drop_table("conversations")
    op.drop_table("note_enrichments")
    op.execute("DROP TABLE chunks")
