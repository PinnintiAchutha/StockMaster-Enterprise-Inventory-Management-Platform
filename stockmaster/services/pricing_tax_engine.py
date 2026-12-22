"""Tiered Volume Discount, Promo Code, and Compound Tax Pricing Engine."""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from stockmaster.models import DiscountRule
from stockmaster.models.rma_fulfillment import TieredDiscountRule
from stockmaster.repositories.product_repo import ProductRepository
from stockmaster.schemas.rma_fulfillment import PriceQuoteRequest, TieredDiscountCreate


class PricingTaxEngine:
    """Computes final line pricing with tiered volume discounts, promo codes, and taxes."""

    def __init__(self, db: Session) -> None:
        self.db = db
        self.product_repo = ProductRepository(db)

    def create_tiered_discount(self, payload: TieredDiscountCreate) -> TieredDiscountRule:
        """Create a volume-based tiered discount rule."""
        rule = TieredDiscountRule(
            name=payload.name.strip(),
            product_id=payload.product_id,
            category_id=payload.category_id,
            min_quantity=payload.min_quantity,
            discount_percent=payload.discount_percent,
        )
        self.db.add(rule)
        self.db.commit()
        self.db.refresh(rule)
        return rule

    def quote_price(self, payload: PriceQuoteRequest) -> dict[str, Any]:
        """Calculate itemized quote including tiered discounts, promo code, and tax."""
        product = self.product_repo.get_or_404(payload.product_id)
        qty = payload.quantity
        gross_subtotal = product.selling_price * Decimal(qty)

        # Find best applicable tiered volume discount
        tiers = list(
            self.db.execute(
                select(TieredDiscountRule).where(
                    TieredDiscountRule.is_active.is_(True),
                    TieredDiscountRule.min_quantity <= qty,
                )
            )
            .scalars()
            .all()
        )
        best_tier_pct = Decimal("0.00")
        for tier in tiers:
            applies = (
                (tier.product_id == product.id)
                or (tier.category_id is not None and tier.category_id == product.category_id)
                or (tier.product_id is None and tier.category_id is None)
            )
            if applies and tier.discount_percent > best_tier_pct:
                best_tier_pct = tier.discount_percent

        tier_discount = gross_subtotal * (best_tier_pct / Decimal("100"))
        after_tier = gross_subtotal - tier_discount

        promo_discount = Decimal("0.00")
        if payload.promo_code:
            today = date.today()
            promo = self.db.execute(
                select(DiscountRule).where(
                    DiscountRule.code == payload.promo_code.strip().upper(),
                    DiscountRule.is_active.is_(True),
                )
            ).scalar_one_or_none()
            if promo is not None:
                date_ok = (promo.start_date is None or promo.start_date <= today) and (
                    promo.end_date is None or promo.end_date >= today
                )
                if date_ok and after_tier >= promo.min_order_amount and qty >= promo.min_quantity:
                    if promo.discount_type == "percentage":
                        promo_discount = after_tier * (promo.value / Decimal("100"))
                    else:
                        promo_discount = min(after_tier, promo.value)

        taxable_base = max(Decimal("0.00"), after_tier - promo_discount)
        tax_rate = product.tax_percent / Decimal("100")
        tax_amount = taxable_base * tax_rate
        if payload.compound_tax and tax_amount > 0:
            # Example secondary surcharge of 1% on tax-inclusive amount
            tax_amount += (taxable_base + tax_amount) * Decimal("0.01")

        final_total = taxable_base + tax_amount
        return {
            "product_id": product.id,
            "sku": product.sku,
            "quantity": qty,
            "unit_price": float(round(product.selling_price, 2)),
            "gross_subtotal": float(round(gross_subtotal, 2)),
            "tiered_discount_percent": float(best_tier_pct),
            "tiered_discount_amount": float(round(tier_discount, 2)),
            "promo_discount_amount": float(round(promo_discount, 2)),
            "taxable_subtotal": float(round(taxable_base, 2)),
            "tax_amount": float(round(tax_amount, 2)),
            "final_total": float(round(final_total, 2)),
        }
