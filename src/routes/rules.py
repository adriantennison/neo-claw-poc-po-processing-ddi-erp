from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from db.database import get_db
from models.rule import ApprovalRuleCreate, ApprovalRuleRead, ApprovalRuleDB
from utils.auth import require_api_key

router = APIRouter(prefix="/rules", dependencies=[Depends(require_api_key)])


@router.get("", response_model=list[ApprovalRuleRead])
def list_rules(db: Session = Depends(get_db)):
    return db.query(ApprovalRuleDB).filter(ApprovalRuleDB.active == True).all()


@router.post("", response_model=ApprovalRuleRead)
def create_rule(payload: ApprovalRuleCreate, db: Session = Depends(get_db)):
    rule = ApprovalRuleDB(**payload.model_dump())
    db.add(rule)
    db.commit()
    db.refresh(rule)
    return rule


@router.delete("/{rule_id}")
def delete_rule(rule_id: int, db: Session = Depends(get_db)):
    rule = db.query(ApprovalRuleDB).filter(ApprovalRuleDB.id == rule_id).first()
    if not rule:
        raise HTTPException(status_code=404, detail="Rule not found")
    rule.active = False
    db.commit()
    return {"deleted": rule_id}
