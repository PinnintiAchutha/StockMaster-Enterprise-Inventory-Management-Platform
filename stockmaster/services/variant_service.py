"""Product Variant Matrix & Attribute Management Service."""

from __future__ import annotations

import json
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from stockmaster.core.exceptions import ConflictError, InsufficientStockError, NotFoundError
from stockmaster.core.validators import validate_sku
from stockmaster.models.commerce_ext import ProductVariant
from stockmaster.repositories.product_repo import ProductRepository
from stockmaster.schemas.commerce_ext import ProductVariantCreate


class VariantService:
    """Manages product SKU variants, attribute matrices, and variant-level stock."""

    def __init__(self, db: Session) -> None:
        self.db = db
        self.product_repo = ProductRepository(db)

    def create_variant(self, payload: ProductVariantCreate) -> ProductVariant:
        """Create a new SKU variant under a parent product."""
        self.product_repo.get_or_404(payload.product_id)
        v_sku = validate_sku(payload.variant_sku)
        if self.db.execute(select(ProductVariant).where(ProductVariant.variant_sku == v_sku)).scalar_one_or_none():
            raise ConflictError(f"Variant SKU '{v_sku}' already exists.")

        variant = ProductVariant(
            product_id=payload.product_id,
            variant_sku=v_sku,
            barcode=payload.barcode.strip() if payload.barcode else None,
            attributes_json=json.dumps(payload.attributes, sort_keys=True),
            additional_cost=payload.additional_cost,
            additional_price=payload.additional_price,
            stock_quantity=payload.stock_quantity,
        )
        self.db.add(variant)
        self.db.commit()
        self.db.refresh(variant)
        return variant

    def list_by_product(self, product_id: int) -> list[ProductVariant]:
        """List all variants for a parent product."""
        self.product_repo.get_or_404(product_id)
        return list(
            self.db.execute(
                select(ProductVariant).where(ProductVariant.product_id == product_id)
            )
            .scalars()
            .all()
        )

    def adjust_variant_stock(self, variant_id: int, delta: int) -> ProductVariant:
        """Adjust stock quantity on a specific product variant."""
        variant = self.db.execute(
            select(ProductVariant).where(ProductVariant.id == variant_id)
        ).scalar_one_or_none()
        if variant is None:
            raise NotFoundError(f"Variant #{variant_id} not found.")
        if variant.stock_quantity + delta < 0:
            raise InsufficientStockError("Insufficient stock on variant.")
        variant.stock_quantity += delta
        self.db.commit()
        self.db.refresh(variant)
        return variant

    def get_effective_pricing(self, variant_id: int) -> dict[str, Any]:
        """Return effective purchase cost and selling price combining parent + variant deltas."""
        variant = self.db.execute(
            select(ProductVariant).where(ProductVariant.id == variant_id)
        ).scalar_one_or_none()
        if variant is None:
            raise NotFoundError(f"Variant #{variant_id} not found.")
        parent = self.product_repo.get_or_404(variant.product_id)
        return {
            "variant_id": variant.id,
            "variant_sku": variant.variant_sku,
            "effective_cost": float(round(parent.purchase_price + variant.additional_cost, 2)),
            "effective_price": float(round(parent.selling_price + variant.additional_price, 2)),
            "attributes": json.loads(variant.attributes_json),
            "stock_quantity": variant.stock_quantity,
        }
