import json
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from db.database import get_db
from models.purchase_order import (
    PurchaseOrderCreate,
    PurchaseOrderRead,
    PurchaseOrderDB,
    AuditLogDB,
    IngestRequest,
    RejectRequest,
)
from services.rules_engine import evaluate_rules
from services.erp_connector import erp_connector
from services.ai_ingestion import extract_po_from_text
from models.rule import ApprovalRuleDB
from utils.auth import require_api_key
from utils.logger import get_logger

logger = get_logger(__name__)
router = APIRouter(prefix="/purchase-orders", dependencies=[Depends(require_api_key)])


@router.post("/ingest", response_model=PurchaseOrderRead)
def ingest_po(payload: IngestRequest, db: Session = Depends(get_db)):
    """Accept raw PDF/email text, use GPT-4o to extract PO fields, create PO automatically.
    Falls back to deterministic extraction if OpenAI is unavailable."""
    try:
        extracted = extract_po_from_text(payload.text)
    except Exception as e:
        logger.error(f"AI ingestion failed: {e}")
        raise HTTPException(status_code=422, detail=f"AI ingestion failed: {e}")

    po = PurchaseOrderDB(
        vendor=extracted.get("vendor") or "Unknown",
        amount=float(extracted.get("amount") or 0),
        department=extracted.get("department") or "Unknown",
        description=extracted.get("description"),
    )
    db.add(po)
    db.commit()
    db.refresh(po)
    logger.info(f"PO created via ingestion: id={po.id}, vendor={po.vendor}, amount={po.amount}")
    return po


@router.post("", response_model=PurchaseOrderRead)
def create_po(payload: PurchaseOrderCreate, db: Session = Depends(get_db)):
    po = PurchaseOrderDB(**payload.model_dump())
    db.add(po)
    db.commit()
    db.refresh(po)
    logger.info(f"PO created: id={po.id}, vendor={po.vendor}, amount={po.amount}")
    return po


@router.get("", response_model=list[PurchaseOrderRead])
def list_pos(offset: int = 0, limit: int = 20, db: Session = Depends(get_db)):
    return db.query(PurchaseOrderDB).offset(offset).limit(limit).all()


@router.get("/{po_id}", response_model=PurchaseOrderRead)
def get_po(po_id: int, db: Session = Depends(get_db)):
    po = db.query(PurchaseOrderDB).filter(PurchaseOrderDB.id == po_id).first()
    if not po:
        raise HTTPException(status_code=404, detail="PO not found")
    return po


@router.post("/{po_id}/approve")
def approve_po(po_id: int, db: Session = Depends(get_db)):
    po = db.query(PurchaseOrderDB).filter(PurchaseOrderDB.id == po_id).first()
    if not po:
        raise HTTPException(status_code=404, detail="PO not found")

    rules = db.query(ApprovalRuleDB).all()
    result = evaluate_rules(po.amount, po.department, rules)

    po.status = "approved" if result["approved"] else "blocked"

    # Write to audit log
    audit = AuditLogDB(
        po_id=po.id,
        decision=po.status,
        triggered_rules=json.dumps(result["triggered_rules"]),
        confidence_score=result["confidence_score"],
    )
    db.add(audit)

    if result["approved"]:
        try:
            erp_connector.sync_po(po.id, po.vendor, po.amount, po.department)
            po.erp_sync_status = "synced"
        except Exception as e:
            po.erp_sync_status = "failed"
            po.erp_sync_error = str(e)
            logger.error(f"ERP sync failed for PO {po_id}: {e}")

    db.commit()
    logger.info(f"PO {po_id} decision: {po.status}, triggered={result['triggered_rules']}")
    return {
        "po_id": po.id,
        "decision": po.status,
        "triggered_rules": result["triggered_rules"],
        "confidence_score": result["confidence_score"],
        "erp_sync_status": po.erp_sync_status,
    }


@router.post("/{po_id}/reject")
def reject_po(po_id: int, payload: RejectRequest, db: Session = Depends(get_db)):
    """Manually reject a PO with an explicit reason. Writes to audit trail."""
    po = db.query(PurchaseOrderDB).filter(PurchaseOrderDB.id == po_id).first()
    if not po:
        raise HTTPException(status_code=404, detail="PO not found")

    if po.status in ("approved", "rejected"):
        raise HTTPException(
            status_code=409,
            detail=f"PO is already in terminal state: {po.status}",
        )

    po.status = "rejected"

    audit = AuditLogDB(
        po_id=po.id,
        decision="rejected",
        triggered_rules=json.dumps(["manual_rejection"]),
        confidence_score=0.0,
        reason=payload.reason,
    )
    db.add(audit)
    db.commit()
    logger.info(f"PO {po_id} manually rejected: reason={payload.reason}")
    return {
        "po_id": po.id,
        "decision": "rejected",
        "reason": payload.reason,
    }
