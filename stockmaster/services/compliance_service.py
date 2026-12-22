"""Enterprise Compliance, RBAC Matrix Audit, and Data Integrity Diagnostics."""

from __future__ import annotations

from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from stockmaster.models import (
    InventoryItem,
    Product,
    PurchaseOrder,
    Role,
    SalesOrder,
    User,
)


class ComplianceDiagnosticsService:
    """Performs local data integrity, RBAC hygiene, and stock reconciliation checks."""

    def __init__(self, db: Session) -> None:
        self.db = db

    def run_integrity_audit(self) -> dict[str, Any]:
        """Verify inventory invariants, user security hygiene, and order consistency."""
        negative_stock = [
            {"product_id": i.product_id, "warehouse_id": i.warehouse_id, "qty": i.quantity_on_hand}
            for i in self.db.execute(
                select(InventoryItem).where(InventoryItem.quantity_on_hand < 0)
            )
            .scalars()
            .all()
        ]
        over_reserved = [
            {
                "product_id": i.product_id,
                "warehouse_id": i.warehouse_id,
                "on_hand": i.quantity_on_hand,
                "reserved": i.quantity_reserved,
            }
            for i in self.db.execute(
                select(InventoryItem).where(InventoryItem.quantity_reserved > InventoryItem.quantity_on_hand)
            )
            .scalars()
            .all()
        ]
        locked_users = [
            u.username
            for u in self.db.execute(select(User).where(User.is_deleted.is_(False))).scalars().all()
            if u.is_locked
        ]
        zero_price_products = [
            p.sku
            for p in self.db.execute(
                select(Product).where(Product.is_deleted.is_(False), Product.selling_price <= 0)
            )
            .scalars()
            .all()
        ]
        unbalanced_pos = [
            po.po_number
            for po in self.db.execute(
                select(PurchaseOrder).where(
                    PurchaseOrder.is_deleted.is_(False),
                    PurchaseOrder.amount_paid > PurchaseOrder.total_amount,
                )
            )
            .scalars()
            .all()
        ]
        unbalanced_sos = [
            so.so_number
            for so in self.db.execute(
                select(SalesOrder).where(
                    SalesOrder.is_deleted.is_(False),
                    SalesOrder.amount_paid > SalesOrder.total_amount,
                )
            )
            .scalars()
            .all()
        ]

        issues_found = (
            len(negative_stock)
            + len(over_reserved)
            + len(unbalanced_pos)
            + len(unbalanced_sos)
        )
        return {
            "status": "PASS" if issues_found == 0 else "WARN",
            "issues_found": issues_found,
            "negative_stock_records": negative_stock,
            "over_reserved_records": over_reserved,
            "locked_user_accounts": locked_users,
            "zero_selling_price_skus": zero_price_products,
            "overpaid_purchase_orders": unbalanced_pos,
            "overpaid_sales_orders": unbalanced_sos,
        }

    def audit_rbac_matrix(self) -> list[dict[str, Any]]:
        """Return a summary of every role and its granted permissions."""
        roles = list(self.db.execute(select(Role)).scalars().all())
        return [
            {
                "role_name": r.name,
                "display_name": r.display_name,
                "is_system_role": r.is_system_role,
                "is_active": r.is_active,
                "permission_count": len(r.permission_codes),
                "permissions": sorted(r.permission_codes),
            }
            for r in roles
        ]
