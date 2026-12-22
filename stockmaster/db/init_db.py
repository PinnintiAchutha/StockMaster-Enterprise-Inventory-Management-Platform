"""Database initialization, default RBAC permissions, roles, and bootstrap data."""

from __future__ import annotations

from decimal import Decimal

from sqlalchemy.orm import Session

from stockmaster.core.constants import RoleName
from stockmaster.core.security import hash_password
from stockmaster.db.base import Base
from stockmaster.db.session import get_engine, transactional_session
from stockmaster.models import (
    Branch,
    Permission,
    Role,
    RolePermission,
    SystemSetting,
    TaxRate,
    User,
    Warehouse,
)

DEFAULT_PERMISSIONS: list[tuple[str, str, str]] = [
    ("dashboard:read", "View Dashboard", "dashboard"),
    ("products:read", "View Products", "products"),
    ("products:write", "Create/Edit Products", "products"),
    ("products:delete", "Delete Products", "products"),
    ("categories:read", "View Categories", "catalog"),
    ("categories:write", "Manage Categories", "catalog"),
    ("brands:read", "View Brands", "catalog"),
    ("brands:write", "Manage Brands", "catalog"),
    ("suppliers:read", "View Suppliers", "partners"),
    ("suppliers:write", "Manage Suppliers", "partners"),
    ("customers:read", "View Customers", "partners"),
    ("customers:write", "Manage Customers", "partners"),
    ("warehouses:read", "View Warehouses", "warehouses"),
    ("warehouses:write", "Manage Warehouses", "warehouses"),
    ("inventory:read", "View Inventory", "inventory"),
    ("inventory:adjust", "Adjust Inventory", "inventory"),
    ("inventory:reconcile", "Reconcile Inventory", "inventory"),
    ("transfers:read", "View Stock Transfers", "inventory"),
    ("transfers:write", "Create Stock Transfers", "inventory"),
    ("transfers:approve", "Approve Stock Transfers", "inventory"),
    ("purchases:read", "View Purchase Orders", "purchases"),
    ("purchases:write", "Create/Edit Purchase Orders", "purchases"),
    ("purchases:approve", "Approve Purchase Orders", "purchases"),
    ("purchases:receive", "Receive Purchase Goods", "purchases"),
    ("sales:read", "View Sales Orders", "sales"),
    ("sales:write", "Create/Edit Sales Orders", "sales"),
    ("sales:dispatch", "Dispatch Sales Goods", "sales"),
    ("returns:read", "View Returns", "sales"),
    ("returns:write", "Process Returns", "sales"),
    ("invoices:read", "View Invoices", "finance"),
    ("invoices:write", "Generate Invoices", "finance"),
    ("payments:read", "View Payments", "finance"),
    ("payments:write", "Record Payments", "finance"),
    ("analytics:read", "View Analytics & Forecasting", "analytics"),
    ("reports:read", "View Reports", "reports"),
    ("reports:export", "Export Reports", "reports"),
    ("users:read", "View Users", "admin"),
    ("users:write", "Manage Users", "admin"),
    ("roles:write", "Manage Roles & Permissions", "admin"),
    ("branches:write", "Manage Branches", "admin"),
    ("audit:read", "View Audit Logs", "admin"),
    ("settings:write", "Manage System Settings", "admin"),
    ("backup:manage", "Manage Backups & Restore", "admin"),
]

ROLE_PERMISSION_MAP: dict[str, list[str]] = {
    RoleName.SUPER_ADMIN.value: [p[0] for p in DEFAULT_PERMISSIONS],
    RoleName.ADMINISTRATOR.value: [p[0] for p in DEFAULT_PERMISSIONS if p[0] != "backup:manage"],
    RoleName.INVENTORY_MANAGER.value: [
        "dashboard:read",
        "products:read",
        "products:write",
        "categories:read",
        "categories:write",
        "brands:read",
        "brands:write",
        "warehouses:read",
        "inventory:read",
        "inventory:adjust",
        "inventory:reconcile",
        "transfers:read",
        "transfers:write",
        "transfers:approve",
        "analytics:read",
        "reports:read",
        "reports:export",
    ],
    RoleName.WAREHOUSE_MANAGER.value: [
        "dashboard:read",
        "products:read",
        "warehouses:read",
        "warehouses:write",
        "inventory:read",
        "inventory:adjust",
        "inventory:reconcile",
        "transfers:read",
        "transfers:write",
        "transfers:approve",
        "purchases:read",
        "purchases:receive",
        "sales:read",
        "sales:dispatch",
        "reports:read",
    ],
    RoleName.PURCHASE_MANAGER.value: [
        "dashboard:read",
        "products:read",
        "suppliers:read",
        "suppliers:write",
        "warehouses:read",
        "inventory:read",
        "purchases:read",
        "purchases:write",
        "purchases:approve",
        "purchases:receive",
        "invoices:read",
        "payments:read",
        "payments:write",
        "analytics:read",
        "reports:read",
        "reports:export",
    ],
    RoleName.SALES_MANAGER.value: [
        "dashboard:read",
        "products:read",
        "customers:read",
        "customers:write",
        "warehouses:read",
        "inventory:read",
        "sales:read",
        "sales:write",
        "sales:dispatch",
        "returns:read",
        "returns:write",
        "invoices:read",
        "invoices:write",
        "payments:read",
        "payments:write",
        "analytics:read",
        "reports:read",
        "reports:export",
    ],
    RoleName.ACCOUNTANT.value: [
        "dashboard:read",
        "suppliers:read",
        "customers:read",
        "purchases:read",
        "sales:read",
        "invoices:read",
        "invoices:write",
        "payments:read",
        "payments:write",
        "analytics:read",
        "reports:read",
        "reports:export",
    ],
    RoleName.EMPLOYEE.value: [
        "dashboard:read",
        "products:read",
        "categories:read",
        "brands:read",
        "warehouses:read",
        "inventory:read",
    ],
}


def init_database(db: Session | None = None) -> None:
    """Create all tables and bootstrap essential RBAC, branch, warehouse, and admin data."""
    engine = get_engine()
    Base.metadata.create_all(bind=engine)

    with transactional_session(db) as session:
        perm_by_code: dict[str, Permission] = {}
        for code, name, module in DEFAULT_PERMISSIONS:
            perm = session.query(Permission).filter_by(code=code).first()
            if perm is None:
                perm = Permission(code=code, name=name, module=module)
                session.add(perm)
                session.flush()
            perm_by_code[code] = perm

        role_by_name: dict[str, Role] = {}
        for role_name, perm_codes in ROLE_PERMISSION_MAP.items():
            role = session.query(Role).filter_by(name=role_name).first()
            if role is None:
                role = Role(
                    name=role_name,
                    display_name=role_name.replace("_", " ").title(),
                    is_system_role=True,
                )
                session.add(role)
                session.flush()
                for pcode in perm_codes:
                    session.add(
                        RolePermission(role_id=role.id, permission_id=perm_by_code[pcode].id)
                    )
            role_by_name[role_name] = role

        hq_branch = session.query(Branch).filter_by(code="HQ").first()
        if hq_branch is None:
            hq_branch = Branch(
                code="HQ",
                name="Headquarters",
                city="New York",
                country="USA",
                currency="USD",
                is_headquarters=True,
            )
            session.add(hq_branch)
            session.flush()

        main_wh = session.query(Warehouse).filter_by(code="WH-MAIN").first()
        if main_wh is None:
            main_wh = Warehouse(
                code="WH-MAIN",
                name="Main Distribution Center",
                branch_id=hq_branch.id,
                city="New York",
                country="USA",
                total_capacity_units=100000,
                is_default=True,
            )
            session.add(main_wh)

        if session.query(TaxRate).filter_by(code="STANDARD").first() is None:
            session.add_all(
                [
                    TaxRate(code="EXEMPT", name="Tax Exempt (0%)", rate_percent=Decimal("0.000")),
                    TaxRate(code="REDUCED", name="Reduced Rate (5%)", rate_percent=Decimal("5.000")),
                    TaxRate(code="STANDARD", name="Standard Tax (10%)", rate_percent=Decimal("10.000")),
                ]
            )

        admin_user = session.query(User).filter_by(username="admin").first()
        if admin_user is None:
            admin_user = User(
                username="admin",
                email="admin@stockmaster.local",
                full_name="System Administrator",
                password_hash=hash_password("Admin@12345"),
                role_id=role_by_name[RoleName.SUPER_ADMIN.value].id,
                branch_id=hq_branch.id,
                is_superuser=True,
                is_active=True,
            )
            session.add(admin_user)

        default_settings = [
            ("company_name", "StockMaster Enterprise", "string", "general", True),
            ("default_currency", "USD", "string", "finance", True),
            ("valuation_method", "weighted_average", "string", "inventory", False),
            ("low_stock_threshold", "10", "integer", "inventory", False),
            ("expiry_warning_days", "30", "integer", "inventory", False),
        ]
        for key, val, vtype, cat, is_pub in default_settings:
            if session.query(SystemSetting).filter_by(key=key).first() is None:
                session.add(
                    SystemSetting(
                        key=key,
                        value=val,
                        value_type=vtype,
                        category=cat,
                        is_public=is_pub,
                    )
                )
