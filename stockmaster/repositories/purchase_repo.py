"""Purchase order, goods receipt, and supplier payment repositories."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from stockmaster.models.purchase import GoodsReceipt, PurchaseOrder, SupplierPayment
from stockmaster.repositories.base import BaseRepository


class PurchaseOrderRepository(BaseRepository[PurchaseOrder]):
    """Data access for purchase orders."""

    def __init__(self, db: Session) -> None:
        super().__init__(db, PurchaseOrder)

    def get_by_number(self, po_number: str) -> PurchaseOrder | None:
        """Find a purchase order by po_number."""
        stmt = self._base_query().where(PurchaseOrder.po_number == po_number.strip())
        return self.db.execute(stmt).scalar_one_or_none()


class GoodsReceiptRepository(BaseRepository[GoodsReceipt]):
    """Data access for goods receipts."""

    def __init__(self, db: Session) -> None:
        super().__init__(db, GoodsReceipt)

    def list_by_po(self, purchase_order_id: int) -> list[GoodsReceipt]:
        """List all receipts for a purchase order."""
        stmt = select(GoodsReceipt).where(GoodsReceipt.purchase_order_id == purchase_order_id)
        return list(self.db.execute(stmt).scalars().all())


class SupplierPaymentRepository(BaseRepository[SupplierPayment]):
    """Data access for supplier payments."""

    def __init__(self, db: Session) -> None:
        super().__init__(db, SupplierPayment)
