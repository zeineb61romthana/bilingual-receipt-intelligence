"""Test DeepSeek Vision API connection."""

import logging
from pathlib import Path

from dotenv import load_dotenv

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format="%(levelname)s: %(message)s"
)
logger = logging.getLogger(__name__)

# Load environment
load_dotenv()

def test_deepseek_api():
    """Test DeepSeek API connectivity."""
    logger.info("Testing DeepSeek API connection...")
    
    try:
        import sys
        sys.path.insert(0, str(Path(__file__).parent.parent / "src"))
        
        from receipt_intelligence.clients.deepseek import setup_deepseek
        import requests
        
        # Test API key loading
        api_key = setup_deepseek()
        logger.info(f"✓ API Key loaded: {api_key[:15]}...")
        
        # Test with simple text request
        url = "https://api.deepseek.com/chat/completions"
        headers = {
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json"
        }
        
        payload = {
            "model": "deepseek-vl2",
            "messages": [
                {
                    "role": "user",
                    "content": "Say 'DeepSeek works' in 2 words"
                }
            ],
            "max_tokens": 100
        }
        
        logger.info("Making API request...")
        response = requests.post(url, headers=headers, json=payload, timeout=15)
        
        if response.status_code == 200:
            result = response.json()
            content = result["choices"][0]["message"]["content"]
            logger.info(f"✓ DeepSeek API working!")
            logger.info(f"✓ Response: {content}")
            return True
        else:
            logger.error(f"✗ API Error (Status {response.status_code})")
            logger.error(f"  Response: {response.text}")
            return False
    
    except Exception as e:
        logger.error(f"✗ Error: {e}")
        import traceback
        traceback.print_exc()
        return False

if __name__ == "__main__":
    success = test_deepseek_api()
    exit(0 if success else 1)
