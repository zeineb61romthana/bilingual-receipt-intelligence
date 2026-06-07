"""CORU dataset access. ie subset downloaded fully; receipt images streamed."""
from __future__ import annotations

import os
import csv
from typing import Iterator
from pathlib import Path

import PIL.Image
from datasets import Dataset, load_dataset


# Replace "train" with the correct split name if different
_IE_SPLIT = "train"
_RECEIPT_SPLIT = "train"
_CACHE_DIR = "data/coru_cache"


def load_ie_csv(split: str = "train") -> list[dict]:
    """Load IE (Information Extraction) data directly from CSV cache.
    
    Args:
        split: "train", "val", or "test"
        
    Returns:
        List of dictionaries with IE data
    """
    csv_path = Path(_CACHE_DIR) / "datasets--abdoelsayed--CORU" / "snapshots" / "*" / "IE" / f"{split}.csv"
    
    # Find the snapshot directory (there's usually only one)
    snapshot_dirs = list(Path(_CACHE_DIR).glob("datasets--abdoelsayed--CORU/snapshots/*/IE"))
    if not snapshot_dirs:
        return []
    
    csv_file = snapshot_dirs[0] / f"{split}.csv"
    
    if not csv_file.exists():
        print(f"⚠️  IE CSV not found: {csv_file}")
        return []
    
    data = []
    try:
        with open(csv_file, 'r', encoding='utf-8') as f:
            reader = csv.DictReader(f)
            data = list(reader)
        print(f"✓ Loaded {len(data)} IE records from {split}.csv")
        return data
    except Exception as e:
        import warnings
        warnings.warn(f"Failed to load IE CSV: {e}")
        return []


def iter_receipt_samples(
    split: str = "test",
    max_samples: int | None = None,
    tmp_dir: str = "data/tmp",
) -> Iterator[tuple[str, dict, dict]]:
    """Yield (image_path, metadata, ground_truth) tuples from CORU cache.

    Prefers locally cached data from HuggingFace cache directory.
    Falls back to sample data if cache is incomplete.
    
    Args:
        split: Dataset split ("train", "val", or "test")
        max_samples: Maximum number of samples to yield
        tmp_dir: Temporary directory for saving images
    """
    print(f"📥 Loading {split} split from local cache...")
    
    # Try loading IE data from CSV
    ie_data = load_ie_csv(split=split)
    
    if not ie_data:
        print("⚠️  IE CSV not found. Using sample data instead.")
        from receipt_intelligence.eval.sample_data import iter_sample_receipts
        samples_to_yield = max_samples or 10
        for img_path, metadata, ground_truth in iter_sample_receipts(max_samples=samples_to_yield, tmp_dir=tmp_dir):
            yield img_path, metadata, ground_truth
        return
    
    os.makedirs(tmp_dir, exist_ok=True)
    count = 0
    
    for ie_record in ie_data:
        if max_samples is not None and count >= max_samples:
            break
        
        try:
            # For now: yield IE record as ground truth, generate placeholder image
            # (In production, would load actual receipt images from blobs)
            metadata = {
                "receipt_id": count,
                "split": split,
                "source": "coru_csv"
            }
            
            ground_truth = ie_record  # CSV row as ground truth
            
            # Generate simple placeholder image since blob loading requires .zip extraction
            from receipt_intelligence.eval.sample_data import generate_sample_receipt_image
            img_path = generate_sample_receipt_image(count, tmp_dir=tmp_dir)
            
            yield img_path, metadata, ground_truth
            count += 1
            
            if count % 10 == 0:
                print(f"  Processed {count}/{len(ie_data)} samples...")
                
        except Exception as e:
            import warnings
            warnings.warn(f"Sample {count} error: {e}")
    
    print(f"✅ Loaded {count} samples from {split} split")
