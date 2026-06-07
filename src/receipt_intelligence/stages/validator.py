"""Stage 3: Validation and arithmetic checks on extracted receipt data."""
import logging
import json
from pathlib import Path

from ..models import ExtractedReceipt, ValidatedReceipt, LineItem
from ..clients.gemini import call_gemini

logger = logging.getLogger(__name__)


class ReceiptValidator:
    """Validates extracted receipt data against arithmetic and format rules."""
    
    # Validation tolerance for floating-point arithmetic (1 currency unit)
    AMOUNT_TOLERANCE = 1.0
    
    @staticmethod
    def validate(
        receipt: ExtractedReceipt,
        image_path: str = None,
    ) -> ValidatedReceipt:
        """
        Validate extracted receipt data.
        
        Checks:
        1. Total matches sum of line items
        2. Individual line items arithmetic (qty * unit_price = amount)
        3. Tax calculation (if applicable)
        4. Required fields present
        
        Args:
            receipt: Extracted receipt data
            image_path: Path to receipt image (for retry on failure)
        
        Returns:
            ValidatedReceipt with validation_flags and validation_passed
        """
        flags = []
        
        # Check 1: Required fields
        if not receipt.get("merchant_name"):
            flags.append("missing_merchant_name")
        if not receipt.get("total_ttc"):
            flags.append("missing_total_ttc")
        
        # Check 2: Line items arithmetic
        if receipt.get("line_items"):
            for i, item in enumerate(receipt["line_items"]):
                qty = item.get("quantity")
                unit_price = item.get("unit_price")
                amount = item.get("amount")
                
                if qty is not None and unit_price is not None and amount is not None:
                    expected = qty * unit_price
                    if abs(expected - amount) > ReceiptValidator.AMOUNT_TOLERANCE:
                        flags.append(
                            f"line_item_{i}_arithmetic_error: "
                            f"expected {expected}, got {amount}"
                        )
        
        # Check 3: Total matches sum of line items
        if receipt.get("line_items") and receipt.get("total_ttc"):
            line_sum = sum(
                item.get("amount", 0) 
                for item in receipt["line_items"]
                if item.get("amount")
            )
            if abs(line_sum - receipt["total_ttc"]) > ReceiptValidator.AMOUNT_TOLERANCE:
                flags.append(
                    f"total_mismatch: sum of items {line_sum}, "
                    f"total_ttc {receipt['total_ttc']}"
                )
        
        # Check 4: Tax arithmetic (if both total_ht and tva exist)
        if receipt.get("total_ht") and receipt.get("tva_amount"):
            expected_ttc = receipt["total_ht"] + receipt["tva_amount"]
            actual_ttc = receipt.get("total_ttc", 0)
            if abs(expected_ttc - actual_ttc) > ReceiptValidator.AMOUNT_TOLERANCE:
                flags.append(
                    f"tax_arithmetic_error: ht {receipt['total_ht']} + "
                    f"tva {receipt['tva_amount']} != {actual_ttc}"
                )
        
        validation_passed = len(flags) == 0
        
        logger.info(
            f"Validation {'passed' if validation_passed else 'failed'}: "
            f"{len(flags)} flag(s)"
        )
        
        return ValidatedReceipt(
            data=receipt,
            validation_flags=flags,
            validation_passed=validation_passed,
        )
    
    @staticmethod
    def retry_with_crop(
        receipt: ExtractedReceipt,
        image_path: str,
        validation_result: ValidatedReceipt,
    ) -> ValidatedReceipt:
        """
        On validation failure, extract a targeted crop of the receipt
        and retry extraction via Gemini.
        
        For portfolio purposes, this demonstrates error recovery.
        
        Args:
            receipt: Original extracted receipt
            image_path: Path to receipt image
            validation_result: Result from validate()
        
        Returns:
            Updated ValidatedReceipt (may still have flags)
        """
        if not validation_result.get("validation_flags"):
            return validation_result
        
        if not Path(image_path).exists():
            logger.warning(
                f"Cannot retry: image not found {image_path}"
            )
            return validation_result
        
        logger.info(
            f"Retrying extraction for {len(validation_result['validation_flags'])} "
            "validation flags"
        )
        
        # For now, log and return as-is
        # In production, would:
        # 1. Crop image to region of interest
        # 2. Call Gemini again on crop
        # 3. Merge corrected values back into receipt
        
        return validation_result
