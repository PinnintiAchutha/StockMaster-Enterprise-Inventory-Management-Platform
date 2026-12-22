"""User, Role, Permission, and Branch repositories."""

from __future__ import annotations

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from stockmaster.core.pagination import PaginatedResponse, PaginationParams
from stockmaster.models.branch import Branch
from stockmaster.models.role import Permission, Role
from stockmaster.models.user import User
from stockmaster.repositories.base import BaseRepository


class UserRepository(BaseRepository[User]):
    """Data access for platform users."""

    def __init__(self, db: Session) -> None:
        super().__init__(db, User)

    def get_by_username(self, username: str) -> User | None:
        """Find an active/non-deleted user by username."""
        stmt = self._base_query().where(User.username == username.strip())
        return self.db.execute(stmt).scalar_one_or_none()

    def get_by_email(self, email: str) -> User | None:
        """Find a non-deleted user by email."""
        stmt = self._base_query().where(User.email == email.strip().lower())
        return self.db.execute(stmt).scalar_one_or_none()

    def search(
        self,
        params: PaginationParams,
        *,
        query: str | None = None,
        role_id: int | None = None,
        branch_id: int | None = None,
        is_active: bool | None = None,
    ) -> PaginatedResponse[User]:
        """Search and paginate users."""
        filters = []
        if query:
            pattern = f"%{query.strip()}%"
            filters.append(
                or_(
                    User.username.ilike(pattern),
                    User.full_name.ilike(pattern),
                    User.email.ilike(pattern),
                )
            )
        if role_id is not None:
            filters.append(User.role_id == role_id)
        if branch_id is not None:
            filters.append(User.branch_id == branch_id)
        if is_active is not None:
            filters.append(User.is_active.is_(is_active))
        return self.paginate(params, filters=filters)


class RoleRepository(BaseRepository[Role]):
    """Data access for RBAC roles."""

    def __init__(self, db: Session) -> None:
        super().__init__(db, Role)

    def get_by_name(self, name: str) -> Role | None:
        """Find a role by unique name."""
        stmt = select(Role).where(Role.name == name.strip().lower())
        return self.db.execute(stmt).scalar_one_or_none()


class PermissionRepository(BaseRepository[Permission]):
    """Data access for system permissions."""

    def __init__(self, db: Session) -> None:
        super().__init__(db, Permission)

    def get_by_codes(self, codes: list[str]) -> list[Permission]:
        """Fetch permissions matching a list of codes."""
        if not codes:
            return []
        stmt = select(Permission).where(Permission.code.in_(codes))
        return list(self.db.execute(stmt).scalars().all())


class BranchRepository(BaseRepository[Branch]):
    """Data access for organizational branches."""

    def __init__(self, db: Session) -> None:
        super().__init__(db, Branch)

    def get_by_code(self, code: str) -> Branch | None:
        """Find a non-deleted branch by unique code."""
        stmt = self._base_query().where(Branch.code == code.strip().upper())
        return self.db.execute(stmt).scalar_one_or_none()
