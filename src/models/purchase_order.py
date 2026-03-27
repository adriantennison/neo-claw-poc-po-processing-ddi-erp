from datetime import datetime, timezone
from typing import Optional
from sqlalchemy import Column, Integer, String, Float, DateTime, Text
from pydantic import BaseModel
from db.database import Base


class PurchaseOrderDB(Base):
    __tablename__ = "purchase_orders"

    id = Column(Integer, primary_key=True, index=True)
    vendor = Column(String, nullable=False)
    amount = Column(Float, nullable=False)
    department = Column(String, nullable=False)
    description = Column(Text, nullable=True)
    status = Column(String, default="pending")
    erp_sync_status = Column(String, default="not_synced")
    erp_sync_error = Column(Text, nullable=True)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))


class AuditLogDB(Base):
    __tablename__ = "audit_log"

    id = Column(Integer, primary_key=True, index=True)
    po_id = Column(Integer, nullable=False)
    decision = Column(String, nullable=False)
    triggered_rules = Column(Text, nullable=True)
    confidence_score = Column(Float, nullable=True)
    reason = Column(Text, nullable=True)
    timestamp = Column(DateTime, default=lambda: datetime.now(timezone.utc))


# Pydantic schemas
class PurchaseOrderCreate(BaseModel):
    vendor: str
    amount: float
    department: str
    description: Optional[str] = None


class PurchaseOrderRead(BaseModel):
    id: int
    vendor: str
    amount: float
    department: str
    description: Optional[str]
    status: str
    erp_sync_status: str
    erp_sync_error: Optional[str]
    created_at: datetime

    model_config = {"from_attributes": True}


class IngestRequest(BaseModel):
    text: str


class RejectRequest(BaseModel):
    reason: str
