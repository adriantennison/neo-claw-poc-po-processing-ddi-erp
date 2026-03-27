"""API integration tests for PO Processing DDI ERP.
Uses FastAPI TestClient with an in-memory SQLite database.
"""
import sys
import os
import json
from unittest.mock import patch, MagicMock

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "../src"))

os.environ.setdefault("DATABASE_URL", "sqlite:///:memory:")
os.environ.setdefault("API_KEY", "test-key")
os.environ.setdefault("ERP_API_URL", "")  # demo mode — no real ERP calls

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from db.database import Base, get_db
from main import app

# In-memory test database
TEST_DB_URL = "sqlite:///:memory:"
test_engine = create_engine(TEST_DB_URL, connect_args={"check_same_thread": False})
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=test_engine)


def override_get_db():
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()


Base.metadata.create_all(bind=test_engine)
app.dependency_overrides[get_db] = override_get_db

client = TestClient(app)
HEADERS = {"x-api-key": "test-key"}


def test_health():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_create_po():
    response = client.post(
        "/purchase-orders",
        json={"vendor": "Acme Corp", "amount": 1500.0, "department": "Engineering"},
        headers=HEADERS,
    )
    assert response.status_code == 200
    data = response.json()
    assert data["vendor"] == "Acme Corp"
    assert data["amount"] == 1500.0
    assert data["status"] == "pending"


def test_list_pos():
    response = client.get("/purchase-orders", headers=HEADERS)
    assert response.status_code == 200
    assert isinstance(response.json(), list)


def test_get_po():
    create_resp = client.post(
        "/purchase-orders",
        json={"vendor": "GetVendor", "amount": 200.0, "department": "HR"},
        headers=HEADERS,
    )
    po_id = create_resp.json()["id"]
    response = client.get(f"/purchase-orders/{po_id}", headers=HEADERS)
    assert response.status_code == 200
    assert response.json()["id"] == po_id


def test_get_po_not_found():
    response = client.get("/purchase-orders/99999", headers=HEADERS)
    assert response.status_code == 404


def test_approve_po_no_rules():
    """With no rules, every PO should auto-approve."""
    create_resp = client.post(
        "/purchase-orders",
        json={"vendor": "ApproveVendor", "amount": 5000.0, "department": "Finance"},
        headers=HEADERS,
    )
    po_id = create_resp.json()["id"]
    response = client.post(f"/purchase-orders/{po_id}/approve", headers=HEADERS)
    assert response.status_code == 200
    data = response.json()
    assert data["decision"] == "approved"
    assert data["triggered_rules"] == []


def test_reject_po():
    """Reject endpoint must set status to rejected and write audit trail."""
    create_resp = client.post(
        "/purchase-orders",
        json={"vendor": "RejectVendor", "amount": 100.0, "department": "Legal"},
        headers=HEADERS,
    )
    po_id = create_resp.json()["id"]
    response = client.post(
        f"/purchase-orders/{po_id}/reject",
        json={"reason": "Budget frozen for Q2"},
        headers=HEADERS,
    )
    assert response.status_code == 200
    data = response.json()
    assert data["decision"] == "rejected"
    assert data["reason"] == "Budget frozen for Q2"
    # Verify status persisted
    get_resp = client.get(f"/purchase-orders/{po_id}", headers=HEADERS)
    assert get_resp.json()["status"] == "rejected"


def test_reject_already_approved_po_returns_409():
    """Cannot reject an already-approved PO."""
    create_resp = client.post(
        "/purchase-orders",
        json={"vendor": "ConflictVendor", "amount": 50.0, "department": "IT"},
        headers=HEADERS,
    )
    po_id = create_resp.json()["id"]
    client.post(f"/purchase-orders/{po_id}/approve", headers=HEADERS)
    response = client.post(
        f"/purchase-orders/{po_id}/reject",
        json={"reason": "Late rejection attempt"},
        headers=HEADERS,
    )
    assert response.status_code == 409


def test_ingest_po_deterministic_fallback():
    """With no OPENAI_API_KEY, ingestion should use deterministic fallback."""
    with patch.dict(os.environ, {"OPENAI_API_KEY": ""}):
        response = client.post(
            "/purchase-orders/ingest",
            json={"text": "Vendor: Tech Supplies Ltd\nAmount: $3500\nDepartment: IT\nOffice supplies order"},
            headers=HEADERS,
        )
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "pending"
    assert data["amount"] == 3500.0


def test_approve_po_erp_failure_does_not_500():
    """ERP sync failure must be caught gracefully — never 500."""
    create_resp = client.post(
        "/purchase-orders",
        json={"vendor": "ERPFailVendor", "amount": 1.0, "department": "Ops"},
        headers=HEADERS,
    )
    po_id = create_resp.json()["id"]

    from services import erp_connector as erp_module
    with patch.object(erp_module.erp_connector, "_is_demo_mode", return_value=False), \
         patch.object(erp_module.erp_connector, "sync_po", side_effect=Exception("ERP down")):
        response = client.post(f"/purchase-orders/{po_id}/approve", headers=HEADERS)

    assert response.status_code == 200
    data = response.json()
    assert data["erp_sync_status"] == "failed"


def test_unauthorized_request_rejected():
    response = client.get("/purchase-orders")  # no API key
    assert response.status_code in (401, 403)
