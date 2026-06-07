"""Quick sanity check of imports and dependencies."""
import sys
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def check_imports():
    """Verify all key imports work."""
    errors = []
    
    # Check receipt_intelligence package
    try:
        from receipt_intelligence.models import ReceiptState, ExtractedReceipt
        logger.info("✓ Models import OK")
    except Exception as e:
        errors.append(f"Models: {e}")
    
    # Check clients
    try:
        from receipt_intelligence.clients.gemini import call_gemini, setup_gemini
        logger.info("✓ Gemini client import OK")
    except Exception as e:
        errors.append(f"Gemini client: {e}")
    
    # Check stages
    try:
        from receipt_intelligence.stages.ocr import run_ocr
        logger.info("✓ OCR stage import OK")
    except Exception as e:
        errors.append(f"OCR stage: {e}")
    
    try:
        from receipt_intelligence.stages.extractor import extract_receipt
        logger.info("✓ Extractor stage import OK")
    except Exception as e:
        errors.append(f"Extractor: {e}")
    
    try:
        from receipt_intelligence.stages.validator import ReceiptValidator
        logger.info("✓ Validator stage import OK")
    except Exception as e:
        errors.append(f"Validator: {e}")
    
    # Check pipeline
    try:
        from receipt_intelligence.pipeline import build_pipeline, run_pipeline
        logger.info("✓ Pipeline import OK")
    except Exception as e:
        errors.append(f"Pipeline: {e}")
    
    # Check dependencies
    try:
        import paddleocr
        logger.info("✓ PaddleOCR installed")
    except Exception as e:
        errors.append(f"PaddleOCR: {e}")
    
    try:
        import google.generativeai
        logger.info("✓ google-generativeai installed")
    except Exception as e:
        errors.append(f"google-generativeai: {e}")
    
    try:
        import langgraph
        logger.info("✓ LangGraph installed")
    except Exception as e:
        errors.append(f"LangGraph: {e}")
    
    return errors

if __name__ == "__main__":
    logger.info("Running dependency checks...")
    errors = check_imports()
    
    if errors:
        logger.error("\n❌ Some imports failed:")
        for err in errors:
            logger.error(f"  - {err}")
        sys.exit(1)
    else:
        logger.info("\n✓ All imports and dependencies OK!")
        sys.exit(0)
