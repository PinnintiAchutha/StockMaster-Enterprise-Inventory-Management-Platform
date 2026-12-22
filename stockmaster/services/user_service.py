"""User, Role, and Branch management services."""

from __future__ import annotations

from sqlalchemy.orm import Session

from stockmaster.core.constants import AuditAction
from stockmaster.core.exceptions import BusinessRuleError, ConflictError
from stockmaster.core.pagination import PaginatedResponse, PaginationParams
from stockmaster.core.security import hash_password, validate_password_strength
from stockmaster.core.validators import validate_code, validate_email
from stockmaster.models.branch import Branch
from stockmaster.models.role import Role, RolePermission
from stockmaster.models.user import User
from stockmaster.repositories.user_repo import (
    BranchRepository,
    PermissionRepository,
    RoleRepository,
    UserRepository,
)
from stockmaster.schemas.user import (
    BranchCreate,
    BranchUpdate,
    RoleCreate,
    RoleUpdate,
    UserCreate,
    UserUpdate,
)
from stockmaster.services.audit_service import AuditService


class UserService:
    """Enterprise user management operations."""

    def __init__(self, db: Session) -> None:
        self.db = db
        self.repo = UserRepository(db)
        self.role_repo = RoleRepository(db)
        self.branch_repo = BranchRepository(db)
        self.audit = AuditService(db)

    def create_user(self, payload: UserCreate, *, actor: User | None = None) -> User:
        """Create a new user with validated password and role."""
        email = validate_email(payload.email)
        if self.repo.get_by_username(payload.username) is not None:
            raise ConflictError(f"Username '{payload.username}' is already taken.")
        if self.repo.get_by_email(email) is not None:
            raise ConflictError(f"Email '{email}' is already registered.")

        self.role_repo.get_or_404(payload.role_id)
        if payload.branch_id is not None:
            self.branch_repo.get_or_404(payload.branch_id)

        validate_password_strength(payload.password)
        user = User(
            username=payload.username.strip(),
            email=email,
            full_name=payload.full_name.strip(),
            phone=payload.phone,
            password_hash=hash_password(payload.password),
            role_id=payload.role_id,
            branch_id=payload.branch_id,
            is_superuser=payload.is_superuser,
        )
        created = self.repo.create(user)
        self.audit.log_action(
            action=AuditAction.CREATE.value,
            entity_type="user",
            entity_id=created.id,
            user_id=actor.id if actor else None,
            username=actor.username if actor else None,
            new_values={"username": created.username, "role_id": created.role_id},
        )
        self.db.commit()
        return created

    def update_user(self, user_id: int, payload: UserUpdate, *, actor: User | None = None) -> User:
        """Update user profile, role, branch, or active status."""
        user = self.repo.get_or_404(user_id)
        updates = payload.model_dump(exclude_unset=True)
        if "email" in updates and updates["email"] is not None:
            updates["email"] = validate_email(updates["email"])
            existing = self.repo.get_by_email(updates["email"])
            if existing is not None and existing.id != user_id:
                raise ConflictError(f"Email '{updates['email']}' is already in use.")
        if "role_id" in updates and updates["role_id"] is not None:
            self.role_repo.get_or_404(updates["role_id"])
        if "branch_id" in updates and updates["branch_id"] is not None:
            self.branch_repo.get_or_404(updates["branch_id"])

        updated = self.repo.update(user, updates)
        self.audit.log_action(
            action=AuditAction.UPDATE.value,
            entity_type="user",
            entity_id=updated.id,
            user_id=actor.id if actor else None,
            username=actor.username if actor else None,
            new_values=updates,
        )
        self.db.commit()
        return updated

    def unlock_user(self, user_id: int, *, actor: User | None = None) -> User:
        """Clear lockout and reset failed login counter for a user."""
        user = self.repo.get_or_404(user_id)
        user.failed_login_attempts = 0
        user.locked_until = None
        self.audit.log_action(
            action=AuditAction.UPDATE.value,
            entity_type="user",
            entity_id=user.id,
            user_id=actor.id if actor else None,
            username=actor.username if actor else None,
            new_values={"unlocked": True},
        )
        self.db.commit()
        return user

    def list_users(
        self,
        params: PaginationParams,
        *,
        query: str | None = None,
        role_id: int | None = None,
        branch_id: int | None = None,
        is_active: bool | None = None,
    ) -> PaginatedResponse[User]:
        """Search and paginate users."""
        return self.repo.search(
            params,
            query=query,
            role_id=role_id,
            branch_id=branch_id,
            is_active=is_active,
        )


class RoleService:
    """RBAC Role and Permission management."""

    def __init__(self, db: Session) -> None:
        self.db = db
        self.repo = RoleRepository(db)
        self.perm_repo = PermissionRepository(db)

    def create_role(self, payload: RoleCreate) -> Role:
        """Create a new custom role with assigned permissions."""
        name = payload.name.strip().lower()
        if self.repo.get_by_name(name) is not None:
            raise ConflictError(f"Role '{name}' already exists.")
        role = Role(
            name=name,
            display_name=payload.display_name.strip(),
            description=payload.description,
            is_system_role=False,
        )
        self.db.add(role)
        self.db.flush()

        perms = self.perm_repo.get_by_codes(payload.permission_codes)
        for perm in perms:
            self.db.add(RolePermission(role_id=role.id, permission_id=perm.id))
        self.db.commit()
        self.db.refresh(role)
        return role

    def update_role(self, role_id: int, payload: RoleUpdate) -> Role:
        """Update role metadata or permission assignments."""
        role = self.repo.get_or_404(role_id)
        if payload.display_name is not None:
            role.display_name = payload.display_name.strip()
        if payload.description is not None:
            role.description = payload.description
        if payload.is_active is not None:
            if role.is_system_role and not payload.is_active:
                raise BusinessRuleError("System roles cannot be deactivated.")
            role.is_active = payload.is_active
        if payload.permission_codes is not None:
            role.permission_links.clear()
            self.db.flush()
            perms = self.perm_repo.get_by_codes(payload.permission_codes)
            for perm in perms:
                role.permission_links.append(RolePermission(role_id=role.id, permission_id=perm.id))
        self.db.commit()
        self.db.refresh(role)
        return role


class BranchService:
    """Multi-branch organizational management."""

    def __init__(self, db: Session) -> None:
        self.db = db
        self.repo = BranchRepository(db)

    def create_branch(self, payload: BranchCreate) -> Branch:
        """Create a new organizational branch."""
        code = validate_code(payload.code, "Branch Code")
        if self.repo.get_by_code(code) is not None:
            raise ConflictError(f"Branch code '{code}' already exists.")
        data = payload.model_dump()
        data["code"] = code
        branch = self.repo.create(Branch(**data))
        self.db.commit()
        return branch

    def update_branch(self, branch_id: int, payload: BranchUpdate) -> Branch:
        """Update branch information."""
        branch = self.repo.get_or_404(branch_id)
        updates = payload.model_dump(exclude_unset=True)
        updated = self.repo.update(branch, updates)
        self.db.commit()
        return updated
