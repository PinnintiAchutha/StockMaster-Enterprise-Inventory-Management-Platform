"""Deterministic local benchmark dataset generator for load and analytics testing."""

from __future__ import annotations

import random
from datetime import date, timedelta
from decimal import Decimal

from sqlalchemy.orm import Session

from stockmaster.core.constants import StockMovementType
from stockmaster.models import Brand, Category, Product, Warehouse
from stockmaster.services.inventory_service import InventoryService


def generate_benchmark_catalog(
    db: Session,
    *,
    num_products: int = 50,
    seed: int = 42,
) -> dict[str, int]:
    """Generate a deterministic multi-category benchmark catalog with stock movements."""
    rng = random.Random(seed)
    categories = list(db.query(Category).all())
    brands = list(db.query(Brand).all())
    warehouses = list(db.query(Warehouse).all())

    if not categories:
        cat = Category(code="BENCH", name="Benchmark Goods")
        db.add(cat)
        db.flush()
        categories = [cat]
    if not brands:
        br = Brand(code="BBRAND", name="Benchmark Brand")
        db.add(br)
        db.flush()
        brands = [br]

    inv_svc = InventoryService(db)
    created_products = 0
    created_movements = 0

    for idx in range(1, num_products + 1):
        sku = f"SKU-BM-{idx:04d}"
        if db.query(Product).filter_by(sku=sku).first() is not None:
            continue
        p_price = Decimal(str(round(rng.uniform(5.0, 250.0), 2)))
        s_price = round(p_price * Decimal(str(round(rng.uniform(1.25, 2.2), 2))), 2)
        prod = Product(
            sku=sku,
            name=f"Benchmark Item {idx:04d}",
            category_id=rng.choice(categories).id,
            brand_id=rng.choice(brands).id,
            purchase_price=p_price,
            selling_price=s_price,
            min_stock=rng.randint(5, 25),
            max_stock=rng.randint(200, 1000),
            reorder_level=rng.randint(15, 50),
            reorder_quantity=rng.randint(30, 120),
        )
        db.add(prod)
        db.flush()
        created_products += 1

        for wh in warehouses:
            qty = rng.randint(10, 150)
            inv_svc.apply_stock_change(
                product_id=prod.id,
                warehouse_id=wh.id,
                quantity_delta=qty,
                movement_type=StockMovementType.INITIAL_STOCK,
                unit_cost=p_price,
                notes=f"Benchmark seed {date.today() - timedelta(days=30)}",
            )
            created_movements += 1

    db.commit()
    return {"products_created": created_products, "movements_created": created_movements}
