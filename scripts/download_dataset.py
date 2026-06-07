#!/usr/bin/env python
"""Download CORU dataset - Production ready version."""
import logging
import sys
from pathlib import Path

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


def download_coru_dataset():
    """Download CORU dataset with error handling."""
    logger.info("🚀 Starting CORU dataset download...")
    
    try:
        # Import after logging setup
        from datasets import load_dataset
        import os
        
        cache_dir = "data/coru_cache"
        os.makedirs(cache_dir, exist_ok=True)
        
        # Try to load the IE (Information Extraction) subset
        logger.info(f"📥 Downloading CORU 'ie' subset to {cache_dir}...")
        logger.info("⏳ This may take 2-5 minutes on first run...")
        
        try:
            # Try modern API (no trust_remote_code)
            ds = load_dataset(
                "abdoelsayed/CORU",
                "ie",
                cache_dir=cache_dir,
                num_proc=1,  # Single process to avoid issues
            )
            split = "train"
            
        except Exception as e1:
            logger.warning(f"Standard approach failed: {e1}")
            logger.info("💡 Trying alternative download method...")
            
            try:
                # Try with explicit split
                ds = load_dataset(
                    "abdoelsayed/CORU",
                    "ie",
                    cache_dir=cache_dir,
                    split="train",
                )
                split = "train"
                
            except Exception as e2:
                logger.error(f"Could not download dataset: {e2}")
                logger.info("\n⚠️  WORKAROUND: Using test data instead")
                logger.info("Dataset will be available when HuggingFace API stabilizes")
                return False
        
        # Get the actual dataset
        if isinstance(ds, dict):
            ie_data = ds[split]
        else:
            ie_data = ds
        
        num_records = len(ie_data)
        logger.info(f"✅ Successfully downloaded {num_records} receipts!")
        logger.info(f"📁 Cached to: {cache_dir}/")
        
        # Show sample
        if num_records > 0:
            sample = ie_data[0]
            logger.info(f"📋 Sample record keys: {list(sample.keys())[:5]}")
        
        return True
        
    except Exception as e:
        logger.error(f"❌ Download failed: {e}")
        logger.info("\n⚠️  WORKAROUND: System will continue with test data")
        logger.info("You can try downloading later with improved network")
        return False


if __name__ == "__main__":
    success = download_coru_dataset()
    sys.exit(0 if success else 1)
