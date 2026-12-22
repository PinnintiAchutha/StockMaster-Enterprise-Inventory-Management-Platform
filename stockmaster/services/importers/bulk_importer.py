"""Bulk CSV/Excel importers for Categories, Brands, Suppliers, Customers, and Opening Stock."""

from __future__ import annotations

import io
from decimal import Decimal
from typing import Any

import pandas as pd
from sqlalchemy.orm import Session

from stockmaster.core.constants import StockMovementType
from stockmaster.core.exceptions import BusinessRuleError
from stockmaster.core.validators import validate_code
from stockmaster.models import Brand, Category, Customer, Supplier
from stockmaster.repositories.catalog_repo import BrandRepository, CategoryRepository
from stockmaster.repositories.partner_repo import CustomerRepository, SupplierRepository
from stockmaster.repositories.product_repo import ProductRepository
from stockmaster.repositories.warehouse_repo import WarehouseRepository
from stockmaster.services.inventory_service import InventoryService


class BulkDataImporter:
    """Validates and imports master data and opening stock from CSV or Excel bytes."""

    def __init__(self, db: Session) -> None:
        self.db = db
        self.cat_repo = CategoryRepository(db)
        self.brand_repo = BrandRepository(db)
        self.sup_repo = SupplierRepository(db)
        self.cust_repo = CustomerRepository(db)
        self.prod_repo = ProductRepository(db)
        self.wh_repo = WarehouseRepository(db)
        self.inv_svc = InventoryService(db)

    def _read_df(self, content: bytes, file_ext: str) -> pd.DataFrame:
        ext = file_ext.lower()
        if ext == ".csv":
            return pd.read_csv(io.BytesIO(content))
        if ext in {".xlsx", ".xls"}:
            return pd.read_excel(io.BytesIO(content))
        raise BusinessRuleError("Unsupported file format. Use .csv or .xlsx.")

    def import_categories(self, content: bytes, file_ext: str) -> dict[str, Any]:
        """Bulk import or update product categories."""
        df = self._read_df(content, file_ext)
        created, updated, errors = 0, 0, []
        for idx, row in df.iterrows():
            try:
                code = validate_code(str(row["code"]), "Category Code")
                name = str(row["name"]).strip()
                existing = self.cat_repo.get_by_code(code)
                if existing is None:
                    self.db.add(Category(code=code, name=name, description=str(row.get("description", "") or "") or None))
                    created += 1
                else:
                    existing.name = name
                    updated += 1
            except Exception as exc:
                errors.append(f"Row {int(idx) + 1}: {exc}")
        self.db.commit()
        return {"total_rows": len(df), "created": created, "updated": updated, "errors": errors}

    def import_brands(self, content: bytes, file_ext: str) -> dict[str, Any]:
        """Bulk import or update product brands."""
        df = self._read_df(content, file_ext)
        created, updated, errors = 0, 0, []
        for idx, row in df.iterrows():
            try:
                code = validate_code(str(row["code"]), "Brand Code")
                name = str(row["name"]).strip()
                existing = self.brand_repo.get_by_code(code)
                if existing is None:
                    self.db.add(Brand(code=code, name=name, country=str(row.get("country", "") or "") or None))
                    created += 1
                else:
                    existing.name = name
                    updated += 1
            except Exception as exc:
                errors.append(f"Row {int(idx) + 1}: {exc}")
        self.db.commit()
        return {"total_rows": len(df), "created": created, "updated": updated, "errors": errors}

    def import_suppliers(self, content: bytes, file_ext: str) -> dict[str, Any]:
        """Bulk import or update suppliers."""
        df = self._read_df(content, file_ext)
        created, updated, errors = 0, 0, []
        for idx, row in df.iterrows():
            try:
                code = validate_code(str(row["code"]), "Supplier Code")
                name = str(row["name"]).strip()
                existing = self.sup_repo.get_by_code(code)
                if existing is None:
                    self.db.add(
                        Supplier(
                            code=code,
                            name=name,
                            email=str(row.get("email", "") or "") or None,
                            phone=str(row.get("phone", "") or "") or None,
                            city=str(row.get("city", "") or "") or None,
                            country=str(row.get("country", "") or "") or None,
                        )
                    )
                    created += 1
                else:
                    existing.name = name
                    updated += 1
            except Exception as exc:
                errors.append(f"Row {int(idx) + 1}: {exc}")
        self.db.commit()
        return {"total_rows": len(df), "created": created, "updated": updated, "errors": errors}

    def import_customers(self, content: bytes, file_ext: str) -> dict[str, Any]:
        """Bulk import or update customers."""
        df = self._read_df(content, file_ext)
        created, updated, errors = 0, 0, []
        for idx, row in df.iterrows():
            try:
                code = validate_code(str(row["code"]), "Customer Code")
                name = str(row["name"]).strip()
                existing = self.cust_repo.get_by_code(code)
                if existing is None:
                    self.db.add(
                        Customer(
                            code=code,
                            name=name,
                            customer_type=str(row.get("customer_type", "business") or "business"),
                            email=str(row.get("email", "") or "") or None,
                            phone=str(row.get("phone", "") or "") or None,
                            city=str(row.get("city", "") or "") or None,
                        )
                    )
                    created += 1
                else:
                    existing.name = name
                    updated += 1
            except Exception as exc:
                errors.append(f"Row {int(idx) + 1}: {exc}")
        self.db.commit()
        return {"total_rows": len(df), "created": created, "updated": updated, "errors": errors}

    def import_opening_stock(self, content: bytes, file_ext: str) -> dict[str, Any]:
        """Bulk import opening stock balances by SKU and warehouse_code."""
        df = self._read_df(content, file_ext)
        applied, errors = 0, []
        for idx, row in df.iterrows():
            try:
                sku = str(row["sku"]).strip().upper()
                wh_code = str(row["warehouse_code"]).strip().upper()
                qty = int(row["quantity"])
                unit_cost = Decimal(str(row.get("unit_cost", 0) or 0))
                prod = self.prod_repo.get_by_sku(sku)
                if prod is None:
                    raise ValueError(f"Unknown SKU '{sku}'")
                wh = self.wh_repo.get_by_code(wh_code)
                if wh is None:
                    raise ValueError(f"Unknown warehouse '{wh_code}'")
                if qty > 0:
                    self.inv_svc.apply_stock_change(
                        product_id=prod.id,
                        warehouse_id=wh.id,
                        quantity_delta=qty,
                        movement_type=StockMovementType.INITIAL_STOCK,
                        unit_cost=unit_cost if unit_cost > 0 else prod.purchase_price,
                        notes="Bulk opening stock import",
                    )
                    applied += 1
            except Exception as exc:
                errors.append(f"Row {int(idx) + 1}: {exc}")
        self.db.commit()
        return {"total_rows": len(df), "applied": applied, "errors": errors}
