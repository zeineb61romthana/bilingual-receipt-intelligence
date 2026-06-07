"""Test FastAPI endpoints."""
import logging
import sys
import time
import json
import subprocess
from pathlib import Path

import requests

logging.basicConfig(level=logging.INFO, format='%(levelname)s: %(message)s')
logger = logging.getLogger(__name__)

API_BASE_URL = "http://127.0.0.1:8000"


def test_api():
    """Test FastAPI endpoints."""
    
    # Give server time to start
    time.sleep(2)
    
    try:
        # Test 1: Health check
        logger.info("Testing /health endpoint...")
        response = requests.get(f"{API_BASE_URL}/health", timeout=5)
        if response.status_code == 200:
            logger.info(f"✓ Health check: {response.json()}")
        else:
            logger.error(f"✗ Health check failed: {response.status_code}")
            return False
        
        # Test 2: Extract endpoint with file upload
        logger.info("Testing /extract endpoint with test_receipt.jpg...")
        test_image = Path("data/samples/test_receipt.jpg")
        
        if not test_image.exists():
            logger.error(f"✗ Test image not found: {test_image}")
            return False
        
        with open(test_image, "rb") as f:
            files = {"file": ("test_receipt.jpg", f, "image/jpeg")}
            response = requests.post(
                f"{API_BASE_URL}/extract",
                files=files,
                timeout=60,
            )
        
        if response.status_code == 200:
            result = response.json()
            logger.info(f"✓ Extraction successful:")
            logger.info(f"  - Merchant: {result.get('merchant_name')}")
            logger.info(f"  - Total: {result.get('total_ttc')}")
            logger.info(f"  - Validation: {result.get('validation_passed')}")
            return True
        else:
            logger.error(f"✗ Extraction failed: {response.status_code}")
            logger.error(f"  Response: {response.text}")
            return False
            
    except requests.ConnectionError:
        logger.error("✗ Could not connect to API server. Make sure it's running on http://127.0.0.1:8000")
        return False
    except Exception as e:
        logger.error(f"✗ Test failed: {e}")
        return False


if __name__ == "__main__":
    # Start API server
    logger.info("Starting FastAPI server...")
    server_proc = subprocess.Popen(
        [sys.executable, "scripts/run_api.py"],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )
    
    try:
        # Run tests
        success = test_api()
        sys.exit(0 if success else 1)
    finally:
        # Cleanup
        logger.info("Stopping API server...")
        server_proc.terminate()
        server_proc.wait(timeout=5)
