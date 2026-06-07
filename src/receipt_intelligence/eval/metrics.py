"""Evaluation metrics and comparison utilities."""
import re
from typing import Optional


def normalize_arabic_text(text: str) -> str:
    """
    Normalize Arabic text for comparison.
    
    Removes diacritics and normalizes variants.
    """
    if not text:
        return ""
    
    # Remove Arabic diacritics
    diacritics = ['\u064B', '\u064C', '\u064D', '\u064E', '\u064F',
                  '\u0650', '\u0651', '\u0652', '\u0653', '\u0654',
                  '\u0655', '\u0656', '\u0657', '\u0658']
    
    for diacritic in diacritics:
        text = text.replace(diacritic, '')
    
    # Normalize whitespace
    text = re.sub(r'\s+', ' ', text).strip()
    
    return text


def field_exact_match(
    predicted: str | None,
    ground_truth: str | None,
    normalize: bool = False,
) -> bool:
    """
    Check if predicted field exactly matches ground truth.
    
    Args:
        predicted: Predicted value
        ground_truth: Ground truth value
        normalize: Apply normalization (for Arabic text)
    
    Returns:
        True if exact match, False otherwise
    """
    if predicted is None or ground_truth is None:
        return predicted == ground_truth
    
    p = str(predicted).strip()
    g = str(ground_truth).strip()
    
    if normalize:
        p = normalize_arabic_text(p)
        g = normalize_arabic_text(g)
    
    return p.lower() == g.lower()


def numeric_match(
    predicted: float | None,
    ground_truth: float | None,
    tolerance: float = 0.01,
) -> bool:
    """
    Check if predicted numeric field matches ground truth within tolerance.
    
    Args:
        predicted: Predicted value
        ground_truth: Ground truth value
        tolerance: Acceptable difference (default: 0.01 for currency)
    
    Returns:
        True if match within tolerance, False otherwise
    """
    if predicted is None or ground_truth is None:
        return predicted == ground_truth
    
    return abs(float(predicted) - float(ground_truth)) <= tolerance


def field_exact_match_rate(
    predictions: list[str | None],
    ground_truths: list[str | None],
) -> float:
    """
    Calculate exact match rate for a list of fields.
    
    Returns:
        Percentage of exact matches (0-100)
    """
    if not predictions or not ground_truths:
        return 0.0
    
    matches = sum(
        1 for p, g in zip(predictions, ground_truths)
        if field_exact_match(p, g)
    )
    
    return (matches / len(predictions)) * 100


def numeric_match_rate(
    predictions: list[float | None],
    ground_truths: list[float | None],
    tolerance: float = 0.01,
) -> float:
    """
    Calculate numeric match rate for a list of numeric fields.
    
    Returns:
        Percentage of matches within tolerance (0-100)
    """
    if not predictions or not ground_truths:
        return 0.0
    
    matches = sum(
        1 for p, g in zip(predictions, ground_truths)
        if numeric_match(p, g, tolerance)
    )
    
    return (matches / len(predictions)) * 100


def evaluate_extraction(
    predicted: dict,
    ground_truth: dict,
) -> dict:
    """
    Evaluate a single extraction against ground truth.
    
    Args:
        predicted: Predicted extraction result
        ground_truth: Ground truth labels
    
    Returns:
        Evaluation metrics dict
    """
    metrics = {
        "merchant_match": field_exact_match(
            predicted.get("merchant_name"),
            ground_truth.get("merchant_name"),
        ),
        "date_match": field_exact_match(
            predicted.get("date"),
            ground_truth.get("date"),
        ),
        "total_match": numeric_match(
            predicted.get("total_ttc"),
            ground_truth.get("total_ttc"),
        ),
        "language_match": field_exact_match(
            predicted.get("language_detected"),
            ground_truth.get("language_detected"),
        ),
    }
    
    # Line items matching
    pred_items = predicted.get("line_items", [])
    gt_items = ground_truth.get("line_items", [])
    
    if pred_items and gt_items:
        items_match = min(len(pred_items), len(gt_items))
        item_matches = 0
        
        for i in range(items_match):
            p_item = pred_items[i]
            g_item = gt_items[i]
            
            if (field_exact_match(p_item.get("description"), g_item.get("description")) and
                numeric_match(p_item.get("amount"), g_item.get("amount"))):
                item_matches += 1
        
        metrics["line_items_match_rate"] = (item_matches / items_match) * 100
    else:
        metrics["line_items_match_rate"] = 0.0
    
    # Overall score
    field_matches = sum(1 for v in metrics.values() if v is True or v == 100)
    total_fields = len(metrics)
    metrics["overall_match_rate"] = (field_matches / total_fields) * 100
    
    return metrics
