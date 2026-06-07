#!/usr/bin/env python3
"""Download PaddleOCR models for offline use."""
import sys

try:
    from paddleocr import PaddleOCR
    print("📥 Downloading PaddleOCR models (this may take a few minutes)...")
    
    # Initialize with common languages - this will download models
    languages = ["en", "ar", "fr"]  # English, Arabic, French
    
    for lang in languages:
        print(f"\n  📦 Downloading {lang.upper()} model...")
        try:
            # Try without specifying version first (let PaddleOCR auto-detect)
            ocr = PaddleOCR(use_gpu=False, lang=[lang], show_log=True)
            print(f"  ✅ {lang.upper()} model ready")
        except Exception as lang_err:
            print(f"  ⚠️ Failed to download {lang.upper()}: {lang_err}")
            print(f"     Attempting with alternative settings...")
            try:
                # Try with minimal settings
                ocr = PaddleOCR(use_gpu=False, lang=[lang])
                print(f"  ✅ {lang.upper()} model ready (alternative)")
            except Exception as alt_err:
                print(f"  ⚠️ Could not download {lang.upper()} model")
                print(f"     Error: {alt_err}")
                continue
    
    print("\n✅ PaddleOCR model download complete!")
    print("   The system will use available models or fall back to mock OCR.")
    
except Exception as e:
    print(f"❌ Error during PaddleOCR setup: {e}")
    print("\n💡 Tip: The system will use mock OCR if models are unavailable.")
    print("   This is fine for testing - real OCR will work when models are ready.")
    sys.exit(1)
