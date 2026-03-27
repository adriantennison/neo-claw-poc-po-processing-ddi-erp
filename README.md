# poc-po-processing-ddi-erp

FastAPI backend for AI-powered purchase order ingestion, approval rules engine, and DDI ERP sync.

## Features

- **AI ingestion** — POST `/purchase-orders/ingest` accepts raw PDF/email text; GPT-4o extracts vendor/amount/department/description and auto-creates the PO. Falls back to deterministic regex extraction if `OPENAI_API_KEY` is not set.
- **SQLite persistence** — all POs and rules survive restarts (SQLAlchemy ORM). Supports PostgreSQL via `DATABASE_URL`.
- **Audit log** — every approve/reject decision writes timestamp, po_id, decision, triggered rules, confidence score, and optional rejection reason.
- **Rules engine** — amount thresholds with optional department filters
- **ERP sync** — graceful failure handling; sets `erp_sync_status=failed` with reason, never 500s. Runs in demo mode (no real HTTP) when `ERP_API_URL` is not configured.
- **API key auth** — `x-api-key` header required on all non-health endpoints
- **Pagination** — `offset` + `limit` on `GET /purchase-orders`

## Structure

```
src/
├── main.py
├── routes/
│   ├── purchase_orders.py   # CRUD + /ingest + /approve + /reject
│   └── rules.py
├── models/
│   ├── purchase_order.py    # SQLAlchemy + Pydantic schemas
│   └── rule.py
├── services/
│   ├── ai_ingestion.py      # GPT-4o extraction with deterministic fallback
│   ├── rules_engine.py      # Approval evaluation logic
│   └── erp_connector.py     # ERP HTTP integration (demo mode when unconfigured)
├── db/database.py
└── utils/auth.py
tests/
├── test_rules_engine.py     # Rules engine unit tests (10 cases)
└── test_api.py              # API integration tests (11 cases)
```

## Setup

```bash
cp .env.example .env
# Edit .env with your keys
pip install -r requirements.txt
cd src && uvicorn main:app --reload
```

## Docker

```bash
docker build -t poc-po-processing .
docker run -p 8000:8000 --env-file .env poc-po-processing
```

## Tests

```bash
pytest tests/
```

## Endpoints

| Method | Path | Auth | Description |
|--------|------|------|-------------|
| POST | `/purchase-orders/ingest` | yes | AI extract PO from raw text (with fallback) |
| POST | `/purchase-orders` | yes | Create PO manually |
| GET | `/purchase-orders` | yes | List POs (offset/limit) |
| GET | `/purchase-orders/{id}` | yes | Get single PO |
| POST | `/purchase-orders/{id}/approve` | yes | Run rules engine + ERP sync |
| POST | `/purchase-orders/{id}/reject` | yes | Manually reject PO with reason (writes audit trail) |
| GET | `/rules` | yes | List active rules |
| POST | `/rules` | yes | Create rule |
| DELETE | `/rules/{id}` | yes | Deactivate rule |
| GET | `/health` | no | Health check |

## Environment Variables

| Variable | Description | Demo mode if unset |
|---|---|---|
| `OPENAI_API_KEY` | OpenAI API key for GPT-4o ingestion | Uses deterministic regex fallback |
| `API_KEY` | API key for `x-api-key` header auth | Required |
| `ERP_API_URL` | DDI ERP base URL | ERP sync skipped (demo mode) |
| `ERP_API_KEY` | DDI ERP API key | n/a in demo mode |
| `DATABASE_URL` | SQLAlchemy DB URL | `sqlite:///./po_processing.db` |

## Integration Status

| System | Status | Notes |
|--------|--------|-------|
| OpenAI GPT-4o | Real HTTP when `OPENAI_API_KEY` set | Deterministic fallback if absent/unavailable |
| DDI ERP | Real HTTP when `ERP_API_URL` set | Demo mode (no requests) if absent |
| SQLite / PostgreSQL | Real persistence | Controlled by `DATABASE_URL` |
