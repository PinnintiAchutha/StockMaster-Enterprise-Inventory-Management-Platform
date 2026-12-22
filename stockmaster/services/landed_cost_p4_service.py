"""Offline Multi-Currency FX Service and Persisted Landed Cost Voucher Engine."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from stockmaster.core.exceptions import BusinessRuleError, NotFoundError
from stockmaster.models.landed_cost import (
    CurrencyRate,
    LandedCostAllocationLine,
    LandedCostVoucher,
)
from stockmaster.models.purchase import PurchaseOrder
from stockmaster.schemas.landed_cost import (
    CurrencyConvertResult,
    CurrencyRateCreate,
    LandedCostVoucherCreate,
)


class OfflineCurrencyService:
    """Manage local FX rates and perform offline currency conversion with USD triangulation."""

    def __init__(self, db: Session) -> None:
        self.db = db

    def upsert_rate(self, payload: CurrencyRateCreate) -> CurrencyRate:
        """Create or update an FX rate for a given pair and date."""
        base = payload.base_currency.upper()
        quote = payload.quote_currency.upper()
        if base == quote:
            raise BusinessRuleError("base_currency and quote_currency must differ")

        existing = self.db.scalar(
            select(CurrencyRate).where(
                CurrencyRate.base_currency == base,
                CurrencyRate.quote_currency == quote,
                CurrencyRate.effective_date == payload.effective_date,
            )
        )
        if existing:
            existing.exchange_rate = payload.exchange_rate
            existing.source = payload.source
            self.db.flush()
            return existing

        rate = CurrencyRate(
            base_currency=base,
            quote_currency=quote,
            exchange_rate=payload.exchange_rate,
            effective_date=payload.effective_date,
            source=payload.source,
        )
        self.db.add(rate)
        self.db.flush()
        return rate

    def _latest_direct_rate(self, base: str, quote: str) -> Decimal | None:
        """Fetch latest direct or inverse rate between two currencies."""
        direct = self.db.scalar(
            select(CurrencyRate)
            .where(CurrencyRate.base_currency == base, CurrencyRate.quote_currency == quote)
            .order_by(CurrencyRate.effective_date.desc())
        )
        if direct:
            return Decimal(direct.exchange_rate)

        inverse = self.db.scalar(
            select(CurrencyRate)
            .where(CurrencyRate.base_currency == quote, CurrencyRate.quote_currency == base)
            .order_by(CurrencyRate.effective_date.desc())
        )
        if inverse and Decimal(inverse.exchange_rate) > 0:
            return (Decimal("1") / Decimal(inverse.exchange_rate)).quantize(Decimal("0.000001"))
        return None

    def convert(self, amount: Decimal, from_currency: str, to_currency: str) -> CurrencyConvertResult:
        """Convert an amount using direct, inverse, or USD-triangulated offline FX rates."""
        src = from_currency.upper()
        dst = to_currency.upper()
        if src == dst:
            return CurrencyConvertResult(
                amount=amount,
                from_currency=src,
                to_currency=dst,
                rate_used=Decimal("1.000000"),
                converted_amount=amount.quantize(Decimal("0.01")),
            )

        rate = self._latest_direct_rate(src, dst)
        if rate is None and src != "USD" and dst != "USD":
            r1 = self._latest_direct_rate(src, "USD")
            r2 = self._latest_direct_rate("USD", dst)
            if r1 is not None and r2 is not None:
                rate = (r1 * r2).quantize(Decimal("0.000001"))

        if rate is None:
            raise NotFoundError(f"No offline FX rate available for {src}->{dst}")

        converted = (amount * rate).quantize(Decimal("0.01"))
        return CurrencyConvertResult(
            amount=amount,
            from_currency=src,
            to_currency=dst,
            rate_used=rate,
            converted_amount=converted,
        )


class LandedCostVoucherService:
    """Create and allocate persisted landed cost vouchers across Purchase Order items."""

    def __init__(self, db: Session) -> None:
        self.db = db

    def create_voucher(self, payload: LandedCostVoucherCreate) -> LandedCostVoucher:
        """Create a draft landed cost voucher for a purchase order."""
        po = self.db.get(PurchaseOrder, payload.purchase_order_id)
        if not po:
            raise NotFoundError("Purchase order not found")

        total_overhead = (
            payload.freight_cost + payload.customs_duty + payload.insurance_cost + payload.handling_fee
        ).quantize(Decimal("0.01"))

        voucher = LandedCostVoucher(
            voucher_number=f"LCV-{uuid.uuid4().hex[:8].upper()}",
            purchase_order_id=po.id,
            freight_cost=payload.freight_cost,
            customs_duty=payload.customs_duty,
            insurance_cost=payload.insurance_cost,
            handling_fee=payload.handling_fee,
            total_landed_overhead=total_overhead,
            allocation_method=payload.allocation_method,
            notes=payload.notes,
        )
        self.db.add(voucher)
        self.db.flush()
        return voucher

    def allocate_voucher(self, voucher_id: int) -> LandedCostVoucher:
        """Allocate voucher overhead across PO items and compute effective landed unit costs."""
        voucher = self.db.get(LandedCostVoucher, voucher_id)
        if not voucher:
            raise NotFoundError("Landed cost voucher not found")
        if voucher.status == "allocated":
            raise BusinessRuleError("Landed cost voucher is already allocated")

        po = self.db.get(PurchaseOrder, voucher.purchase_order_id)
        if not po or not po.items:
            raise BusinessRuleError("Purchase order has no items to allocate landed costs")

        items = [it for it in po.items if it.quantity_ordered > 0]
        if not items:
            raise BusinessRuleError("Purchase order has zero total ordered quantity")

        if voucher.allocation_method == "by_quantity":
            denominator = Decimal(sum(it.quantity_ordered for it in items))
            weights = [Decimal(it.quantity_ordered) for it in items]
        else:
            weights = [Decimal(it.quantity_ordered) * Decimal(it.unit_cost) for it in items]
            denominator = sum(weights, Decimal("0.00"))
            if denominator <= 0:
                denominator = Decimal(sum(it.quantity_ordered for it in items))
                weights = [Decimal(it.quantity_ordered) for it in items]

        remaining_overhead = voucher.total_landed_overhead
        for idx, item in enumerate(items):
            if idx == len(items) - 1:
                line_overhead = remaining_overhead
            else:
                share = weights[idx] / denominator
                line_overhead = (voucher.total_landed_overhead * share).quantize(Decimal("0.01"))
                remaining_overhead -= line_overhead

            per_unit_overhead = (line_overhead / Decimal(item.quantity_ordered)).quantize(Decimal("0.0001"))
            base_cost = Decimal(item.unit_cost).quantize(Decimal("0.0001"))
            effective_cost = (base_cost + per_unit_overhead).quantize(Decimal("0.0001"))

            self.db.add(
                LandedCostAllocationLine(
                    voucher_id=voucher.id,
                    product_id=item.product_id,
                    quantity=item.quantity_ordered,
                    base_unit_cost=base_cost,
                    allocated_overhead_total=line_overhead,
                    allocated_overhead_per_unit=per_unit_overhead,
                    effective_landed_unit_cost=effective_cost,
                )
            )

        voucher.status = "allocated"
        voucher.allocated_at = datetime.now(UTC)
        self.db.flush()
        self.db.refresh(voucher)
        return voucher
