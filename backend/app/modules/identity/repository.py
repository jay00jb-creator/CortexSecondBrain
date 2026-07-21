from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.identity.models import Membership, User, Workspace


class UserRepository:
    def __init__(self, db: Session):
        self.db = db

    def get(self, user_id: UUID) -> User | None:
        return self.db.get(User, user_id)

    def get_by_email(self, email: str) -> User | None:
        return self.db.scalar(select(User).where(User.email == email))

    def add(self, user: User) -> User:
        self.db.add(user)
        self.db.flush()
        return user


class WorkspaceRepository:
    def __init__(self, db: Session):
        self.db = db

    def get(self, workspace_id: UUID) -> Workspace | None:
        return self.db.get(Workspace, workspace_id)

    def slug_exists(self, slug: str) -> bool:
        return self.db.scalar(select(Workspace.id).where(Workspace.slug == slug)) is not None

    def add(self, workspace: Workspace) -> Workspace:
        self.db.add(workspace)
        self.db.flush()
        return workspace

    def memberships_for_user(self, user_id: UUID) -> list[tuple[Membership, Workspace]]:
        rows = self.db.execute(
            select(Membership, Workspace)
            .join(Workspace, Workspace.id == Membership.workspace_id)
            .where(Membership.user_id == user_id)
            .order_by(Membership.created_at)
        )
        return [(m, w) for m, w in rows]

    def members_of(self, workspace_id: UUID) -> list[tuple[Membership, User]]:
        rows = self.db.execute(
            select(Membership, User)
            .join(User, User.id == Membership.user_id)
            .where(Membership.workspace_id == workspace_id)
            .order_by(Membership.created_at)
        )
        return [(m, u) for m, u in rows]

    def get_membership(self, workspace_id: UUID, user_id: UUID) -> Membership | None:
        return self.db.get(Membership, (workspace_id, user_id))

    def add_membership(self, membership: Membership) -> Membership:
        self.db.add(membership)
        self.db.flush()
        return membership
