from fastapi import FastAPI
from dotenv import load_dotenv
from db.database import engine, Base
from routes.purchase_orders import router as po_router
from routes.rules import router as rules_router

load_dotenv()

# Create all tables on startup
Base.metadata.create_all(bind=engine)

app = FastAPI(title="PO Processing — DDI ERP Integration")
app.include_router(po_router)
app.include_router(rules_router)


@app.get("/health")
async def health():
    return {"status": "ok"}
