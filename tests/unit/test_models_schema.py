"""Unit tests verifying all ORM models, tables, relationships, and constraints."""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from pathlib import Path

from sqlalchemy import inspect
from sqlalchemy.orm import sessionmaker

from stockmaster.core.security import hash_password
from stockmaster.db.base import Base
from stockmaster.db.session import create_db_engine
from stockmaster.models import (
    Branch,
    Brand,
    Category,
    Customer,
    InventoryItem,
    Invoice,
    InvoiceLine,
    Permission,
    Product,
    ProductBatch,
    PurchaseItem,
    PurchaseOrder,
    Role,
    RolePermission,
    SalesItem,
    SalesOrder,
    Supplier,
    User,
    Warehouse,
)


def test_all_required_tables_exist(tmp_path: Path) -> None:
    """Verify all enterprise tables are registered and created in SQLite."""
    db_path = tmp_path / "schema_test.db"
    engine = create_db_engine(f"sqlite:///{db_path.as_posix()}")
    Base.metadata.create_all(bind=engine)

    inspector = inspect(engine)
    tables = set(inspector.get_table_names())
    expected_tables = {
        "users",
        "roles",
        "permissions",
        "role_permissions",
        "branches",
        "products",
        "product_barcodes",
        "categories",
        "brands",
        "tax_rates",
        "discount_rules",
        "suppliers",
        "customers",
        "warehouses",
        "warehouse_zones",
        "warehouse_bins",
        "inventory",
        "stock_movements",
        "stock_transfers",
        "stock_transfer_items",
        "stock_adjustments",
        "stock_reconciliations",
        "product_batches",
        "serial_numbers",
        "purchase_orders",
        "purchase_items",
        "goods_receipts",
        "supplier_payments",
        "sales_orders",
        "sales_items",
        "goods_dispatches",
        "customer_payments",
        "invoices",
        "invoice_lines",
        "returns",
        "notifications",
        "audit_logs",
        "login_history",
        "report_executions",
        "system_settings",
    }
    assert expected_tables.issubset(tables)
    engine.dispose()


def test_orm_relationships_and_properties(tmp_path: Path) -> None:
    """Verify ORM model creation, relationships, and computed properties."""
    db_path = tmp_path / "rel_test.db"
    engine = create_db_engine(f"sqlite:///{db_path.as_posix()}")
    Base.metadata.create_all(bind=engine)
    factory = sessionmaker(bind=engine, expire_on_commit=False)

    with factory() as session:
        perm = Permission(code="products:read", name="Read Products", module="products")
        role = Role(name="inventory_manager", display_name="Inventory Manager", is_system_role=True)
        branch = Branch(code="HQ", name="Headquarters", is_headquarters=True)
        session.add_all([perm, role, branch])
        session.flush()

        session.add(RolePermission(role_id=role.id, permission_id=perm.id))
        user = User(
            username="inv_mgr",
            email="mgr@stockmaster.local",
            full_name="Inventory Manager",
            password_hash=hash_password("SecurePass#1"),
            role_id=role.id,
            branch_id=branch.id,
        )
        cat = Category(code="ELEC", name="Electronics")
        brand = Brand(code="ACME", name="Acme Corp")
        wh = Warehouse(code="WH-MAIN", name="Main Warehouse", branch_id=branch.id, is_default=True)
        sup = Supplier(code="SUP-1", name="Global Supply Co")
        cust = Customer(code="CUST-1", name="Retail Partner")
        session.add_all([user, cat, brand, wh, sup, cust])
        session.flush()

        prod = Product(
            sku="SKU-ELEC-001",
            name="Enterprise Scanner",
            category_id=cat.id,
            brand_id=brand.id,
            purchase_price=Decimal("100.00"),
            selling_price=Decimal("150.00"),
        )
        session.add(prod)
        session.flush()

        inv = InventoryItem(
            product_id=prod.id,
            warehouse_id=wh.id,
            quantity_on_hand=50,
            quantity_reserved=10,
            average_cost=Decimal("100.0000"),
        )
        batch = ProductBatch(
            product_id=prod.id,
            warehouse_id=wh.id,
            batch_number="BATCH-2026-01",
            initial_quantity=50,
            remaining_quantity=50,
            unit_cost=Decimal("100.0000"),
        )
        po = PurchaseOrder(
            po_number="PO-2026-0001",
            supplier_id=sup.id,
            warehouse_id=wh.id,
            order_date=date(2026, 12, 1),
            total_amount=Decimal("5000.00"),
        )
        po.items.append(
            PurchaseItem(
                product_id=prod.id,
                quantity_ordered=50,
                unit_cost=Decimal("100.0000"),
                line_total=Decimal("5000.00"),
            )
        )
        so = SalesOrder(
            so_number="SO-2026-0001",
            customer_id=cust.id,
            warehouse_id=wh.id,
            order_date=date(2026, 12, 2),
            total_amount=Decimal("1500.00"),
        )
        so.items.append(
            SalesItem(
                product_id=prod.id,
                quantity_ordered=10,
                unit_price=Decimal("150.00"),
                line_total=Decimal("1500.00"),
            )
        )
        inv_doc = Invoice(
            invoice_number="INV-2026-0001",
            invoice_type="sales",
            customer_id=cust.id,
            issue_date=date(2026, 12, 2),
            subtotal=Decimal("1500.00"),
            total_amount=Decimal("1500.00"),
            amount_paid=Decimal("500.00"),
        )
        inv_doc.lines.append(
            InvoiceLine(
                product_id=prod.id,
                description="Enterprise Scanner",
                quantity=10,
                unit_price=Decimal("150.00"),
                line_total=Decimal("1500.00"),
            )
        )
        session.add_all([inv, batch, po, so, inv_doc])
        session.commit()

        assert inv.quantity_available == 40
        assert inv.stock_value == Decimal("5000.0000")
        assert inv_doc.balance_due == Decimal("1000.00")
        assert "products:read" in user.role.permission_codes

    engine.dispose()
