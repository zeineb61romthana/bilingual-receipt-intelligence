#!/usr/bin/env python
"""Run FastAPI server for receipt extraction - Fast startup version."""
import sys
import logging
from pathlib import Path

# Add project root to path for faster import
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

if __name__ == "__main__":
    try:
        logger.info("🚀 Starting Receipt Intelligence API...")
        from receipt_intelligence.api.routes import main
        logger.info("✓ API ready at http://127.0.0.1:8000")
        logger.info("✓ Docs available at http://127.0.0.1:8000/docs\n")
        main()
    except KeyboardInterrupt:
        logger.info("\n⏹️  API server stopped")
        sys.exit(0)
    except Exception as e:
        logger.error(f"✗ Failed to start API: {e}", exc_info=True)
        sys.exit(1)
