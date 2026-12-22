"""Unit tests covering UserService, RoleService, BranchService, CatalogService, and PartnerService."""

from __future__ import annotations

from decimal import Decimal

import pytest
from sqlalchemy.orm import Session

from stockmaster.core.exceptions import BusinessRuleError, ConflictError
from stockmaster.core.pagination import PaginationParams
from stockmaster.models import Role
from stockmaster.schemas.catalog import (
    BrandCreate,
    BrandUpdate,
    CategoryCreate,
    CategoryUpdate,
    DiscountRuleCreate,
    TaxRateCreate,
)
from stockmaster.schemas.partner import (
    CustomerCreate,
    CustomerUpdate,
    SupplierCreate,
    SupplierUpdate,
)
from stockmaster.schemas.user import (
    BranchCreate,
    BranchUpdate,
    RoleCreate,
    RoleUpdate,
    UserCreate,
    UserUpdate,
)
from stockmaster.services.catalog_service import (
    BrandService,
    CategoryService,
    DiscountRuleService,
    TaxRateService,
)
from stockmaster.services.partner_service import CustomerService, SupplierService
from stockmaster.services.user_service import BranchService, RoleService, UserService


def test_user_role_branch_lifecycle(db_session: Session) -> None:
    """Verify full CRUD, duplicate guards, and system role protection."""
    branch_svc = BranchService(db_session)
    br = branch_svc.create_branch(BranchCreate(code="BR-01", name="Branch One", city="Austin"))
    assert br.code == "BR-01"
    with pytest.raises(ConflictError):
        branch_svc.create_branch(BranchCreate(code="BR-01", name="Dup Branch"))
    updated_br = branch_svc.update_branch(br.id, BranchUpdate(city="Dallas"))
    assert updated_br.city == "Dallas"

    role_svc = RoleService(db_session)
    custom_role = role_svc.create_role(
        RoleCreate(
            name="auditor",
            display_name="Internal Auditor",
            permission_codes=["dashboard:read", "audit:read"],
        )
    )
    assert "audit:read" in custom_role.permission_codes
    with pytest.raises(ConflictError):
        role_svc.create_role(RoleCreate(name="auditor", display_name="Dup"))

    updated_role = role_svc.update_role(
        custom_role.id,
        RoleUpdate(display_name="Senior Auditor", permission_codes=["audit:read"]),
    )
    assert updated_role.display_name == "Senior Auditor"
    assert updated_role.permission_codes == ["audit:read"]

    sys_role = db_session.query(Role).filter_by(name="super_admin").one()
    with pytest.raises(BusinessRuleError):
        role_svc.update_role(sys_role.id, RoleUpdate(is_active=False))

    user_svc = UserService(db_session)
    u = user_svc.create_user(
        UserCreate(
            username="jdoe",
            email="jdoe@stockmaster.com",
            full_name="Jane Doe",
            password="Password#2026",
            role_id=custom_role.id,
            branch_id=br.id,
        )
    )
    with pytest.raises(ConflictError):
        user_svc.create_user(
            UserCreate(
                username="jdoe",
                email="other@stockmaster.com",
                full_name="Dup",
                password="Password#2026",
                role_id=custom_role.id,
            )
        )
    updated_u = user_svc.update_user(u.id, UserUpdate(full_name="Jane A. Doe", is_active=True))
    assert updated_u.full_name == "Jane A. Doe"
    page = user_svc.list_users(PaginationParams(page=1, page_size=10), query="Jane")
    assert page.total == 1


def test_catalog_and_partner_services_crud(db_session: Session) -> None:
    """Verify Category, Brand, TaxRate, DiscountRule, Supplier, and Customer CRUD."""
    cat_svc = CategoryService(db_session)
    c1 = cat_svc.create_category(CategoryCreate(code="CAT-A", name="Category A"))
    c2 = cat_svc.create_category(CategoryCreate(code="CAT-B", name="Category B", parent_id=c1.id))
    with pytest.raises(BusinessRuleError):
        cat_svc.update_category(c1.id, CategoryUpdate(parent_id=c1.id))
    cat_svc.update_category(c2.id, CategoryUpdate(name="Category B2"))
    cat_svc.delete_category(c2.id)

    br_svc = BrandService(db_session)
    b1 = br_svc.create_brand(BrandCreate(code="BR-A", name="Brand Alpha"))
    br_svc.update_brand(b1.id, BrandUpdate(country="Japan"))
    br_svc.delete_brand(b1.id)

    tax = TaxRateService(db_session).create_tax_rate(
        TaxRateCreate(code="GST18", name="GST 18%", rate_percent=Decimal("18.000"))
    )
    assert tax.rate_percent == Decimal("18.000")

    disc = DiscountRuleService(db_session).create_rule(
        DiscountRuleCreate(code="VIP15", name="VIP 15%", value=Decimal("15.00"))
    )
    assert disc.value == Decimal("15.00")

    sup_svc = SupplierService(db_session)
    sup = sup_svc.create_supplier(SupplierCreate(code="SUP-U1", name="Unit Supplier", email="s@example.com"))
    sup_svc.update_supplier(sup.id, SupplierUpdate(city="Seattle"))
    assert sup_svc.search_suppliers(PaginationParams(), query="Unit").total == 1
    sup_svc.delete_supplier(sup.id)

    cust_svc = CustomerService(db_session)
    cust = cust_svc.create_customer(CustomerCreate(code="CUST-U1", name="Unit Customer", email="c@example.com"))
    cust_svc.update_customer(cust.id, CustomerUpdate(city="Boston"))
    assert cust_svc.search_customers(PaginationParams(), query="Unit").total == 1
    cust_svc.delete_customer(cust.id)
