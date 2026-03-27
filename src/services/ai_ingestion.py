import os
import json
from openai import OpenAI
from utils.logger import get_logger

logger = get_logger(__name__)

_client: OpenAI | None = None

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


def _get_client() -> OpenAI:
    global _client
    if _client is None:
        _client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))
    return _client


def extract_po_from_text(text: str) -> dict:
    """Use GPT-4o to extract PO fields from raw document text."""
    client = _get_client()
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
