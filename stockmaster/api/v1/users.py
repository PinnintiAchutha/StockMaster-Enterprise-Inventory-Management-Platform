"""User, Role, Permission, and Branch management endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from stockmaster.api.deps import require_permission
from stockmaster.core.pagination import PaginatedResponse, PaginationParams
from stockmaster.db.session import get_db
from stockmaster.models.user import User
from stockmaster.repositories.user_repo import (
    BranchRepository,
    PermissionRepository,
    RoleRepository,
)
from stockmaster.schemas.user import (
    BranchCreate,
    BranchResponse,
    BranchUpdate,
    PermissionResponse,
    RoleCreate,
    RoleResponse,
    RoleUpdate,
    UserCreate,
    UserResponse,
    UserUpdate,
)
from stockmaster.services.user_service import BranchService, RoleService, UserService

router = APIRouter(tags=["Users & RBAC"])


@router.get("/users", response_model=PaginatedResponse[UserResponse])
def list_users(
    page: int = Query(1, ge=1),
    page_size: int = Query(25, ge=1, le=200),
    query: str | None = None,
    role_id: int | None = None,
    branch_id: int | None = None,
    is_active: bool | None = None,
    _actor: User = Depends(require_permission("users:read")),
    db: Session = Depends(get_db),
) -> PaginatedResponse[UserResponse]:
    """List and search platform users."""
    params = PaginationParams(page=page, page_size=page_size)
    res = UserService(db).list_users(
        params, query=query, role_id=role_id, branch_id=branch_id, is_active=is_active
    )
    return PaginatedResponse[UserResponse](
        items=[UserResponse.model_validate(u) for u in res.items],
        total=res.total,
        page=res.page,
        page_size=res.page_size,
        total_pages=res.total_pages,
    )


@router.post("/users", response_model=UserResponse, status_code=201)
def create_user(
    payload: UserCreate,
    actor: User = Depends(require_permission("users:write")),
    db: Session = Depends(get_db),
) -> UserResponse:
    """Create a new enterprise user account."""
    user = UserService(db).create_user(payload, actor=actor)
    return UserResponse.model_validate(user)


@router.patch("/users/{user_id}", response_model=UserResponse)
def update_user(
    user_id: int,
    payload: UserUpdate,
    actor: User = Depends(require_permission("users:write")),
    db: Session = Depends(get_db),
) -> UserResponse:
    """Update user profile, role, branch, or active status."""
    user = UserService(db).update_user(user_id, payload, actor=actor)
    return UserResponse.model_validate(user)


@router.post("/users/{user_id}/unlock", response_model=UserResponse)
def unlock_user(
    user_id: int,
    actor: User = Depends(require_permission("users:write")),
    db: Session = Depends(get_db),
) -> UserResponse:
    """Unlock a locked user account."""
    user = UserService(db).unlock_user(user_id, actor=actor)
    return UserResponse.model_validate(user)


@router.get("/roles", response_model=list[RoleResponse])
def list_roles(
    _actor: User = Depends(require_permission("users:read")),
    db: Session = Depends(get_db),
) -> list[RoleResponse]:
    """List all RBAC roles."""
    roles = RoleRepository(db).list_all()
    return [RoleResponse.model_validate(r) for r in roles]


@router.post("/roles", response_model=RoleResponse, status_code=201)
def create_role(
    payload: RoleCreate,
    _actor: User = Depends(require_permission("roles:write")),
    db: Session = Depends(get_db),
) -> RoleResponse:
    """Create a custom role with permissions."""
    role = RoleService(db).create_role(payload)
    return RoleResponse.model_validate(role)


@router.patch("/roles/{role_id}", response_model=RoleResponse)
def update_role(
    role_id: int,
    payload: RoleUpdate,
    _actor: User = Depends(require_permission("roles:write")),
    db: Session = Depends(get_db),
) -> RoleResponse:
    """Update a role and its permissions."""
    role = RoleService(db).update_role(role_id, payload)
    return RoleResponse.model_validate(role)


@router.get("/permissions", response_model=list[PermissionResponse])
def list_permissions(
    _actor: User = Depends(require_permission("users:read")),
    db: Session = Depends(get_db),
) -> list[PermissionResponse]:
    """List all granular permissions."""
    perms = PermissionRepository(db).list_all()
    return [PermissionResponse.model_validate(p) for p in perms]


@router.get("/branches", response_model=list[BranchResponse])
def list_branches(
    _actor: User = Depends(require_permission("dashboard:read")),
    db: Session = Depends(get_db),
) -> list[BranchResponse]:
    """List all active branches."""
    branches = BranchRepository(db).list_all()
    return [BranchResponse.model_validate(b) for b in branches]


@router.post("/branches", response_model=BranchResponse, status_code=201)
def create_branch(
    payload: BranchCreate,
    _actor: User = Depends(require_permission("branches:write")),
    db: Session = Depends(get_db),
) -> BranchResponse:
    """Create a new organizational branch."""
    branch = BranchService(db).create_branch(payload)
    return BranchResponse.model_validate(branch)


@router.patch("/branches/{branch_id}", response_model=BranchResponse)
def update_branch(
    branch_id: int,
    payload: BranchUpdate,
    _actor: User = Depends(require_permission("branches:write")),
    db: Session = Depends(get_db),
) -> BranchResponse:
    """Update an organizational branch."""
    branch = BranchService(db).update_branch(branch_id, payload)
    return BranchResponse.model_validate(branch)
