"""Multi-tenant organization management and quota enforcement service."""

from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from stockmaster.core.exceptions import BusinessRuleError, ConflictError, NotFoundError
from stockmaster.core.validators import validate_code
from stockmaster.models import Branch, Product, User, Warehouse
from stockmaster.models.tenant import Organization, TenantBranchLink
from stockmaster.schemas.tenant import (
    OrganizationCreate,
    OrganizationUpdate,
    TenantQuotaResponse,
)


class TenantService:
    """Manages multi-tenant organizations, branch assignments, and resource quotas."""

    def __init__(self, db: Session) -> None:
        self.db = db

    def get_or_404(self, org_id: int) -> Organization:
        """Fetch an active organization or raise NotFoundError."""
        org = self.db.execute(
            select(Organization).where(Organization.id == org_id, Organization.is_deleted.is_(False))
        ).scalar_one_or_none()
        if org is None:
            raise NotFoundError(f"Organization #{org_id} not found.")
        return org

    def list_organizations(self) -> list[Organization]:
        """Return all non-deleted tenant organizations."""
        return list(
            self.db.execute(
                select(Organization).where(Organization.is_deleted.is_(False)).order_by(Organization.id.asc())
            )
            .scalars()
            .all()
        )

    def create_organization(self, payload: OrganizationCreate) -> Organization:
        """Register a new tenant organization."""
        code = validate_code(payload.code, "Organization Code")
        slug = payload.slug.strip().lower()
        if self.db.execute(select(Organization).where(Organization.code == code)).scalar_one_or_none():
            raise ConflictError(f"Organization code '{code}' already exists.")
        if self.db.execute(select(Organization).where(Organization.slug == slug)).scalar_one_or_none():
            raise ConflictError(f"Organization slug '{slug}' already exists.")

        org = Organization(
            code=code,
            name=payload.name.strip(),
            slug=slug,
            plan_tier=payload.plan_tier,
            tax_id=payload.tax_id,
            primary_currency=payload.primary_currency.upper(),
            max_users=payload.max_users,
            max_warehouses=payload.max_warehouses,
            max_products=payload.max_products,
            contact_email=str(payload.contact_email) if payload.contact_email else None,
            notes=payload.notes,
        )
        self.db.add(org)
        self.db.commit()
        self.db.refresh(org)
        return org

    def update_organization(self, org_id: int, payload: OrganizationUpdate) -> Organization:
        """Update tenant organization settings and quotas."""
        org = self.get_or_404(org_id)
        for key, value in payload.model_dump(exclude_unset=True).items():
            setattr(org, key, value)
        self.db.commit()
        self.db.refresh(org)
        return org

    def suspend_organization(self, org_id: int, reason: str) -> Organization:
        """Suspend a tenant organization."""
        org = self.get_or_404(org_id)
        org.is_suspended = True
        org.suspension_reason = reason.strip()
        self.db.commit()
        self.db.refresh(org)
        return org

    def activate_organization(self, org_id: int) -> Organization:
        """Reactivate a suspended tenant organization."""
        org = self.get_or_404(org_id)
        org.is_suspended = False
        org.suspension_reason = None
        self.db.commit()
        self.db.refresh(org)
        return org

    def link_branch(self, org_id: int, branch_id: int) -> TenantBranchLink:
        """Assign an organizational branch to a tenant."""
        org = self.get_or_404(org_id)
        if org.is_suspended:
            raise BusinessRuleError("Cannot link branches to a suspended organization.")
        branch = self.db.execute(
            select(Branch).where(Branch.id == branch_id, Branch.is_deleted.is_(False))
        ).scalar_one_or_none()
        if branch is None:
            raise NotFoundError(f"Branch #{branch_id} not found.")

        existing = self.db.execute(
            select(TenantBranchLink).where(
                TenantBranchLink.organization_id == org_id,
                TenantBranchLink.branch_id == branch_id,
            )
        ).scalar_one_or_none()
        if existing is not None:
            return existing

        link = TenantBranchLink(organization_id=org_id, branch_id=branch_id)
        self.db.add(link)
        self.db.commit()
        self.db.refresh(link)
        return link

    def get_quota_status(self, org_id: int) -> TenantQuotaResponse:
        """Compute current resource usage vs configured tenant quotas."""
        org = self.get_or_404(org_id)
        branch_ids = list(
            self.db.execute(
                select(TenantBranchLink.branch_id).where(TenantBranchLink.organization_id == org_id)
            )
            .scalars()
            .all()
        )
        if branch_ids:
            wh_count = int(
                self.db.execute(
                    select(func.count())
                    .select_from(Warehouse)
                    .where(Warehouse.branch_id.in_(branch_ids), Warehouse.is_deleted.is_(False))
                ).scalar_one()
            )
            usr_count = int(
                self.db.execute(
                    select(func.count())
                    .select_from(User)
                    .where(User.branch_id.in_(branch_ids), User.is_deleted.is_(False))
                ).scalar_one()
            )
        else:
            wh_count = 0
            usr_count = 0

        prod_count = int(
            self.db.execute(
                select(func.count()).select_from(Product).where(Product.is_deleted.is_(False))
            ).scalar_one()
        )
        within = (
            wh_count <= org.max_warehouses
            and usr_count <= org.max_users
            and prod_count <= org.max_products
        )
        return TenantQuotaResponse(
            organization_id=org.id,
            organization_name=org.name,
            branches_count=len(branch_ids),
            warehouses_used=wh_count,
            warehouses_limit=org.max_warehouses,
            users_used=usr_count,
            users_limit=org.max_users,
            products_used=prod_count,
            products_limit=org.max_products,
            is_within_quotas=within,
        )
