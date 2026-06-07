#!/usr/bin/env python
"""Test the API with a real receipt image."""
import requests
import json
from pathlib import Path

API_URL = "http://127.0.0.1:8000"
TEST_IMAGE = Path("data/samples/test_receipt.jpg")

def test_extraction():
    """Test the /extract endpoint with test receipt image."""
    
    if not TEST_IMAGE.exists():
        print(f"❌ Test image not found: {TEST_IMAGE}")
        return
    
    print("🧪 Testing Receipt Intelligence API...")
    print(f"📸 Using image: {TEST_IMAGE}")
    print("-" * 60)
    
    # Test 1: Health check
    print("\n✓ Test 1: Health Check")
    try:
        response = requests.get(f"{API_URL}/health")
        print(f"  Status: {response.status_code}")
        print(f"  Response: {json.dumps(response.json(), indent=2)}")
    except Exception as e:
        print(f"  ❌ Failed: {e}")
        return
    
    # Test 2: Extract receipt
    print("\n✓ Test 2: Extract Receipt")
    try:
        with open(TEST_IMAGE, "rb") as f:
            files = {"file": (TEST_IMAGE.name, f, "image/jpeg")}
            response = requests.post(f"{API_URL}/extract", files=files)
        
        print(f"  Status: {response.status_code}")
        result = response.json()
        
        # Pretty print results
        print("\n  📋 Extraction Results:")
        print(f"    ✓ Success: {result.get('success')}")
        print(f"    🏪 Merchant: {result.get('merchant_name')}")
        print(f"    📅 Date: {result.get('date')}")
        print(f"    💰 Total: {result.get('total_ttc')} {result.get('currency')}")
        print(f"    🌐 Language: {result.get('language_detected')}")
        print(f"    📊 Confidence: {result.get('extraction_confidence')}")
        
        print("\n  📦 Line Items:")
        for i, item in enumerate(result.get('line_items', []), 1):
            print(f"    {i}. {item.get('description')} x{item.get('quantity')} @ {item.get('unit_price')}")
        
        print("\n  ✓ Validation:")
        print(f"    Passed: {result.get('validation_passed')}")
        if result.get('validation_flags'):
            print(f"    Flags: {', '.join(result.get('validation_flags'))}")
        
        print("\n" + "=" * 60)
        print("✅ Full Response:")
        print(json.dumps(result, indent=2))
        
    except Exception as e:
        print(f"  ❌ Failed: {e}")

if __name__ == "__main__":
    test_extraction()
