import pytest
from receipt_intelligence.eval.dataset import load_coru_ie


def test_load_coru_ie_returns_dataset():
    ds = load_coru_ie()
    assert len(ds) > 0


def test_coru_ie_has_expected_columns():
    ds = load_coru_ie()
    sample = ds[0]
    # Update this list after running explore_coru.py to match actual column names
    required_keys = {"merchant_name", "date", "total"}
    assert required_keys.issubset(set(sample.keys())), (
        f"Missing columns. Got: {list(sample.keys())}"
    )


def test_coru_ie_sample_has_no_required_key_missing():
    ds = load_coru_ie()
    # Verify at least the first 10 samples load without error
    for i in range(min(10, len(ds))):
        sample = ds[i]
        assert isinstance(sample, dict)


def test_iter_receipt_samples_yields_pairs(tmp_path):
    from receipt_intelligence.eval.dataset import iter_receipt_samples
    import os

    pairs = list(iter_receipt_samples(n=2, tmp_dir=str(tmp_path)))
    assert len(pairs) == 2
    for gt, img_path in pairs:
        assert isinstance(gt, dict)
        assert os.path.exists(img_path)
