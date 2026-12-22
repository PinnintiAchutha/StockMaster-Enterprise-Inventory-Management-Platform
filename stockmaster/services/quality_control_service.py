"""Quality Control, Supplier Compliance Onboarding, and Rebate Settlement services."""

from __future__ import annotations

import uuid
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from stockmaster.core.exceptions import BusinessRuleError, NotFoundError
from stockmaster.models.partner import Supplier
from stockmaster.models.product import Product
from stockmaster.models.quality_control import (
    QualityDefectRecord,
    QualityInspectionLot,
    SupplierComplianceDoc,
    SupplierRebateAgreement,
)
from stockmaster.models.warehouse import Warehouse
from stockmaster.schemas.quality_control import (
    ComplianceDocCreate,
    ComplianceDocVerify,
    InspectionLotCreate,
    InspectionResultSubmit,
    RebateAgreementCreate,
    SupplierOnboardingReadiness,
    SupplierQualityScorecard,
)


class QualityControlService:
    """Manage incoming QC inspection lots, defect logging, and supplier quality scorecards."""

    def __init__(self, db: Session) -> None:
        self.db = db

    def create_lot(self, payload: InspectionLotCreate) -> QualityInspectionLot:
        """Open a new quality inspection lot."""
        if not self.db.get(Product, payload.product_id):
            raise NotFoundError("Product not found")
        if not self.db.get(Warehouse, payload.warehouse_id):
            raise NotFoundError("Warehouse not found")
        if payload.supplier_id and not self.db.get(Supplier, payload.supplier_id):
            raise NotFoundError("Supplier not found")

        lot = QualityInspectionLot(
            lot_number=f"QC-{uuid.uuid4().hex[:10].upper()}",
            purchase_order_id=payload.purchase_order_id,
            product_id=payload.product_id,
            warehouse_id=payload.warehouse_id,
            supplier_id=payload.supplier_id,
            sample_size=payload.sample_size,
            inspector_name=payload.inspector_name,
            notes=payload.notes,
        )
        self.db.add(lot)
        self.db.flush()
        return lot

    def submit_inspection(self, lot_id: int, payload: InspectionResultSubmit) -> QualityInspectionLot:
        """Record inspection results, defects, and determine automatic AQL disposition."""
        lot = self.db.get(QualityInspectionLot, lot_id)
        if not lot:
            raise NotFoundError("Inspection lot not found")
        if lot.disposition != "pending":
            raise BusinessRuleError("Inspection lot has already been evaluated")

        lot.inspected_qty = payload.inspected_qty
        lot.passed_qty = payload.passed_qty
        lot.failed_qty = payload.failed_qty
        lot.quarantined_qty = payload.quarantined_qty
        if payload.inspector_name:
            lot.inspector_name = payload.inspector_name
        if payload.notes:
            lot.notes = payload.notes
        lot.inspected_at = datetime.now(UTC)

        defect_rate = (Decimal(payload.failed_qty) / Decimal(payload.inspected_qty)) * Decimal("100")
        lot.defect_rate_pct = defect_rate.quantize(Decimal("0.01"))

        has_critical = any(d.severity == "critical" for d in payload.defects)
        for defect_in in payload.defects:
            self.db.add(
                QualityDefectRecord(
                    inspection_lot_id=lot.id,
                    defect_code=defect_in.defect_code,
                    severity=defect_in.severity,
                    quantity=defect_in.quantity,
                    description=defect_in.description,
                    corrective_action=defect_in.corrective_action,
                )
            )

        if has_critical or defect_rate > Decimal("10.00"):
            lot.disposition = "rejected"
        elif payload.quarantined_qty > 0 or defect_rate > Decimal("2.50"):
            lot.disposition = "quarantined"
        else:
            lot.disposition = "released"

        self.db.flush()
        self.db.refresh(lot)
        return lot

    def override_disposition(self, lot_id: int, disposition: str, notes: str | None = None) -> QualityInspectionLot:
        """Manually override lot disposition (e.g., release after rework)."""
        valid = {"released", "quarantined", "rejected", "rework"}
        if disposition not in valid:
            raise BusinessRuleError(f"Invalid disposition '{disposition}'")
        lot = self.db.get(QualityInspectionLot, lot_id)
        if not lot:
            raise NotFoundError("Inspection lot not found")
        lot.disposition = disposition
        if notes:
            lot.notes = notes
        self.db.flush()
        return lot

    def supplier_quality_scorecard(self, supplier_id: int) -> SupplierQualityScorecard:
        """Compute quality KPIs and defect PPM for a supplier."""
        if not self.db.get(Supplier, supplier_id):
            raise NotFoundError("Supplier not found")

        lots = list(
            self.db.scalars(
                select(QualityInspectionLot).where(QualityInspectionLot.supplier_id == supplier_id)
            ).all()
        )
        total_lots = len(lots)
        released = sum(1 for lot in lots if lot.disposition == "released")
        quarantined = sum(1 for lot in lots if lot.disposition == "quarantined")
        rejected = sum(1 for lot in lots if lot.disposition == "rejected")
        inspected_units = sum(lot.inspected_qty for lot in lots)
        failed_units = sum(lot.failed_qty for lot in lots)

        critical_cnt = 0
        major_cnt = 0
        minor_cnt = 0
        for lot in lots:
            for d in lot.defects:
                if d.severity == "critical":
                    critical_cnt += d.quantity
                elif d.severity == "major":
                    major_cnt += d.quantity
                else:
                    minor_cnt += d.quantity

        acceptance_rate = round((released / total_lots) * 100.0, 2) if total_lots else 100.0
        defect_rate = round((failed_units / inspected_units) * 100.0, 2) if inspected_units else 0.0
        defect_ppm = int(round((failed_units / inspected_units) * 1_000_000)) if inspected_units else 0

        if total_lots == 0 or (acceptance_rate >= 95.0 and critical_cnt == 0):
            grade = "A"
        elif acceptance_rate >= 85.0 and critical_cnt == 0:
            grade = "B"
        elif acceptance_rate >= 70.0:
            grade = "C"
        else:
            grade = "D"

        return SupplierQualityScorecard(
            supplier_id=supplier_id,
            total_lots=total_lots,
            released_lots=released,
            quarantined_lots=quarantined,
            rejected_lots=rejected,
            total_inspected_units=inspected_units,
            total_failed_units=failed_units,
            lot_acceptance_rate_pct=acceptance_rate,
            overall_defect_rate_pct=defect_rate,
            defect_ppm=defect_ppm,
            critical_defects=critical_cnt,
            major_defects=major_cnt,
            minor_defects=minor_cnt,
            quality_grade=grade,
        )


class SupplierComplianceService:
    """Manage supplier onboarding documents, verification, and expiry monitoring."""

    REQUIRED_DOC_TYPES = ("tax_cert", "insurance", "nda")

    def __init__(self, db: Session) -> None:
        self.db = db

    def register_document(self, payload: ComplianceDocCreate) -> SupplierComplianceDoc:
        """Register a compliance document for a supplier."""
        if not self.db.get(Supplier, payload.supplier_id):
            raise NotFoundError("Supplier not found")
        doc = SupplierComplianceDoc(
            supplier_id=payload.supplier_id,
            doc_type=payload.doc_type,
            document_number=payload.document_number,
            issued_date=payload.issued_date,
            expiry_date=payload.expiry_date,
            notes=payload.notes,
        )
        self.db.add(doc)
        self.db.flush()
        return doc

    def verify_document(self, doc_id: int, payload: ComplianceDocVerify) -> SupplierComplianceDoc:
        """Verify or reject a supplier compliance document."""
        doc = self.db.get(SupplierComplianceDoc, doc_id)
        if not doc:
            raise NotFoundError("Compliance document not found")
        doc.status = payload.status
        doc.verified_by = payload.verified_by
        doc.verified_at = datetime.now(UTC)
        if payload.notes:
            doc.notes = payload.notes
        self.db.flush()
        return doc

    def list_expiring_documents(self, within_days: int = 30) -> list[SupplierComplianceDoc]:
        """Return verified compliance documents expiring within N days."""
        today = date.today()
        cutoff = today + timedelta(days=within_days)
        return list(
            self.db.scalars(
                select(SupplierComplianceDoc)
                .where(
                    SupplierComplianceDoc.status == "verified",
                    SupplierComplianceDoc.expiry_date.is_not(None),
                    SupplierComplianceDoc.expiry_date <= cutoff,
                )
                .order_by(SupplierComplianceDoc.expiry_date.asc())
            ).all()
        )

    def onboarding_readiness(self, supplier_id: int) -> SupplierOnboardingReadiness:
        """Evaluate supplier onboarding readiness against mandatory compliance documents."""
        if not self.db.get(Supplier, supplier_id):
            raise NotFoundError("Supplier not found")

        docs = list(
            self.db.scalars(
                select(SupplierComplianceDoc).where(SupplierComplianceDoc.supplier_id == supplier_id)
            ).all()
        )
        today = date.today()
        verified_types: set[str] = set()
        expired_types: set[str] = set()

        for doc in docs:
            is_expired = doc.expiry_date is not None and doc.expiry_date < today
            if is_expired:
                expired_types.add(doc.doc_type)
            elif doc.status == "verified":
                verified_types.add(doc.doc_type)

        required = list(self.REQUIRED_DOC_TYPES)
        missing = [dt for dt in required if dt not in verified_types]
        score = round((len([dt for dt in required if dt in verified_types]) / len(required)) * 100.0, 2)

        return SupplierOnboardingReadiness(
            supplier_id=supplier_id,
            required_doc_types=required,
            verified_doc_types=sorted(verified_types),
            missing_doc_types=missing,
            expired_doc_types=sorted(expired_types),
            readiness_score_pct=score,
            is_approved_for_procurement=len(missing) == 0 and len(expired_types) == 0,
        )


class RebateSettlementService:
    """Manage tiered supplier volume rebate agreements, accruals, and settlements."""

    def __init__(self, db: Session) -> None:
        self.db = db

    def create_agreement(self, payload: RebateAgreementCreate) -> SupplierRebateAgreement:
        """Create a new supplier rebate agreement."""
        if not self.db.get(Supplier, payload.supplier_id):
            raise NotFoundError("Supplier not found")

        agreement = SupplierRebateAgreement(
            agreement_code=f"RBT-{uuid.uuid4().hex[:8].upper()}",
            supplier_id=payload.supplier_id,
            tier_threshold_amount=payload.tier_threshold_amount,
            rebate_pct=payload.rebate_pct,
            period_start=payload.period_start,
            period_end=payload.period_end,
            notes=payload.notes,
        )
        self.db.add(agreement)
        self.db.flush()
        return agreement

    def accrue_spend(self, agreement_id: int, spend_amount: Decimal) -> SupplierRebateAgreement:
        """Add qualifying purchase spend and recalculate earned rebate if threshold is met."""
        agreement = self.db.get(SupplierRebateAgreement, agreement_id)
        if not agreement:
            raise NotFoundError("Rebate agreement not found")
        if agreement.status != "active":
            raise BusinessRuleError("Cannot accrue spend on a non-active rebate agreement")

        agreement.accrued_spend = (agreement.accrued_spend + spend_amount).quantize(Decimal("0.01"))
        if agreement.accrued_spend >= agreement.tier_threshold_amount:
            agreement.rebate_earned = (
                agreement.accrued_spend * (agreement.rebate_pct / Decimal("100"))
            ).quantize(Decimal("0.01"))
        self.db.flush()
        return agreement

    def settle_agreement(self, agreement_id: int) -> SupplierRebateAgreement:
        """Mark a rebate agreement as settled."""
        agreement = self.db.get(SupplierRebateAgreement, agreement_id)
        if not agreement:
            raise NotFoundError("Rebate agreement not found")
        if agreement.status == "settled":
            raise BusinessRuleError("Rebate agreement is already settled")

        agreement.status = "settled"
        agreement.settled_at = datetime.now(UTC)
        self.db.flush()
        return agreement
