import os
import uuid
from datetime import datetime
from typing import Optional
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field
from dotenv import load_dotenv

load_dotenv()

app = FastAPI(title="PO Processing — DDI ERP Integration")

# ---------------------------------------------------------------------------
# Pydantic models
# ---------------------------------------------------------------------------

class PurchaseOrder(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    vendor: str
    amount: float
    department: str
    description: str
    status: str = "pending"
    created_at: str = Field(default_factory=lambda: datetime.utcnow().isoformat())


class PurchaseOrderCreate(BaseModel):
    vendor: str
    amount: float
    department: str
    description: str


class ApprovalRule(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    name: str
    department: Optional[str] = None   # None = applies to all departments
    max_amount: float
    required_approver: str


class ApprovalRuleCreate(BaseModel):
    name: str
    department: Optional[str] = None
    max_amount: float
    required_approver: str


class ApprovalResult(BaseModel):
    po_id: str
    approved: bool
    reason: str
    triggered_rules: list[str]
    erp_sync_status: Optional[str] = None


# ---------------------------------------------------------------------------
# In-memory stores
# ---------------------------------------------------------------------------

purchase_orders: dict[str, PurchaseOrder] = {}
approval_rules: dict[str, ApprovalRule] = {}

# Seed a default rule
_default_rule = ApprovalRule(
    name="Standard Approval Threshold",
    max_amount=5000.0,
    required_approver="finance-manager@company.com",
)
approval_rules[_default_rule.id] = _default_rule


# ---------------------------------------------------------------------------
# Mock ERP connector
# ---------------------------------------------------------------------------

class ERPConnector:
    """Mock DDI ERP connector — replace methods with real API calls."""

    def __init__(self):
        self.api_url = os.getenv("ERP_API_URL", "https://erp.ddi.example.com/api")
        self.api_key = os.getenv("ERP_API_KEY", "mock-key")
        self._connected = False

    def connect(self) -> dict:
        """Establish connection to DDI ERP. Returns connection status."""
        self._connected = True
        return {
            "status": "connected",
            "erp_url": self.api_url,
            "session_id": str(uuid.uuid4()),
        }

    def sync_po(self, po: PurchaseOrder) -> dict:
        """Sync a PO to the ERP system. Returns ERP reference ID."""
        if not self._connected:
            self.connect()
        return {
            "erp_reference_id": f"ERP-{po.id[:8].upper()}",
            "synced_at": datetime.utcnow().isoformat(),
            "status": "synced",
        }

    def get_status(self, erp_reference_id: str) -> dict:
        """Get current status of a PO in the ERP system."""
        return {
            "erp_reference_id": erp_reference_id,
            "erp_status": "processing",
            "last_updated": datetime.utcnow().isoformat(),
        }


erp = ERPConnector()


# ---------------------------------------------------------------------------
# Purchase Order endpoints
# ---------------------------------------------------------------------------

@app.post("/purchase-orders", response_model=PurchaseOrder, status_code=201)
async def create_purchase_order(body: PurchaseOrderCreate):
    """Create a new purchase order."""
    po = PurchaseOrder(**body.model_dump())
    purchase_orders[po.id] = po
    return po


@app.get("/purchase-orders", response_model=list[PurchaseOrder])
async def list_purchase_orders():
    """List all purchase orders."""
    return list(purchase_orders.values())


@app.get("/purchase-orders/{po_id}", response_model=PurchaseOrder)
async def get_purchase_order(po_id: str):
    """Get a single purchase order by ID."""
    po = purchase_orders.get(po_id)
    if not po:
        raise HTTPException(status_code=404, detail="Purchase order not found")
    return po


# ---------------------------------------------------------------------------
# Approval rules endpoints
# ---------------------------------------------------------------------------

@app.get("/rules", response_model=list[ApprovalRule])
async def list_rules():
    """List all approval rules."""
    return list(approval_rules.values())


@app.post("/rules", response_model=ApprovalRule, status_code=201)
async def create_rule(body: ApprovalRuleCreate):
    """Create a new approval rule."""
    rule = ApprovalRule(**body.model_dump())
    approval_rules[rule.id] = rule
    return rule


# ---------------------------------------------------------------------------
# Rules engine + approval endpoint
# ---------------------------------------------------------------------------

@app.post("/purchase-orders/{po_id}/approve", response_model=ApprovalResult)
async def approve_purchase_order(po_id: str):
    """
    Run the rules engine against the specified PO.
    Returns an approval decision based on all active rules.
    """
    po = purchase_orders.get(po_id)
    if not po:
        raise HTTPException(status_code=404, detail="Purchase order not found")

    triggered_rules: list[str] = []
    blocking_rules: list[str] = []

    for rule in approval_rules.values():
        # Check if rule applies to this department
        if rule.department and rule.department.lower() != po.department.lower():
            continue

        triggered_rules.append(rule.name)

        if po.amount > rule.max_amount:
            blocking_rules.append(
                f"Rule '{rule.name}' requires approval from {rule.required_approver} "
                f"(PO amount ${po.amount:.2f} exceeds threshold ${rule.max_amount:.2f})"
            )

    approved = len(blocking_rules) == 0
    po.status = "approved" if approved else "pending_approval"

    erp_sync = None
    if approved:
        sync_result = erp.sync_po(po)
        erp_sync = sync_result["status"]

    return ApprovalResult(
        po_id=po_id,
        approved=approved,
        reason="; ".join(blocking_rules) if blocking_rules else "All rules passed",
        triggered_rules=triggered_rules,
        erp_sync_status=erp_sync,
    )


@app.get("/health")
async def health():
    return {"status": "ok"}
