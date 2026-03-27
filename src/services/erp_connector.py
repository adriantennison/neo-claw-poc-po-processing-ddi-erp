import os
import httpx
from utils.logger import get_logger

logger = get_logger(__name__)

_DEMO_SENTINEL = "https://erp.ddi.example.com/api"


class ERPConnector:
    def __init__(self):
        self.base_url = os.getenv("ERP_API_URL", "")
        self.api_key = os.getenv("ERP_API_KEY", "")

    def _is_demo_mode(self) -> bool:
        """Return True if ERP_API_URL is not configured or is the example sentinel."""
        return not self.base_url or self.base_url == _DEMO_SENTINEL

    def sync_po(self, po_id: int, vendor: str, amount: float, department: str) -> dict:
        """Sync approved PO to ERP.
        In demo mode (no real ERP_API_URL configured) returns a simulated success
        without making real HTTP requests.
        Raises on real HTTP failure — caller must catch.
        """
        if self._is_demo_mode():
            logger.info(f"[DEMO] ERP sync skipped for PO {po_id} — no ERP_API_URL configured")
            return {"status": "demo", "message": "ERP sync skipped in demo mode"}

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
