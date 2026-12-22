"""Quality Control Inspection, Supplier Compliance, and Rebate Settlement ORM models."""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import Date, DateTime, ForeignKey, Integer, Numeric, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from stockmaster.db.base import Base
from stockmaster.db.mixins import AuditUserMixin, TimestampMixin


class QualityInspectionLot(Base, TimestampMixin, AuditUserMixin):
    """Incoming or in-process quality control inspection lot."""

    __tablename__ = "quality_inspection_lots"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    lot_number: Mapped[str] = mapped_column(String(48), unique=True, nullable=False, index=True)
    purchase_order_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("purchase_orders.id", ondelete="SET NULL"), nullable=True, index=True
    )
    product_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("products.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    warehouse_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("warehouses.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    supplier_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("suppliers.id", ondelete="SET NULL"), nullable=True, index=True
    )
    sample_size: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    inspected_qty: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    passed_qty: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    failed_qty: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    quarantined_qty: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    defect_rate_pct: Mapped[Decimal] = mapped_column(Numeric(6, 2), default=Decimal("0.00"), nullable=False)
    disposition: Mapped[str] = mapped_column(String(24), default="pending", nullable=False, index=True)
    inspector_name: Mapped[str | None] = mapped_column(String(100), nullable=True)
    inspected_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    defects: Mapped[list[QualityDefectRecord]] = relationship(
        back_populates="inspection_lot",
        cascade="all, delete-orphan",
        lazy="selectin",
    )


class QualityDefectRecord(Base, TimestampMixin):
    """Specific defect observation recorded against a QualityInspectionLot."""

    __tablename__ = "quality_defect_records"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    inspection_lot_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("quality_inspection_lots.id", ondelete="CASCADE"), nullable=False, index=True
    )
    defect_code: Mapped[str] = mapped_column(String(40), nullable=False, index=True)
    severity: Mapped[str] = mapped_column(String(16), default="minor", nullable=False)
    quantity: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    corrective_action: Mapped[str | None] = mapped_column(String(255), nullable=True)

    inspection_lot: Mapped[QualityInspectionLot] = relationship(back_populates="defects")


class SupplierComplianceDoc(Base, TimestampMixin, AuditUserMixin):
    """Supplier onboarding and regulatory compliance document record."""

    __tablename__ = "supplier_compliance_docs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    supplier_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("suppliers.id", ondelete="CASCADE"), nullable=False, index=True
    )
    doc_type: Mapped[str] = mapped_column(String(40), nullable=False, index=True)
    document_number: Mapped[str] = mapped_column(String(64), nullable=False)
    issued_date: Mapped[date] = mapped_column(Date, nullable=False)
    expiry_date: Mapped[date | None] = mapped_column(Date, nullable=True, index=True)
    status: Mapped[str] = mapped_column(String(24), default="pending", nullable=False, index=True)
    verified_by: Mapped[str | None] = mapped_column(String(100), nullable=True)
    verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)


class SupplierRebateAgreement(Base, TimestampMixin, AuditUserMixin):
    """Volume-based supplier rebate agreement and accrual tracker."""

    __tablename__ = "supplier_rebate_agreements"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    agreement_code: Mapped[str] = mapped_column(String(48), unique=True, nullable=False, index=True)
    supplier_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("suppliers.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    tier_threshold_amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    rebate_pct: Mapped[Decimal] = mapped_column(Numeric(5, 2), nullable=False)
    period_start: Mapped[date] = mapped_column(Date, nullable=False)
    period_end: Mapped[date] = mapped_column(Date, nullable=False)
    accrued_spend: Mapped[Decimal] = mapped_column(Numeric(14, 2), default=Decimal("0.00"), nullable=False)
    rebate_earned: Mapped[Decimal] = mapped_column(Numeric(14, 2), default=Decimal("0.00"), nullable=False)
    status: Mapped[str] = mapped_column(String(24), default="active", nullable=False, index=True)
    settled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
