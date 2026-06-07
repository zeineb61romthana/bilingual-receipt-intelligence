from __future__ import annotations
from typing import TypedDict


class OCRBlock(TypedDict, total=False):
    text: str
    bbox: list[float]       # [x1, y1, x2, y2], always x1<x2, y1<y2
    language: str           # "ar" | "fr" | "en"
    confidence: float       # 0.0–1.0
    reading_order: int      # assigned after RTL/LTR sorting


class LineItem(TypedDict, total=False):
    description: str
    quantity: float
    unit_price: float
    amount: float


class ExtractedReceipt(TypedDict, total=False):
    merchant_name: str | None
    date: str | None
    total_ttc: float | None
    total_ht: float | None
    tva_amount: float | None
    line_items: list[LineItem]
    payment_method: str | None
    currency: str
    language_detected: str        # "ar" | "fr" | "mixed"
    extraction_confidence: str    # "high" | "medium" | "low"


class ValidatedReceipt(TypedDict, total=False):
    data: ExtractedReceipt
    validation_flags: list[str]   # always a list, empty when clean
    validation_passed: bool


class ReceiptState(TypedDict, total=False):
    image_path: str
    ocr_blocks: list[OCRBlock]
    extracted: ExtractedReceipt
    validated: ValidatedReceipt
