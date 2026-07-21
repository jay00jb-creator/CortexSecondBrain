"""Phase 4: Agent Studio — custom agents, runs, draft notes.

Revision ID: 0003_phase4_agents
Revises: 0002_phase2_rag
Create Date: 2026-07-19
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0003_phase4_agents"
down_revision = "0002_phase2_rag"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "agents",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("workspace_id", sa.Uuid(), sa.ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("icon", sa.Text()),
        sa.Column("description", sa.Text()),
        sa.Column("role", sa.Text(), nullable=False),
        sa.Column("goal", sa.Text(), nullable=False),
        sa.Column("backstory", sa.Text()),
        sa.Column("instructions", sa.Text()),
        sa.Column("tools", postgresql.JSONB(), nullable=False, server_default='["search_notes"]'),
        sa.Column("scope", postgresql.JSONB(), nullable=False, server_default="{}"),
        sa.Column("output_type", sa.Text(), nullable=False, server_default="answer"),
        sa.Column("tasks", postgresql.JSONB(), nullable=False, server_default="[]"),
        sa.Column("is_template", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("created_by", sa.Uuid()),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.CheckConstraint("output_type IN ('answer','draft')", name="ck_agents_output_type"),
    )
    op.create_index("idx_agents_ws", "agents", ["workspace_id"])

    op.create_table(
        "agent_runs",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("workspace_id", sa.Uuid(), nullable=False),
        sa.Column("agent_id", sa.Uuid(), sa.ForeignKey("agents.id", ondelete="CASCADE"), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("conversation_id", sa.Uuid()),
        sa.Column("input", sa.Text(), nullable=False),
        sa.Column("status", sa.Text(), nullable=False, server_default="running"),
        sa.Column("steps", postgresql.JSONB(), nullable=False, server_default="[]"),
        sa.Column("result_note_id", sa.Uuid()),
        sa.Column("error", sa.Text()),
        sa.Column("latency_ms", sa.Integer()),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.CheckConstraint("status IN ('running','completed','failed')", name="ck_agent_runs_status"),
    )
    op.create_index("idx_agent_runs_ws", "agent_runs", ["workspace_id", sa.text("created_at DESC")])

    op.add_column("notes", sa.Column("is_draft", sa.Boolean(), nullable=False, server_default="false"))
    op.add_column("notes", sa.Column("created_by_agent", sa.Uuid()))


def downgrade() -> None:
    op.drop_column("notes", "created_by_agent")
    op.drop_column("notes", "is_draft")
    op.drop_table("agent_runs")
    op.drop_table("agents")
