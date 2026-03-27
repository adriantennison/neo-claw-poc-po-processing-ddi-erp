import os
import httpx
from utils.logger import get_logger

logger = get_logger(__name__)


class ERPConnector:
    def __init__(self):
        self.base_url = os.getenv("ERP_API_URL", "https://erp.ddi.example.com/api")
        self.api_key = os.getenv("ERP_API_KEY", "")

    def sync_po(self, po_id: int, vendor: str, amount: float, department: str) -> dict:
        """Sync approved PO to ERP. Raises on failure — caller must catch."""
        logger.info(f"Syncing PO {po_id} to ERP: vendor={vendor}, amount={amount}, dept={department}")
        with httpx.Client(timeout=10.0) as client:
            response = client.post(
                f"{self.base_url}/purchase-orders",
                json={
                    "po_id": po_id,
                    "vendor": vendor,
                    "amount": amount,
                    "department": department,
                },
                headers={"Authorization": f"Bearer {self.api_key}"},
            )
            response.raise_for_status()
        logger.info(f"ERP sync succeeded for PO {po_id}")
        return {"status": "synced"}


erp_connector = ERPConnector()
