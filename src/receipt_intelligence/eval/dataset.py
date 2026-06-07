"""CORU dataset access. ie subset downloaded fully; receipt images streamed."""
from __future__ import annotations

import os
from typing import Iterator

import PIL.Image
from datasets import Dataset, load_dataset


# Replace "train" with the correct split name if different
_IE_SPLIT = "train"
_RECEIPT_SPLIT = "train"
_CACHE_DIR = "data/coru_cache"


def load_coru_ie() -> Dataset:
    """Download and cache the CORU ie (information extraction) subset."""
    ds = load_dataset(
        "abdoelsayed/CORU",
        "ie",
        trust_remote_code=True,
        cache_dir=_CACHE_DIR,
    )
    return ds[_IE_SPLIT]


def iter_receipt_samples(
    n: int | None = None,
    tmp_dir: str = "data/tmp",
) -> Iterator[tuple[dict, str]]:
    """Yield (ie_ground_truth_dict, local_image_path) pairs from CORU.

    Downloads ie subset fully; streams receipt images one at a time.
    Images are saved to tmp_dir and must be cleaned up by the caller.
    """
    ie_ds = load_coru_ie()
    receipt_ds = load_dataset(
        "abdoelsayed/CORU",
        "receipt",
        split=_RECEIPT_SPLIT,
        streaming=True,
        trust_remote_code=True,
    )

    os.makedirs(tmp_dir, exist_ok=True)
    count = 0

    for ie_sample, receipt_sample in zip(ie_ds, receipt_ds):
        if n is not None and count >= n:
            break

        img: PIL.Image.Image = receipt_sample["image"]
        img_path = os.path.join(tmp_dir, f"receipt_{count:05d}.jpg")
        img.convert("RGB").save(img_path, "JPEG")

        yield dict(ie_sample), img_path
        # Caller is responsible for deleting img_path after use.
        count += 1
