import secrets

from sqlalchemy.orm import Session

from app.core.audit import write_audit
from app.core.errors import ConflictError, NotFoundError, UnauthorizedError
from app.core.security import create_access_token, dummy_verify, hash_password, verify_password
from app.core.text import slugify
from app.modules.identity.models import Membership, User, Workspace
from app.modules.identity.repository import UserRepository, WorkspaceRepository
from app.modules.identity.schemas import (
    InviteMemberIn,
    MemberOut,
    MembershipOut,
    MeOut,
    RegisterIn,
    RegisterOut,
    TokenOut,
    UpdateMemberIn,
    UserOut,
    WorkspaceOut,
)


class IdentityService:
    def __init__(self, db: Session):
        self.db = db
        self.users = UserRepository(db)
        self.workspaces = WorkspaceRepository(db)

    def register(self, data: RegisterIn) -> RegisterOut:
        if self.users.get_by_email(data.email) is not None:
            raise ConflictError("An account with this email already exists.")

        user = self.users.add(
            User(
                email=data.email,
                display_name=data.display_name,
                password_hash=hash_password(data.password),
            )
        )

        base_slug = slugify(data.display_name)
        slug = base_slug
        while self.workspaces.slug_exists(slug):
            slug = f"{base_slug}-{secrets.token_hex(3)}"
        workspace = self.workspaces.add(Workspace(name=f"{data.display_name}'s Space", slug=slug))
        self.workspaces.add_membership(
            Membership(workspace_id=workspace.id, user_id=user.id, role="owner")
        )
        write_audit(
            self.db, action="user.register", workspace_id=workspace.id, user_id=user.id
        )
        # Explicit commit: the response must not be sent before the user is durable
        # (get_db's teardown commit runs after the response, which is too late for
        # clients that immediately call /auth/token).
        self.db.commit()
        return RegisterOut(
            user=UserOut.model_validate(user), workspace=WorkspaceOut.model_validate(workspace)
        )

    def issue_token(self, email: str, password: str) -> TokenOut:
        user = self.users.get_by_email(email)
        if user is None or not user.password_hash:
            # Burn a real verification's worth of time so unknown emails are not
            # distinguishable from wrong passwords by response latency.
            dummy_verify(password)
            raise UnauthorizedError("Invalid email or password.")
        if not verify_password(password, user.password_hash):
            # Same message for unknown email and wrong password — no account enumeration.
            raise UnauthorizedError("Invalid email or password.")
        token, expires_in = create_access_token(user.id)
        return TokenOut(access_token=token, expires_in=expires_in)

    def me(self, user: User) -> MeOut:
        memberships = [
            MembershipOut(workspace=WorkspaceOut.model_validate(w), role=m.role)
            for m, w in self.workspaces.memberships_for_user(user.id)
        ]
        return MeOut(user=UserOut.model_validate(user), memberships=memberships)

    def list_members(self, workspace_id) -> list[MemberOut]:
        return [
            MemberOut(user=UserOut.model_validate(u), role=m.role, created_at=m.created_at)
            for m, u in self.workspaces.members_of(workspace_id)
        ]

    def invite_member(self, workspace_id, actor: User, data: InviteMemberIn) -> MemberOut:
        user = self.users.get_by_email(data.email)
        if user is None:
            raise NotFoundError("No account exists for this email (Phase 1 invites existing users only).")
        if self.workspaces.get_membership(workspace_id, user.id) is not None:
            raise ConflictError("This user is already a member.")
        membership = self.workspaces.add_membership(
            Membership(workspace_id=workspace_id, user_id=user.id, role=data.role)
        )
        write_audit(
            self.db,
            action="member.invite",
            workspace_id=workspace_id,
            user_id=actor.id,
            resource_kind="user",
            resource_id=user.id,
            detail={"role": data.role},
        )
        self.db.commit()
        return MemberOut(
            user=UserOut.model_validate(user), role=membership.role, created_at=membership.created_at
        )

    def update_member(self, workspace_id, actor: User, user_id, data: UpdateMemberIn) -> MemberOut:
        membership = self.workspaces.get_membership(workspace_id, user_id)
        if membership is None:
            raise NotFoundError("Membership not found.")
        if membership.role == "owner":
            raise ConflictError("The owner's role cannot be changed.")
        membership.role = data.role
        write_audit(
            self.db,
            action="member.update_role",
            workspace_id=workspace_id,
            user_id=actor.id,
            resource_kind="user",
            resource_id=user_id,
            detail={"role": data.role},
        )
        user = self.users.get(user_id)
        self.db.commit()
        return MemberOut(
            user=UserOut.model_validate(user), role=membership.role, created_at=membership.created_at
        )
