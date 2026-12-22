"""Automated Inventory Health Scanner & Auto-Draft PO Generator."""

from __future__ import annotations

from datetime import date, timedelta
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from stockmaster.core.config import get_settings
from stockmaster.core.constants import InvoiceStatus, NotificationSeverity, NotificationType
from stockmaster.models import Invoice, Notification, ProductBatch
from stockmaster.services.analytics_service import AnalyticsService


class InventoryHealthScanner:
    """Scans inventory, batches, and invoices to generate actionable alerts."""

    def __init__(self, db: Session) -> None:
        self.db = db
        self.settings = get_settings()
        self.analytics = AnalyticsService(db)

    def run_full_scan(self, *, persist_notifications: bool = True) -> dict[str, Any]:
        """Execute a full health check across stock levels, expiry dates, and overdue invoices."""
        reorder_items = self.analytics.get_reorder_suggestions()
        expiring_batches = list(
            self.db.execute(
                select(ProductBatch).where(
                    ProductBatch.is_active.is_(True),
                    ProductBatch.remaining_quantity > 0,
                    ProductBatch.expiry_date.is_not(None),
                    ProductBatch.expiry_date <= date.today() + timedelta(days=self.settings.expiry_warning_days),
                )
            )
            .scalars()
            .all()
        )
        overdue_invoices = list(
            self.db.execute(
                select(Invoice).where(
                    Invoice.status.in_([InvoiceStatus.ISSUED.value, InvoiceStatus.PARTIALLY_PAID.value]),
                    Invoice.due_date.is_not(None),
                    Invoice.due_date < date.today(),
                )
            )
            .scalars()
            .all()
        )

        created_alerts = 0
        if persist_notifications:
            for item in reorder_items:
                sev = (
                    NotificationSeverity.CRITICAL.value
                    if item.urgency == "critical"
                    else NotificationSeverity.WARNING.value
                )
                self.db.add(
                    Notification(
                        notification_type=NotificationType.REORDER_SUGGESTION.value,
                        severity=sev,
                        title=f"Reorder Needed: {item.sku} ({item.warehouse_name})",
                        message=(
                            f"Available: {item.current_available}, Reorder Level: {item.reorder_level}. "
                            f"Suggested PO qty: {item.suggested_order_qty}."
                        ),
                        entity_type="product",
                        entity_id=item.product_id,
                    )
                )
                created_alerts += 1

            for batch in expiring_batches:
                is_expired = batch.expiry_date is not None and batch.expiry_date < date.today()
                self.db.add(
                    Notification(
                        notification_type=(
                            NotificationType.EXPIRED.value
                            if is_expired
                            else NotificationType.EXPIRY_WARNING.value
                        ),
                        severity=(
                            NotificationSeverity.CRITICAL.value
                            if is_expired
                            else NotificationSeverity.WARNING.value
                        ),
                        title=f"Batch {'Expired' if is_expired else 'Expiring Soon'}: {batch.batch_number}",
                        message=(
                            f"Batch {batch.batch_number} ({batch.remaining_quantity} units) "
                            f"expiry date: {batch.expiry_date}."
                        ),
                        entity_type="product_batch",
                        entity_id=batch.id,
                    )
                )
                created_alerts += 1

            for inv in overdue_invoices:
                self.db.add(
                    Notification(
                        notification_type=NotificationType.PAYMENT_DUE.value,
                        severity=NotificationSeverity.WARNING.value,
                        title=f"Overdue Invoice: {inv.invoice_number}",
                        message=f"Balance due ${float(inv.balance_due):,.2f} was due on {inv.due_date}.",
                        entity_type="invoice",
                        entity_id=inv.id,
                    )
                )
                created_alerts += 1

            self.db.commit()

        return {
            "reorder_alerts": len(reorder_items),
            "expiring_batch_alerts": len(expiring_batches),
            "overdue_invoice_alerts": len(overdue_invoices),
            "notifications_created": created_alerts,
        }
