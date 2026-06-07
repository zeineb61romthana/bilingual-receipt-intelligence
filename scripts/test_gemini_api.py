"""Test Gemini API connectivity with the provided key."""
import logging
import sys
from pathlib import Path
from io import BytesIO
from PIL import Image, ImageDraw, ImageFont

# Setup logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

from dotenv import load_dotenv

# Load environment
load_dotenv()


def create_test_receipt_image():
    """Create a minimal test receipt image for pipeline testing."""
    # Create a white image
    img = Image.new('RGB', (400, 300), color='white')
    draw = ImageDraw.Draw(img)
    
    # Add text (simulating a receipt)
    text_content = """
    ACME Store
    
    2024-06-07
    
    Product A      x2    $10.00
    Product B      x1    $20.00
    
    Subtotal:             $40.00
    Tax:                   $4.00
    
    TOTAL:                $44.00
    
    Cash Payment
    """
    
    y_pos = 10
    for line in text_content.strip().split('\n'):
        if line.strip():
            draw.text((10, y_pos), line, fill='black')
            y_pos += 20
    
    # Save to data/samples
    output_path = Path("data/samples/test_receipt.jpg")
    output_path.parent.mkdir(parents=True, exist_ok=True)
    img.save(output_path)
    
    logger.info(f"✓ Created test receipt: {output_path}")
    return str(output_path)


def test_gemini_api():
    """Test Gemini API key connectivity."""
    logger.info("Testing Gemini API key...")
    
    try:
        import google.generativeai as genai
        from receipt_intelligence.clients.gemini import setup_gemini, call_gemini
        
        # Setup Gemini
        setup_gemini()
        logger.info("✓ Gemini client initialized")
        
        # Create a minimal test image
        image_path = create_test_receipt_image()
        
        # Test basic API call
        logger.info("Making test API call to Gemini...")
        response = call_gemini(
            image_path,
            "Describe this image briefly in one sentence."
        )
        
        logger.info(f"✓ Gemini API working! Response: {response[:100]}...")
        return True
        
    except Exception as e:
        logger.error(f"✗ Gemini API test failed: {e}", exc_info=True)
        return False


if __name__ == "__main__":
    success = test_gemini_api()
    sys.exit(0 if success else 1)
