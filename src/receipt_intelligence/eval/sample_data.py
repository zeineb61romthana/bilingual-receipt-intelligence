"""Generate sample receipt data for testing when CORU dataset is unavailable."""
from __future__ import annotations

import os
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
import io


def generate_sample_receipt_image(receipt_id: int, tmp_dir: str = "data/tmp") -> str:
    """Generate a synthetic receipt image for testing.
    
    Args:
        receipt_id: ID for this receipt (used to vary content)
        tmp_dir: Directory to save the image
        
    Returns:
        Path to the generated image
    """
    os.makedirs(tmp_dir, exist_ok=True)
    
    # Create a simple receipt-like image
    img = Image.new("RGB", (600, 400), color="white")
    draw = ImageDraw.Draw(img)
    
    # Try to use default font; fall back if unavailable
    try:
        font = ImageFont.truetype("arial.ttf", 16)
        title_font = ImageFont.truetype("arial.ttf", 20)
    except:
        font = ImageFont.load_default()
        title_font = ImageFont.load_default()
    
    # Add receipt content (varies by ID for variety)
    y = 20
    merchants = ["Carrefour", "Supermarché El Hilal", "ACME Store", "Local Grocery"]
    merchant = merchants[receipt_id % len(merchants)]
    
    draw.text((20, y), "=" * 40, fill="black", font=title_font)
    y += 30
    draw.text((20, y), merchant, fill="black", font=title_font)
    y += 40
    
    draw.text((20, y), f"Receipt ID: {receipt_id:05d}", fill="black", font=font)
    y += 30
    draw.text((20, y), f"Date: 2024-06-{((receipt_id % 28) + 1):02d}", fill="black", font=font)
    y += 30
    
    # Items
    draw.text((20, y), "-" * 40, fill="black", font=font)
    y += 25
    items = [
        ("Item A", 12.50),
        ("Item B", 8.75),
        ("Item C", 5.25),
    ]
    for item_name, price in items:
        draw.text((20, y), f"{item_name:<20} {price:.2f} DA", fill="black", font=font)
        y += 25
    
    y += 10
    total = sum(price for _, price in items)
    draw.text((20, y), "-" * 40, fill="black", font=font)
    y += 25
    draw.text((20, y), f"Total: {total:.2f} DA", fill="black", font=title_font)
    y += 30
    draw.text((20, y), "=" * 40, fill="black", font=title_font)
    
    # Save image
    img_path = os.path.join(tmp_dir, f"sample_receipt_{receipt_id:05d}.jpg")
    img.convert("RGB").save(img_path, "JPEG", quality=85)
    
    return img_path


def generate_sample_ground_truth(receipt_id: int) -> dict:
    """Generate ground truth data matching the sample receipt.
    
    Args:
        receipt_id: ID for this receipt
        
    Returns:
        Ground truth dict with expected extraction values
    """
    merchants = ["Carrefour", "Supermarché El Hilal", "ACME Store", "Local Grocery"]
    merchant = merchants[receipt_id % len(merchants)]
    
    items = [
        {"name": "Item A", "quantity": 1, "unit_price": 12.50, "total": 12.50},
        {"name": "Item B", "quantity": 1, "unit_price": 8.75, "total": 8.75},
        {"name": "Item C", "quantity": 1, "unit_price": 5.25, "total": 5.25},
    ]
    
    total = sum(item["total"] for item in items)
    
    return {
        "merchant_name": merchant,
        "date": f"2024-06-{((receipt_id % 28) + 1):02d}",
        "total": total,
        "currency": "DA",
        "language": "FR",  # Default to French
        "line_items": items,
        "receipt_id": receipt_id,
    }


def iter_sample_receipts(
    max_samples: int = 10,
    tmp_dir: str = "data/tmp",
) -> tuple[str, dict, dict]:
    """Yield sample receipt data for testing.
    
    Args:
        max_samples: Number of sample receipts to generate
        tmp_dir: Directory to save images
        
    Yields:
        (image_path, metadata, ground_truth) tuples
    """
    print(f"📋 Generating {max_samples} sample receipts for testing...")
    
    for idx in range(max_samples):
        img_path = generate_sample_receipt_image(idx, tmp_dir=tmp_dir)
        ground_truth = generate_sample_ground_truth(idx)
        metadata = {
            "receipt_id": idx,
            "split": "sample",
            "is_synthetic": True,
        }
        
        yield img_path, metadata, ground_truth
        
        if (idx + 1) % 10 == 0:
            print(f"  Generated {idx + 1}/{max_samples} samples...")
    
    print(f"✅ Generated {max_samples} sample receipts")
