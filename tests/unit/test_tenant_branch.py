"""Unit tests for TenantService and BranchOperationsService."""

from __future__ import annotations

from decimal import Decimal

import pytest
from sqlalchemy.orm import Session

from stockmaster.core.exceptions import BusinessRuleError, ConflictError
from stockmaster.db.seed import seed_sample_data
from stockmaster.models import Branch
from stockmaster.schemas.tenant import BranchBudgetCreate, OrganizationCreate, OrganizationUpdate
from stockmaster.services.branch_operations import BranchOperationsService
from stockmaster.services.tenant_service import TenantService


def test_tenant_lifecycle_and_quotas(db_session: Session) -> None:
    """Verify multi-tenant creation, suspension, branch linking, and quota checks."""
    seed_sample_data(db_session)
    svc = TenantService(db_session)

    org = svc.create_organization(
        OrganizationCreate(
            code="ORG-ACME",
            name="Acme Global Holdings",
            slug="acme-global",
            plan_tier="enterprise",
            max_users=50,
            max_warehouses=10,
            max_products=1000,
            contact_email="ops@acmeglobal.com",
        )
    )
    assert org.slug == "acme-global"
    with pytest.raises(ConflictError):
        svc.create_organization(
            OrganizationCreate(code="ORG-ACME", name="Dup", slug="acme-dup")
        )

    hq = db_session.query(Branch).filter_by(code="HQ").one()
    svc.link_branch(org.id, hq.id)

    quotas = svc.get_quota_status(org.id)
    assert quotas.branches_count == 1
    assert quotas.is_within_quotas is True

    svc.suspend_organization(org.id, "Billing review")
    with pytest.raises(BusinessRuleError):
        svc.link_branch(org.id, hq.id)

    svc.activate_organization(org.id)
    updated = svc.update_organization(org.id, OrganizationUpdate(max_users=200))
    assert updated.max_users == 200


def test_branch_budgets_and_pnl(db_session: Session) -> None:
    """Verify branch budget tracking, spend recording, and P&L comparison."""
    seed_sample_data(db_session)
    svc = BranchOperationsService(db_session)
    hq = db_session.query(Branch).filter_by(code="HQ").one()

    budget = svc.set_branch_budget(
        hq.id,
        BranchBudgetCreate(fiscal_period="2026-Q4", allocated_budget=Decimal("50000.00")),
    )
    assert budget.remaining_budget == Decimal("50000.00")

    updated = svc.record_branch_spend(hq.id, "2026-Q4", Decimal("12500.00"))
    assert updated is not None
    assert updated.utilization_percent == 25.0

    pnl = svc.get_branch_pnl(hq.id)
    assert pnl.inventory_value > Decimal("0.00")
    assert len(svc.compare_all_branches()) >= 2
