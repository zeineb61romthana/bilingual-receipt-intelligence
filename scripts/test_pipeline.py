"""End-to-end pipeline test with a sample receipt image."""
import logging
import sys
from pathlib import Path

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger(__name__)

from receipt_intelligence.pipeline import run_pipeline
from dotenv import load_dotenv

# Load environment variables
load_dotenv()


def test_pipeline_on_sample():
    """Test the full pipeline on a sample receipt."""
    sample_dir = Path("data/samples")
    
    # Find first image file
    image_files = list(sample_dir.glob("*.jpg")) + list(sample_dir.glob("*.png"))
    
    if not image_files:
        logger.error(f"No sample images found in {sample_dir}")
        logger.info("Please add a receipt image to data/samples/")
        return False
    
    image_path = str(image_files[0])
    logger.info(f"Testing pipeline on: {image_path}")
    
    try:
        # Run pipeline
        result = run_pipeline(image_path)
        
        # Print results
        logger.info("\n" + "="*60)
        logger.info("PIPELINE RESULTS")
        logger.info("="*60)
        
        if result.get("extracted"):
            extracted = result["extracted"]
            logger.info(f"Merchant: {extracted.get('merchant_name')}")
            logger.info(f"Date: {extracted.get('date')}")
            logger.info(f"Total TTC: {extracted.get('total_ttc')}")
            logger.info(f"Language: {extracted.get('language_detected')}")
            logger.info(f"Confidence: {extracted.get('extraction_confidence')}")
            
            if extracted.get("line_items"):
                logger.info(f"\nLine Items ({len(extracted['line_items'])}):")
                for i, item in enumerate(extracted["line_items"], 1):
                    logger.info(
                        f"  {i}. {item.get('description')} x{item.get('quantity')} "
                        f"@ {item.get('unit_price')} = {item.get('amount')}"
                    )
        
        if result.get("validated"):
            validated = result["validated"]
            logger.info(f"\nValidation: {'PASSED ✓' if validated.get('validation_passed') else 'FAILED ✗'}")
            if validated.get("validation_flags"):
                logger.info("Flags:")
                for flag in validated["validation_flags"]:
                    logger.warning(f"  - {flag}")
        
        logger.info("="*60)
        return True
        
    except Exception as e:
        logger.error(f"Pipeline failed: {e}", exc_info=True)
        return False


if __name__ == "__main__":
    success = test_pipeline_on_sample()
    sys.exit(0 if success else 1)
