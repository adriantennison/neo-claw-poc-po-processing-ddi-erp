from typing import Optional
from sqlalchemy import Column, Integer, String, Float, Boolean
from pydantic import BaseModel
from db.database import Base


class ApprovalRuleDB(Base):
    __tablename__ = "approval_rules"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, nullable=False)
    department = Column(String, nullable=True)  # None = applies to all departments
    max_amount = Column(Float, nullable=False)
    require_approval = Column(Boolean, default=True)
    active = Column(Boolean, default=True)


# Pydantic schemas
class ApprovalRuleCreate(BaseModel):
    name: str
    department: Optional[str] = None
    max_amount: float
    require_approval: bool = True


class ApprovalRuleRead(BaseModel):
    id: int
    name: str
    department: Optional[str]
    max_amount: float
    require_approval: bool
    active: bool

    model_config = {"from_attributes": True}
