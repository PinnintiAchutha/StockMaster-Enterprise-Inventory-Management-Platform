"""Product management service with SKU generation, image upload, and CSV/Excel I/O."""

from __future__ import annotations

import io
import secrets
from decimal import Decimal
from pathlib import Path

import pandas as pd
from sqlalchemy.orm import Session

from stockmaster.core.config import get_settings
from stockmaster.core.constants import AuditAction
from stockmaster.core.exceptions import BusinessRuleError, ConflictError
from stockmaster.core.pagination import PaginatedResponse, PaginationParams
from stockmaster.core.validators import sanitize_upload_filename, validate_barcode, validate_sku
from stockmaster.models.product import Product, ProductBarcode
from stockmaster.models.user import User
from stockmaster.repositories.catalog_repo import BrandRepository, CategoryRepository
from stockmaster.repositories.inventory_repo import InventoryRepository
from stockmaster.repositories.product_repo import ProductRepository
from stockmaster.schemas.product import (
    ProductBarcodeCreate,
    ProductCreate,
    ProductImportSummary,
    ProductUpdate,
)
from stockmaster.services.audit_service import AuditService


class ProductService:
    """Handles product lifecycle, SKU/barcode generation, and bulk import/export."""

    def __init__(self, db: Session) -> None:
        self.db = db
        self.repo = ProductRepository(db)
        self.cat_repo = CategoryRepository(db)
        self.brand_repo = BrandRepository(db)
        self.inv_repo = InventoryRepository(db)
        self.audit = AuditService(db)
        self.settings = get_settings()

    def generate_unique_sku(self, prefix: str = "SKU") -> str:
        """Generate a unique uppercase SKU code."""
        clean_prefix = "".join(ch for ch in prefix.upper() if ch.isalnum())[:8] or "SKU"
        for _ in range(10):
            candidate = f"{clean_prefix}-{secrets.token_hex(3).upper()}"
            if self.repo.get_by_sku(candidate) is None:
                return candidate
        return f"{clean_prefix}-{secrets.token_hex(5).upper()}"

    def create_product(self, payload: ProductCreate, *, actor: User | None = None) -> Product:
        """Create a new product with validated SKU, barcode, and stock thresholds."""
        sku = validate_sku(payload.sku)
        if self.repo.get_by_sku(sku) is not None:
            raise ConflictError(f"Product with SKU '{sku}' already exists.")

        barcode = validate_barcode(payload.barcode) if payload.barcode else None
        if barcode and self.repo.get_by_barcode(barcode) is not None:
            raise ConflictError(f"Barcode '{barcode}' is already assigned to another product.")

        if payload.max_stock < payload.min_stock:
            raise BusinessRuleError("Maximum stock cannot be less than minimum stock.")

        if payload.category_id is not None:
            self.cat_repo.get_or_404(payload.category_id)
        if payload.brand_id is not None:
            self.brand_repo.get_or_404(payload.brand_id)

        data = payload.model_dump()
        data["sku"] = sku
        data["barcode"] = barcode
        data["status"] = payload.status.value
        data["valuation_method"] = payload.valuation_method.value
        if actor:
            data["created_by"] = actor.id
            data["updated_by"] = actor.id

        product = self.repo.create(Product(**data))
        self.audit.log_action(
            action=AuditAction.CREATE.value,
            entity_type="product",
            entity_id=product.id,
            user_id=actor.id if actor else None,
            username=actor.username if actor else None,
            new_values={"sku": product.sku, "name": product.name},
        )
        self.db.commit()
        return product

    def update_product(
        self,
        product_id: int,
        payload: ProductUpdate,
        *,
        actor: User | None = None,
    ) -> Product:
        """Update product details with threshold and uniqueness validation."""
        product = self.repo.get_or_404(product_id)
        updates = payload.model_dump(exclude_unset=True)

        if "barcode" in updates and updates["barcode"]:
            cleaned_bc = validate_barcode(updates["barcode"])
            existing = self.repo.get_by_barcode(cleaned_bc)
            if existing is not None and existing.id != product_id:
                raise ConflictError(f"Barcode '{cleaned_bc}' is already assigned.")
            updates["barcode"] = cleaned_bc

        new_min = updates.get("min_stock", product.min_stock)
        new_max = updates.get("max_stock", product.max_stock)
        if new_max < new_min:
            raise BusinessRuleError("Maximum stock cannot be less than minimum stock.")

        if "status" in updates and updates["status"] is not None:
            updates["status"] = updates["status"].value
        if actor:
            updates["updated_by"] = actor.id

        updated = self.repo.update(product, updates)
        self.audit.log_action(
            action=AuditAction.UPDATE.value,
            entity_type="product",
            entity_id=updated.id,
            user_id=actor.id if actor else None,
            username=actor.username if actor else None,
            new_values=updates,
        )
        self.db.commit()
        return updated

    def delete_product(self, product_id: int, *, actor: User | None = None) -> None:
        """Soft-delete a product after verifying no active stock remains on hand."""
        product = self.repo.get_or_404(product_id)
        on_hand = self.inv_repo.get_total_on_hand(product_id)
        if on_hand > 0:
            raise BusinessRuleError(
                f"Cannot delete product '{product.sku}' while {on_hand} units remain in stock."
            )
        self.repo.soft_delete(product)
        self.audit.log_action(
            action=AuditAction.DELETE.value,
            entity_type="product",
            entity_id=product.id,
            user_id=actor.id if actor else None,
            username=actor.username if actor else None,
            old_values={"sku": product.sku},
        )
        self.db.commit()

    def add_barcode(self, product_id: int, payload: ProductBarcodeCreate) -> ProductBarcode:
        """Attach an additional barcode to a product."""
        self.repo.get_or_404(product_id)
        barcode = validate_barcode(payload.barcode)
        if self.repo.get_by_barcode(barcode) is not None:
            raise ConflictError(f"Barcode '{barcode}' is already in use.")
        record = ProductBarcode(
            product_id=product_id,
            barcode=barcode,
            barcode_type=payload.barcode_type,
            is_primary=payload.is_primary,
        )
        self.db.add(record)
        self.db.commit()
        self.db.refresh(record)
        return record

    def save_product_image(self, product_id: int, filename: str, content: bytes) -> Product:
        """Validate and save a local product image file."""
        product = self.repo.get_or_404(product_id)
        max_bytes = self.settings.max_upload_size_mb * 1024 * 1024
        if len(content) > max_bytes:
            raise BusinessRuleError(
                f"Image exceeds maximum allowed size of {self.settings.max_upload_size_mb} MB."
            )
        safe_name = sanitize_upload_filename(filename)
        target_name = f"prod_{product_id}_{secrets.token_hex(4)}_{safe_name}"
        self.settings.ensure_directories()
        target_path: Path = self.settings.upload_dir / target_name
        target_path.write_bytes(content)

        product.image_path = str(target_path)
        self.db.commit()
        self.db.refresh(product)
        return product

    def search_products(
        self,
        params: PaginationParams,
        *,
        query: str | None = None,
        category_id: int | None = None,
        brand_id: int | None = None,
        status: str | None = None,
        is_active: bool | None = None,
    ) -> PaginatedResponse[Product]:
        """Search and paginate products."""
        return self.repo.search(
            params,
            query=query,
            category_id=category_id,
            brand_id=brand_id,
            status=status,
            is_active=is_active,
        )

    def import_from_dataframe(self, df: pd.DataFrame, *, actor: User | None = None) -> ProductImportSummary:
        """Import or update products from a Pandas DataFrame (CSV/Excel)."""
        created_count = 0
        updated_count = 0
        failed_count = 0
        errors: list[str] = []

        for idx, row in df.iterrows():
            try:
                sku_val = row.get("sku")
                name_val = row.get("name")
                raw_sku = "" if pd.isna(sku_val) else str(sku_val).strip()
                name = "" if pd.isna(name_val) else str(name_val).strip()
                if not raw_sku or not name:
                    raise ValueError("Missing required 'sku' or 'name' column.")

                sku = validate_sku(raw_sku)
                existing = self.repo.get_by_sku(sku)
                purchase_price = Decimal(str(row.get("purchase_price", 0) or 0))
                selling_price = Decimal(str(row.get("selling_price", 0) or 0))
                min_stock = int(row.get("min_stock", 10) or 10)
                max_stock = int(row.get("max_stock", 1000) or 1000)
                reorder_level = int(row.get("reorder_level", 20) or 20)

                if existing is None:
                    prod = Product(
                        sku=sku,
                        name=name,
                        description=str(row.get("description", "") or "") or None,
                        unit_of_measure=str(row.get("unit_of_measure", "unit") or "unit"),
                        purchase_price=purchase_price,
                        selling_price=selling_price,
                        min_stock=min_stock,
                        max_stock=max_stock,
                        reorder_level=reorder_level,
                        created_by=actor.id if actor else None,
                    )
                    self.db.add(prod)
                    created_count += 1
                else:
                    existing.name = name
                    existing.purchase_price = purchase_price
                    existing.selling_price = selling_price
                    existing.min_stock = min_stock
                    existing.max_stock = max_stock
                    existing.reorder_level = reorder_level
                    updated_count += 1
            except Exception as exc:
                failed_count += 1
                errors.append(f"Row {int(idx) + 1}: {exc}")

        self.db.commit()
        return ProductImportSummary(
            total_rows=len(df),
            created_count=created_count,
            updated_count=updated_count,
            failed_count=failed_count,
            errors=errors[:50],
        )

    def import_from_bytes(
        self,
        content: bytes,
        file_ext: str,
        *,
        actor: User | None = None,
    ) -> ProductImportSummary:
        """Parse CSV or Excel bytes and import products."""
        ext = file_ext.lower()
        if ext == ".csv":
            df = pd.read_csv(io.BytesIO(content))
        elif ext in {".xlsx", ".xls"}:
            df = pd.read_excel(io.BytesIO(content))
        else:
            raise BusinessRuleError("Unsupported import format. Use .csv or .xlsx.")
        return self.import_from_dataframe(df, actor=actor)

    def export_products_dataframe(self) -> pd.DataFrame:
        """Export all active products to a Pandas DataFrame."""
        products = self.repo.list_all()
        rows = [
            {
                "id": p.id,
                "sku": p.sku,
                "barcode": p.barcode or "",
                "name": p.name,
                "category": p.category.name if p.category else "",
                "brand": p.brand.name if p.brand else "",
                "unit_of_measure": p.unit_of_measure,
                "purchase_price": float(p.purchase_price),
                "selling_price": float(p.selling_price),
                "tax_percent": float(p.tax_percent),
                "min_stock": p.min_stock,
                "max_stock": p.max_stock,
                "reorder_level": p.reorder_level,
                "status": p.status,
            }
            for p in products
        ]
        return pd.DataFrame(rows)
