"""Pydantic schemas for Quality Control, Supplier Compliance, and Rebate Settlement."""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class QualityDefectCreate(BaseModel):
    """Schema to record a defect inside an inspection lot."""

    defect_code: str = Field(min_length=2, max_length=40)
    severity: Literal["minor", "major", "critical"] = "minor"
    quantity: int = Field(ge=1)
    description: str | None = None
    corrective_action: str | None = Field(default=None, max_length=255)


class QualityDefectResponse(BaseModel):
    """Response schema for a recorded quality defect."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    inspection_lot_id: int
    defect_code: str
    severity: str
    quantity: int
    description: str | None
    corrective_action: str | None


class InspectionLotCreate(BaseModel):
    """Schema to open a quality inspection lot."""

    purchase_order_id: int | None = None
    product_id: int
    warehouse_id: int
    supplier_id: int | None = None
    sample_size: int = Field(ge=1)
    inspector_name: str | None = Field(default=None, max_length=100)
    notes: str | None = None


class InspectionResultSubmit(BaseModel):
    """Schema to submit inspection counts and optional defects."""

    inspected_qty: int = Field(ge=1)
    passed_qty: int = Field(ge=0)
    failed_qty: int = Field(ge=0)
    quarantined_qty: int = Field(default=0, ge=0)
    inspector_name: str | None = Field(default=None, max_length=100)
    notes: str | None = None
    defects: list[QualityDefectCreate] = Field(default_factory=list)

    @model_validator(mode="after")
    def validate_counts(self) -> InspectionResultSubmit:
        """Ensure passed + failed + quarantined equals inspected quantity."""
        total = self.passed_qty + self.failed_qty + self.quarantined_qty
        if total != self.inspected_qty:
            raise ValueError("passed_qty + failed_qty + quarantined_qty must equal inspected_qty")
        return self


class InspectionLotResponse(BaseModel):
    """Response schema for a quality inspection lot."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    lot_number: str
    purchase_order_id: int | None
    product_id: int
    warehouse_id: int
    supplier_id: int | None
    sample_size: int
    inspected_qty: int
    passed_qty: int
    failed_qty: int
    quarantined_qty: int
    defect_rate_pct: Decimal
    disposition: str
    inspector_name: str | None
    inspected_at: datetime | None
    notes: str | None
    defects: list[QualityDefectResponse] = Field(default_factory=list)


class SupplierQualityScorecard(BaseModel):
    """Aggregated quality metrics for a supplier."""

    supplier_id: int
    total_lots: int
    released_lots: int
    quarantined_lots: int
    rejected_lots: int
    total_inspected_units: int
    total_failed_units: int
    lot_acceptance_rate_pct: float
    overall_defect_rate_pct: float
    defect_ppm: int
    critical_defects: int
    major_defects: int
    minor_defects: int
    quality_grade: str


class ComplianceDocCreate(BaseModel):
    """Schema to register a supplier compliance document."""

    supplier_id: int
    doc_type: Literal["iso_9001", "tax_cert", "insurance", "nda", "safety_audit"]
    document_number: str = Field(min_length=2, max_length=64)
    issued_date: date
    expiry_date: date | None = None
    notes: str | None = None


class ComplianceDocVerify(BaseModel):
    """Schema to verify or reject a supplier compliance document."""

    status: Literal["verified", "rejected"]
    verified_by: str = Field(min_length=2, max_length=100)
    notes: str | None = None


class ComplianceDocResponse(BaseModel):
    """Response schema for a supplier compliance document."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    supplier_id: int
    doc_type: str
    document_number: str
    issued_date: date
    expiry_date: date | None
    status: str
    verified_by: str | None
    verified_at: datetime | None
    notes: str | None


class SupplierOnboardingReadiness(BaseModel):
    """Onboarding compliance readiness report for a supplier."""

    supplier_id: int
    required_doc_types: list[str]
    verified_doc_types: list[str]
    missing_doc_types: list[str]
    expired_doc_types: list[str]
    readiness_score_pct: float
    is_approved_for_procurement: bool


class RebateAgreementCreate(BaseModel):
    """Schema to create a supplier volume rebate agreement."""

    supplier_id: int
    tier_threshold_amount: Decimal = Field(gt=0)
    rebate_pct: Decimal = Field(gt=0, le=50)
    period_start: date
    period_end: date
    notes: str | None = None

    @model_validator(mode="after")
    def validate_period(self) -> RebateAgreementCreate:
        """Ensure period_end is not earlier than period_start."""
        if self.period_end < self.period_start:
            raise ValueError("period_end must be on or after period_start")
        return self


class RebateAccrualInput(BaseModel):
    """Schema to accrue spend against a rebate agreement."""

    spend_amount: Decimal = Field(gt=0)


class RebateAgreementResponse(BaseModel):
    """Response schema for a supplier rebate agreement."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    agreement_code: str
    supplier_id: int
    tier_threshold_amount: Decimal
    rebate_pct: Decimal
    period_start: date
    period_end: date
    accrued_spend: Decimal
    rebate_earned: Decimal
    status: str
    settled_at: datetime | None
    notes: str | None
