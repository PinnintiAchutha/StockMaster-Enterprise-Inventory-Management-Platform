"""Quality Control, Supplier Compliance Onboarding, and Rebate Settlement API endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from stockmaster.api.deps import require_permission
from stockmaster.db.session import get_db
from stockmaster.models.quality_control import (
    QualityInspectionLot,
    SupplierComplianceDoc,
    SupplierRebateAgreement,
)
from stockmaster.models.user import User
from stockmaster.schemas.quality_control import (
    ComplianceDocCreate,
    ComplianceDocResponse,
    ComplianceDocVerify,
    InspectionLotCreate,
    InspectionLotResponse,
    InspectionResultSubmit,
    RebateAccrualInput,
    RebateAgreementCreate,
    RebateAgreementResponse,
    SupplierOnboardingReadiness,
    SupplierQualityScorecard,
)
from stockmaster.services.quality_control_service import (
    QualityControlService,
    RebateSettlementService,
    SupplierComplianceService,
)

router = APIRouter(prefix="/quality-control", tags=["Quality Control, Compliance & Rebates"])


@router.get("/lots", response_model=list[InspectionLotResponse])
def list_inspection_lots(
    disposition: str | None = Query(default=None),
    _actor: User = Depends(require_permission("inventory:read")),
    db: Session = Depends(get_db),
) -> list[InspectionLotResponse]:
    """List quality inspection lots with optional disposition filter."""
    stmt = select(QualityInspectionLot).order_by(QualityInspectionLot.id.desc())
    if disposition:
        stmt = stmt.where(QualityInspectionLot.disposition == disposition)
    return [InspectionLotResponse.model_validate(lot) for lot in db.scalars(stmt).all()]


@router.post("/lots", response_model=InspectionLotResponse, status_code=201)
def create_inspection_lot(
    payload: InspectionLotCreate,
    _actor: User = Depends(require_permission("inventory:write")),
    db: Session = Depends(get_db),
) -> InspectionLotResponse:
    """Create a quality inspection lot."""
    lot = QualityControlService(db).create_lot(payload)
    db.commit()
    return InspectionLotResponse.model_validate(lot)


@router.post("/lots/{lot_id}/submit", response_model=InspectionLotResponse)
def submit_inspection_results(
    lot_id: int,
    payload: InspectionResultSubmit,
    _actor: User = Depends(require_permission("inventory:write")),
    db: Session = Depends(get_db),
) -> InspectionLotResponse:
    """Submit inspection counts and defect records for a lot."""
    lot = QualityControlService(db).submit_inspection(lot_id, payload)
    db.commit()
    return InspectionLotResponse.model_validate(lot)


@router.get("/suppliers/{supplier_id}/scorecard", response_model=SupplierQualityScorecard)
def get_supplier_quality_scorecard(
    supplier_id: int,
    _actor: User = Depends(require_permission("suppliers:read")),
    db: Session = Depends(get_db),
) -> SupplierQualityScorecard:
    """Return aggregated quality scorecard and defect PPM for a supplier."""
    return QualityControlService(db).supplier_quality_scorecard(supplier_id)


@router.get("/compliance-docs", response_model=list[ComplianceDocResponse])
def list_compliance_docs(
    supplier_id: int | None = Query(default=None),
    _actor: User = Depends(require_permission("suppliers:read")),
    db: Session = Depends(get_db),
) -> list[ComplianceDocResponse]:
    """List supplier compliance documents."""
    stmt = select(SupplierComplianceDoc).order_by(SupplierComplianceDoc.id.desc())
    if supplier_id:
        stmt = stmt.where(SupplierComplianceDoc.supplier_id == supplier_id)
    return [ComplianceDocResponse.model_validate(doc) for doc in db.scalars(stmt).all()]


@router.post("/compliance-docs", response_model=ComplianceDocResponse, status_code=201)
def register_compliance_doc(
    payload: ComplianceDocCreate,
    _actor: User = Depends(require_permission("suppliers:write")),
    db: Session = Depends(get_db),
) -> ComplianceDocResponse:
    """Register a compliance document for a supplier."""
    doc = SupplierComplianceService(db).register_document(payload)
    db.commit()
    return ComplianceDocResponse.model_validate(doc)


@router.post("/compliance-docs/{doc_id}/verify", response_model=ComplianceDocResponse)
def verify_compliance_doc(
    doc_id: int,
    payload: ComplianceDocVerify,
    _actor: User = Depends(require_permission("suppliers:write")),
    db: Session = Depends(get_db),
) -> ComplianceDocResponse:
    """Verify or reject a supplier compliance document."""
    doc = SupplierComplianceService(db).verify_document(doc_id, payload)
    db.commit()
    return ComplianceDocResponse.model_validate(doc)


@router.get("/compliance-docs/expiring", response_model=list[ComplianceDocResponse])
def list_expiring_compliance_docs(
    within_days: int = Query(default=30, ge=1, le=365),
    _actor: User = Depends(require_permission("suppliers:read")),
    db: Session = Depends(get_db),
) -> list[ComplianceDocResponse]:
    """List verified compliance documents expiring within the specified days."""
    docs = SupplierComplianceService(db).list_expiring_documents(within_days=within_days)
    return [ComplianceDocResponse.model_validate(d) for d in docs]


@router.get("/suppliers/{supplier_id}/readiness", response_model=SupplierOnboardingReadiness)
def get_supplier_onboarding_readiness(
    supplier_id: int,
    _actor: User = Depends(require_permission("suppliers:read")),
    db: Session = Depends(get_db),
) -> SupplierOnboardingReadiness:
    """Return supplier onboarding compliance readiness."""
    return SupplierComplianceService(db).onboarding_readiness(supplier_id)


@router.get("/rebates", response_model=list[RebateAgreementResponse])
def list_rebate_agreements(
    supplier_id: int | None = Query(default=None),
    _actor: User = Depends(require_permission("purchases:read")),
    db: Session = Depends(get_db),
) -> list[RebateAgreementResponse]:
    """List supplier rebate agreements."""
    stmt = select(SupplierRebateAgreement).order_by(SupplierRebateAgreement.id.desc())
    if supplier_id:
        stmt = stmt.where(SupplierRebateAgreement.supplier_id == supplier_id)
    return [RebateAgreementResponse.model_validate(r) for r in db.scalars(stmt).all()]


@router.post("/rebates", response_model=RebateAgreementResponse, status_code=201)
def create_rebate_agreement(
    payload: RebateAgreementCreate,
    _actor: User = Depends(require_permission("purchases:write")),
    db: Session = Depends(get_db),
) -> RebateAgreementResponse:
    """Create a supplier rebate agreement."""
    agreement = RebateSettlementService(db).create_agreement(payload)
    db.commit()
    return RebateAgreementResponse.model_validate(agreement)


@router.post("/rebates/{agreement_id}/accrue", response_model=RebateAgreementResponse)
def accrue_rebate_spend(
    agreement_id: int,
    payload: RebateAccrualInput,
    _actor: User = Depends(require_permission("purchases:write")),
    db: Session = Depends(get_db),
) -> RebateAgreementResponse:
    """Accrue qualifying spend toward a supplier rebate agreement."""
    agreement = RebateSettlementService(db).accrue_spend(agreement_id, payload.spend_amount)
    db.commit()
    return RebateAgreementResponse.model_validate(agreement)


@router.post("/rebates/{agreement_id}/settle", response_model=RebateAgreementResponse)
def settle_rebate_agreement(
    agreement_id: int,
    _actor: User = Depends(require_permission("purchases:write")),
    db: Session = Depends(get_db),
) -> RebateAgreementResponse:
    """Settle a supplier rebate agreement."""
    agreement = RebateSettlementService(db).settle_agreement(agreement_id)
    db.commit()
    return RebateAgreementResponse.model_validate(agreement)
