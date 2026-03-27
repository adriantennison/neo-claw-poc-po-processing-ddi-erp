import os
import json
from utils.logger import get_logger

logger = get_logger(__name__)

_client = None

INGESTION_PROMPT = """
You are a purchase order extraction AI. Given raw text (PDF or email content),
extract the following fields and return ONLY valid JSON with no extra text:
{
  "vendor": "<string>",
  "amount": <float>,
  "department": "<string>",
  "description": "<string>"
}
If a field cannot be determined, use null. Amount must be a number (no currency symbols).
"""


def _get_client():
    global _client
    if _client is None:
        try:
            from openai import OpenAI
            _client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))
        except Exception as e:
            logger.warning(f"OpenAI client init failed: {e}")
            _client = None
    return _client


def _deterministic_fallback(text: str) -> dict:
    """Best-effort regex/heuristic extraction when OpenAI is unavailable."""
    import re
    amount_match = re.search(r"[\$£€]?\s*([\d,]+\.?\d*)", text)
    amount = float(amount_match.group(1).replace(",", "")) if amount_match else None

    vendor = None
    for kw in ["Vendor:", "Supplier:", "From:", "Bill From:"]:
        m = re.search(rf"{kw}\s*(.+?)(?:\n|$)", text, re.IGNORECASE)
        if m:
            vendor = m.group(1).strip()
            break

    dept = None
    for kw in ["Department:", "Dept:", "Division:"]:
        m = re.search(rf"{kw}\s*(.+?)(?:\n|$)", text, re.IGNORECASE)
        if m:
            dept = m.group(1).strip()
            break

    logger.info(f"Deterministic fallback extraction: vendor={vendor}, amount={amount}, dept={dept}")
    return {
        "vendor": vendor or "Unknown",
        "amount": amount or 0.0,
        "department": dept or "Unknown",
        "description": text[:200] if text else None,
    }


def extract_po_from_text(text: str) -> dict:
    """Use GPT-4o to extract PO fields from raw document text.
    Falls back to deterministic extraction if OpenAI is unavailable."""
    api_key = os.getenv("OPENAI_API_KEY", "")
    if not api_key or api_key.startswith("sk-xxx"):
        logger.warning("OPENAI_API_KEY not configured — using deterministic fallback")
        return _deterministic_fallback(text)

    client = _get_client()
    if client is None:
        logger.warning("OpenAI client unavailable — using deterministic fallback")
        return _deterministic_fallback(text)

    try:
        logger.info("Calling GPT-4o for PO ingestion")
        completion = client.chat.completions.create(
            model="gpt-4o",
            messages=[
                {"role": "system", "content": INGESTION_PROMPT},
                {"role": "user", "content": text},
            ],
            max_tokens=300,
            temperature=0.1,
        )

        raw = completion.choices[0].message.content.strip()
        logger.info(f"GPT-4o raw extraction: {raw[:200]}")

        # Strip markdown code fences if present
        if raw.startswith("```"):
            parts = raw.split("```")
            raw = parts[1] if len(parts) > 1 else raw
            if raw.startswith("json"):
                raw = raw[4:]
            raw = raw.strip()

        data = json.loads(raw)
        logger.info(f"Extracted PO: vendor={data.get('vendor')}, amount={data.get('amount')}, dept={data.get('department')}")
        return data

    except Exception as e:
        logger.error(f"OpenAI extraction failed: {e} — falling back to deterministic")
        return _deterministic_fallback(text)
