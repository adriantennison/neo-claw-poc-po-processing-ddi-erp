# PO Processing — DDI ERP Integration

A FastAPI backend that manages purchase orders, applies a configurable rules engine for approval decisions, and syncs approved POs to a DDI ERP system via a mock connector.

## What This Does

- **Purchase order CRUD** — create, list, and retrieve POs stored in an in-memory dict
- **Approval rules management** — define rules with department filters and amount thresholds
- **Rules engine** — evaluates a PO against all matching rules to produce an approval decision
- **ERP sync** — approved POs are passed to an `ERPConnector` class with `connect()`, `sync_po()`, and `get_status()` methods (mock implementation; replace with real DDI ERP API calls)

## Setup

```bash
cp .env.example .env
# Fill in ERP credentials if connecting to a real ERP
pip install -r requirements.txt
uvicorn main:app --reload --port 8000
```

API docs available at `http://localhost:8000/docs`

## Environment Variables

| Variable | Description |
|---|---|
| `ERP_API_URL` | Base URL of the DDI ERP API |
| `ERP_API_KEY` | API key for ERP authentication |

## Endpoints

| Method | Path | Description |
|---|---|---|
| `POST` | `/purchase-orders` | Create a new PO |
| `GET` | `/purchase-orders` | List all POs |
| `GET` | `/purchase-orders/{id}` | Get single PO |
| `GET` | `/rules` | List approval rules |
| `POST` | `/rules` | Create an approval rule |
| `POST` | `/purchase-orders/{id}/approve` | Run rules engine, return approval decision |
| `GET` | `/health` | Health check |

## Data Models

**PurchaseOrder**
- `vendor`, `amount`, `department`, `description`
- `status`: `pending` | `approved` | `pending_approval`

**ApprovalRule**
- `name`, `max_amount`, `required_approver`
- `department` (optional — if set, rule only applies to that department)

## Rules Engine Logic

1. Collect all rules that match the PO's department (or global rules with no department set)
2. For each matching rule, check if `po.amount > rule.max_amount`
3. If any rule blocks: `approved = false`, reason lists all blocking rules with escalation contacts
4. If all rules pass: `approved = true`, PO is synced to ERP via `ERPConnector.sync_po()`

## ERPConnector (Mock)

The `ERPConnector` class in `main.py` provides three methods:
- `connect()` — establishes session, returns connection metadata
- `sync_po(po)` — sends PO to ERP, returns ERP reference ID
- `get_status(erp_reference_id)` — queries ERP for current PO status

Replace the mock return values with real HTTP calls to the DDI ERP API.

## Tech Stack

- **FastAPI** — REST API framework
- **Pydantic v2** — data validation and serialization
- **Uvicorn** — ASGI server
