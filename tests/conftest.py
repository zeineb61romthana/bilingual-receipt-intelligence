import pytest
from receipt_intelligence.models import ExtractedReceipt


@pytest.fixture
def sample_extracted(**kwargs) -> ExtractedReceipt:
    """Return a fully populated ExtractedReceipt for use in tests."""
    def _make(**overrides) -> ExtractedReceipt:
        base: ExtractedReceipt = {
            "merchant_name": None,
            "date": None,
            "total_ttc": None,
            "total_ht": None,
            "tva_amount": None,
            "line_items": [],
            "payment_method": None,
            "currency": "TND",
            "language_detected": "fr",
            "extraction_confidence": "high",
        }
        base.update(overrides)
        return base
    return _make
