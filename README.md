# neo-claw-poc-po-processing-ddi-erp

FastAPI backend for AI-powered purchase order ingestion, approval rules engine, and DDI ERP sync.

## Features

- **AI ingestion** — POST `/purchase-orders/ingest` accepts raw PDF/email text; GPT-4o extracts vendor/amount/department/description and auto-creates the PO
- **SQLite persistence** — all POs and rules survive restarts (SQLAlchemy ORM)
- **Audit log** — every approval decision writes timestamp, po_id, decision, triggered rules, confidence score
- **Rules engine** — amount thresholds with optional department filters
- **ERP sync** — graceful failure handling; sets `erp_sync_status=failed` with reason, never 500s
- **API key auth** — `x-api-key` header required on all non-health endpoints
- **Pagination** — `offset` + `limit` on `GET /purchase-orders`

## Structure

```
src/
├── main.py
├── routes/
│   ├── purchase_orders.py   # CRUD + /ingest + /approve
│   └── rules.py
├── models/
│   ├── purchase_order.py    # SQLAlchemy + Pydantic schemas
│   └── rule.py
├── services/
│   ├── ai_ingestion.py      # GPT-4o document extraction
│   ├── rules_engine.py      # Approval evaluation logic
│   └── erp_connector.py     # ERP HTTP integration
├── db/database.py
└── utils/auth.py
tests/
└── test_rules_engine.py
```

## Setup

```bash
cp .env.example .env
pip install -r requirements.txt
cd src && uvicorn main:app --reload
```

## Tests

```bash
pytest tests/
```

## Endpoints

| Method | Path | Auth | Description |
|--------|------|------|-------------|
| POST | `/purchase-orders/ingest` | yes | AI extract PO from raw text |
| POST | `/purchase-orders` | yes | Create PO manually |
| GET | `/purchase-orders` | yes | List POs (offset/limit) |
| GET | `/purchase-orders/{id}` | yes | Get single PO |
| POST | `/purchase-orders/{id}/approve` | yes | Run rules engine + ERP sync |
| GET | `/rules` | yes | List active rules |
| POST | `/rules` | yes | Create rule |
| DELETE | `/rules/{id}` | yes | Deactivate rule |
| GET | `/health` | no | Health check |

## Environment Variables

| Variable | Description |
|---|---|
| `OPENAI_API_KEY` | OpenAI API key for GPT-4o ingestion |
| `API_KEY` | API key for `x-api-key` header auth |
| `ERP_API_URL` | DDI ERP base URL |
| `ERP_API_KEY` | DDI ERP API key |
| `DATABASE_URL` | SQLAlchemy DB URL (default: `sqlite:///./po_processing.db`) |
