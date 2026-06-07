"""Stage 2: Structured extraction via Gemini VLM."""
import json
import logging
from typing import Optional

from ..models import ExtractedReceipt, LineItem, OCRBlock
from ..clients.gemini import call_gemini

logger = logging.getLogger(__name__)


def extract_receipt(
    image_path: str,
    ocr_blocks: list[OCRBlock],
) -> ExtractedReceipt:
    """
    Extract structured receipt data using DeepSeek Vision VLM.
    
    The model receives:
    1. Receipt image
    2. OCR blocks (text + bounding boxes) as context
    3. JSON schema prompt requesting structured output
    
    Args:
        image_path: Path to receipt image
        ocr_blocks: List of OCRBlock from OCR stage
    
    Returns:
        ExtractedReceipt with fields populated by DeepSeek
    
    Raises:
        Exception: If DeepSeek call fails
    """
    logger.info(f"Extraction Stage: Sending to DeepSeek Vision (image={image_path})")
    
    # Build OCR context for Gemini
    ocr_context = _format_ocr_for_vision(ocr_blocks)
    
    # Build extraction prompt
    prompt = _build_extraction_prompt(ocr_context)
    
    try:
        response_text = call_gemini(image_path, prompt)
        extracted = _parse_vision_response(response_text)
        logger.info("Extraction Stage: Gemini returned valid JSON")
        return extracted
    except Exception as e:
        logger.error(f"Gemini extraction failed: {e}")
        # Return empty receipt on failure
        return ExtractedReceipt(
            merchant_name=None,
            date=None,
            total_ttc=None,
            total_ht=None,
            tva_amount=None,
            line_items=[],
            payment_method=None,
            currency="",
            language_detected="unknown",
            extraction_confidence="low",
        )


def _format_ocr_for_vision(ocr_blocks: list[OCRBlock]) -> str:
    """
    Format OCR blocks into human-readable text for Vision model context.
    
    Preserves reading order.
    """
    if not ocr_blocks:
        return "[No OCR blocks]"
    
    lines = []
    for block in ocr_blocks:
        text = block.get("text", "")
        lang = block.get("language", "?")
        conf = block.get("confidence", 0)
        lines.append(f"  - {text} [{lang}, confidence={conf:.2f}]")
    
    return "Extracted OCR blocks (in reading order):\n" + "\n".join(lines)


def _build_extraction_prompt(ocr_context: str) -> str:
    """Build the prompt for Gemini extraction."""
    return f"""
You are an expert receipt data extraction system. Extract the following fields from the receipt image.

{ocr_context}

Please extract and return a JSON object with these exact fields:
{{
    "merchant_name": "<string or null>",
    "date": "<ISO date string YYYY-MM-DD or null>",
    "total_ttc": <float or null>,
    "total_ht": <float or null>,
    "tva_amount": <float or null>,
    "line_items": [
        {{
            "description": "<string>",
            "quantity": <float or null>,
            "unit_price": <float or null>,
            "amount": <float or null>
        }}
    ],
    "payment_method": "<string or null>",
    "currency": "<3-letter code or empty>",
    "language_detected": "<'ar' | 'fr' | 'en' | 'mixed'>",
    "extraction_confidence": "<'high' | 'medium' | 'low'>"
}}

Rules:
- All monetary values are numbers (not strings)
- Dates should be ISO 8601 format (YYYY-MM-DD) or null if unclear
- Line items: extract each product row with quantity, unit price, and amount
- Language detection: inspect text content and Gemini's understanding
- Return ONLY the JSON object, no markdown, no explanation

Respond with valid JSON only.
"""


def _parse_vision_response(response_text: str) -> ExtractedReceipt:
    """
    Parse Vision model's JSON response into ExtractedReceipt.
    
    Handles JSON extraction and type coercion.
    """
    # Try to extract JSON from response
    try:
        # Strip markdown code blocks if present
        text = response_text.strip()
        if text.startswith("```"):
            text = text.split("```")[1]
            if text.startswith("json"):
                text = text[4:]
        text = text.strip()
        
        data = json.loads(text)
    except json.JSONDecodeError as e:
        logger.error(f"Failed to parse Vision model JSON response: {e}")
        raise
    
    # Type-safe extraction
    def get_str(d, key):
        v = d.get(key)
        return str(v) if v is not None else None
    
    def get_float(d, key):
        v = d.get(key)
        if v is None:
            return None
        try:
            return float(v)
        except (ValueError, TypeError):
            return None
    
    def get_list_of_items(d, key):
        items = d.get(key, [])
        if not isinstance(items, list):
            return []
        result = []
        for item in items:
            if not isinstance(item, dict):
                continue
            line_item = LineItem(
                description=get_str(item, "description"),
                quantity=get_float(item, "quantity"),
                unit_price=get_float(item, "unit_price"),
                amount=get_float(item, "amount"),
            )
            result.append(line_item)
        return result
    
    receipt = ExtractedReceipt(
        merchant_name=get_str(data, "merchant_name"),
        date=get_str(data, "date"),
        total_ttc=get_float(data, "total_ttc"),
        total_ht=get_float(data, "total_ht"),
        tva_amount=get_float(data, "tva_amount"),
        line_items=get_list_of_items(data, "line_items"),
        payment_method=get_str(data, "payment_method"),
        currency=get_str(data, "currency") or "",
        language_detected=get_str(data, "language_detected") or "unknown",
        extraction_confidence=get_str(data, "extraction_confidence") or "low",
    )
    
    return receipt
