"""Multi-tenant organization and branch operations API endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from stockmaster.api.deps import require_permission
from stockmaster.db.session import get_db
from stockmaster.models.user import User
from stockmaster.schemas.tenant import (
    BranchBudgetCreate,
    BranchBudgetResponse,
    BranchPnLResponse,
    OrganizationCreate,
    OrganizationResponse,
    OrganizationUpdate,
    TenantQuotaResponse,
)
from stockmaster.services.branch_operations import BranchOperationsService
from stockmaster.services.tenant_service import TenantService

router = APIRouter(tags=["Multi-Tenant & Branch Operations"])


@router.get("/tenants", response_model=list[OrganizationResponse])
def list_organizations(
    _actor: User = Depends(require_permission("settings:write")),
    db: Session = Depends(get_db),
) -> list[OrganizationResponse]:
    """List all tenant organizations."""
    return [OrganizationResponse.model_validate(o) for o in TenantService(db).list_organizations()]


@router.post("/tenants", response_model=OrganizationResponse, status_code=201)
def create_organization(
    payload: OrganizationCreate,
    _actor: User = Depends(require_permission("settings:write")),
    db: Session = Depends(get_db),
) -> OrganizationResponse:
    """Register a new tenant organization."""
    return OrganizationResponse.model_validate(TenantService(db).create_organization(payload))


@router.patch("/tenants/{org_id}", response_model=OrganizationResponse)
def update_organization(
    org_id: int,
    payload: OrganizationUpdate,
    _actor: User = Depends(require_permission("settings:write")),
    db: Session = Depends(get_db),
) -> OrganizationResponse:
    """Update tenant organization settings and quotas."""
    return OrganizationResponse.model_validate(
        TenantService(db).update_organization(org_id, payload)
    )


@router.post("/tenants/{org_id}/suspend", response_model=OrganizationResponse)
def suspend_organization(
    org_id: int,
    reason: str = "Administrative review",
    _actor: User = Depends(require_permission("settings:write")),
    db: Session = Depends(get_db),
) -> OrganizationResponse:
    """Suspend a tenant organization."""
    return OrganizationResponse.model_validate(TenantService(db).suspend_organization(org_id, reason))


@router.post("/tenants/{org_id}/activate", response_model=OrganizationResponse)
def activate_organization(
    org_id: int,
    _actor: User = Depends(require_permission("settings:write")),
    db: Session = Depends(get_db),
) -> OrganizationResponse:
    """Reactivate a suspended tenant organization."""
    return OrganizationResponse.model_validate(TenantService(db).activate_organization(org_id))


@router.post("/tenants/{org_id}/branches/{branch_id}", status_code=201)
def link_branch_to_tenant(
    org_id: int,
    branch_id: int,
    _actor: User = Depends(require_permission("branches:write")),
    db: Session = Depends(get_db),
) -> dict[str, int]:
    """Link a branch to a tenant organization."""
    link = TenantService(db).link_branch(org_id, branch_id)
    return {"id": link.id, "organization_id": link.organization_id, "branch_id": link.branch_id}


@router.get("/tenants/{org_id}/quotas", response_model=TenantQuotaResponse)
def get_tenant_quotas(
    org_id: int,
    _actor: User = Depends(require_permission("dashboard:read")),
    db: Session = Depends(get_db),
) -> TenantQuotaResponse:
    """Inspect resource consumption vs configured tenant quotas."""
    return TenantService(db).get_quota_status(org_id)


@router.get("/branches/pnl/comparison", response_model=list[BranchPnLResponse])
def compare_branches_pnl(
    _actor: User = Depends(require_permission("analytics:read")),
    db: Session = Depends(get_db),
) -> list[BranchPnLResponse]:
    """Compare P&L and inventory value across all branches."""
    return BranchOperationsService(db).compare_all_branches()


@router.get("/branches/{branch_id}/pnl", response_model=BranchPnLResponse)
def get_branch_pnl(
    branch_id: int,
    _actor: User = Depends(require_permission("analytics:read")),
    db: Session = Depends(get_db),
) -> BranchPnLResponse:
    """Get P&L summary for a specific branch."""
    return BranchOperationsService(db).get_branch_pnl(branch_id)


@router.get("/branches/{branch_id}/budgets", response_model=list[BranchBudgetResponse])
def list_branch_budgets(
    branch_id: int,
    _actor: User = Depends(require_permission("branches:write")),
    db: Session = Depends(get_db),
) -> list[BranchBudgetResponse]:
    """List fiscal period budgets for a branch."""
    return [
        BranchBudgetResponse.model_validate(b)
        for b in BranchOperationsService(db).list_branch_budgets(branch_id)
    ]


@router.post("/branches/{branch_id}/budgets", response_model=BranchBudgetResponse, status_code=201)
def set_branch_budget(
    branch_id: int,
    payload: BranchBudgetCreate,
    _actor: User = Depends(require_permission("branches:write")),
    db: Session = Depends(get_db),
) -> BranchBudgetResponse:
    """Create or update a branch fiscal period budget."""
    return BranchBudgetResponse.model_validate(
        BranchOperationsService(db).set_branch_budget(branch_id, payload)
    )
