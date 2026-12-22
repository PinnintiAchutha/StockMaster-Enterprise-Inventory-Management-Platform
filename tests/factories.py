"""Factory Boy factories for StockMaster ORM models."""

from __future__ import annotations

from decimal import Decimal

import factory

from stockmaster.models import Brand, Category, Customer, Product, Supplier, Warehouse


class CategoryFactory(factory.Factory):
    """Factory for Category instances."""

    class Meta:
        model = Category

    code = factory.Sequence(lambda n: f"CAT-{n:03d}")
    name = factory.Sequence(lambda n: f"Category {n}")


class BrandFactory(factory.Factory):
    """Factory for Brand instances."""

    class Meta:
        model = Brand

    code = factory.Sequence(lambda n: f"BR-{n:03d}")
    name = factory.Sequence(lambda n: f"Brand {n}")


class ProductFactory(factory.Factory):
    """Factory for Product instances."""

    class Meta:
        model = Product

    sku = factory.Sequence(lambda n: f"SKU-FAC-{n:04d}")
    name = factory.Sequence(lambda n: f"Enterprise Product {n}")
    purchase_price = Decimal("50.00")
    selling_price = Decimal("95.00")
    tax_percent = Decimal("10.000")
    min_stock = 10
    max_stock = 500
    reorder_level = 20
    reorder_quantity = 40


class SupplierFactory(factory.Factory):
    """Factory for Supplier instances."""

    class Meta:
        model = Supplier

    code = factory.Sequence(lambda n: f"SUP-F{n:03d}")
    name = factory.Sequence(lambda n: f"Supplier Corp {n}")
    email = factory.Sequence(lambda n: f"supplier{n}@stockmaster.local")


class CustomerFactory(factory.Factory):
    """Factory for Customer instances."""

    class Meta:
        model = Customer

    code = factory.Sequence(lambda n: f"CUST-F{n:03d}")
    name = factory.Sequence(lambda n: f"Customer LLC {n}")
    email = factory.Sequence(lambda n: f"customer{n}@stockmaster.local")


class WarehouseFactory(factory.Factory):
    """Factory for Warehouse instances."""

    class Meta:
        model = Warehouse

    code = factory.Sequence(lambda n: f"WH-F{n:03d}")
    name = factory.Sequence(lambda n: f"Warehouse Hub {n}")
    total_capacity_units = 50000
