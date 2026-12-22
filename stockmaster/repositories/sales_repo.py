"""Sales order, dispatch, payment, invoice, and return repositories."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from stockmaster.models.invoice import Invoice
from stockmaster.models.sales import CustomerPayment, GoodsDispatch, SalesOrder, StockReturn
from stockmaster.repositories.base import BaseRepository


class SalesOrderRepository(BaseRepository[SalesOrder]):
    """Data access for sales orders."""

    def __init__(self, db: Session) -> None:
        super().__init__(db, SalesOrder)

    def get_by_number(self, so_number: str) -> SalesOrder | None:
        """Find a sales order by so_number."""
        stmt = self._base_query().where(SalesOrder.so_number == so_number.strip())
        return self.db.execute(stmt).scalar_one_or_none()


class GoodsDispatchRepository(BaseRepository[GoodsDispatch]):
    """Data access for goods dispatches."""

    def __init__(self, db: Session) -> None:
        super().__init__(db, GoodsDispatch)

    def list_by_so(self, sales_order_id: int) -> list[GoodsDispatch]:
        """List dispatches for a sales order."""
        stmt = select(GoodsDispatch).where(GoodsDispatch.sales_order_id == sales_order_id)
        return list(self.db.execute(stmt).scalars().all())


class CustomerPaymentRepository(BaseRepository[CustomerPayment]):
    """Data access for customer payments."""

    def __init__(self, db: Session) -> None:
        super().__init__(db, CustomerPayment)


class InvoiceRepository(BaseRepository[Invoice]):
    """Data access for purchase and sales invoices."""

    def __init__(self, db: Session) -> None:
        super().__init__(db, Invoice)

    def get_by_number(self, invoice_number: str) -> Invoice | None:
        """Find an invoice by invoice_number."""
        stmt = select(Invoice).where(Invoice.invoice_number == invoice_number.strip())
        return self.db.execute(stmt).scalar_one_or_none()


class StockReturnRepository(BaseRepository[StockReturn]):
    """Data access for customer and supplier stock returns."""

    def __init__(self, db: Session) -> None:
        super().__init__(db, StockReturn)
