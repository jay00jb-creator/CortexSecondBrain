from __future__ import annotations

from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.audit import write_audit
from app.core.errors import NotFoundError
from app.modules.agents.models import Agent, AgentRun
from app.modules.agents.schemas import AgentCreateIn, AgentUpdateIn
from app.modules.agents.templates import TEMPLATES
from app.modules.identity.models import User


class AgentsService:
    def __init__(self, db: Session):
        self.db = db

    def ensure_templates(self, workspace_id: UUID) -> None:
        """Seed the built-in templates the first time a workspace lists agents."""
        existing = self.db.scalar(select(Agent.id).where(Agent.workspace_id == workspace_id))
        if existing is not None:
            return
        for template in TEMPLATES:
            self.db.add(Agent(workspace_id=workspace_id, is_template=True, **template))
        self.db.commit()

    def list(self, workspace_id: UUID) -> list[Agent]:
        self.ensure_templates(workspace_id)
        return list(
            self.db.scalars(
                select(Agent)
                .where(Agent.workspace_id == workspace_id)
                .order_by(Agent.is_template.desc(), Agent.created_at)
            )
        )

    def get(self, workspace_id: UUID, agent_id: UUID) -> Agent:
        agent = self.db.get(Agent, agent_id)
        if agent is None or agent.workspace_id != workspace_id:
            raise NotFoundError("Agent not found.")
        return agent

    def create(self, workspace_id: UUID, user: User, data: AgentCreateIn) -> Agent:
        agent = Agent(
            workspace_id=workspace_id,
            created_by=user.id,
            **{**data.model_dump(), "tasks": [t.model_dump() for t in data.tasks]},
        )
        self.db.add(agent)
        write_audit(self.db, action="agent.create", workspace_id=workspace_id,
                    user_id=user.id, resource_kind="agent", detail={"name": data.name})
        self.db.commit()
        return agent

    def update(self, workspace_id: UUID, user: User, agent_id: UUID, data: AgentUpdateIn) -> Agent:
        agent = self.get(workspace_id, agent_id)
        updates = data.model_dump(exclude_unset=True)
        if "tasks" in updates and updates["tasks"] is not None:
            updates["tasks"] = [
                t.model_dump() if hasattr(t, "model_dump") else t for t in data.tasks
            ]
        for key, value in updates.items():
            if value is not None or key in ("icon", "description", "backstory", "instructions"):
                setattr(agent, key, value)
        agent.is_template = False  # an edited template becomes the user's own
        write_audit(self.db, action="agent.update", workspace_id=workspace_id,
                    user_id=user.id, resource_kind="agent", resource_id=agent.id)
        self.db.commit()
        return agent

    def delete(self, workspace_id: UUID, user: User, agent_id: UUID) -> None:
        agent = self.get(workspace_id, agent_id)
        self.db.delete(agent)
        write_audit(self.db, action="agent.delete", workspace_id=workspace_id,
                    user_id=user.id, resource_kind="agent", resource_id=agent_id)
        self.db.commit()

    def recent_runs(self, workspace_id: UUID, limit: int = 20) -> list[AgentRun]:
        return list(
            self.db.scalars(
                select(AgentRun)
                .where(AgentRun.workspace_id == workspace_id)
                .order_by(AgentRun.created_at.desc())
                .limit(limit)
            )
        )
