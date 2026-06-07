"""FastAPI routes for receipt extraction service."""
import logging
from pathlib import Path
import tempfile

# Load environment variables from .env file
from dotenv import load_dotenv
load_dotenv()

from fastapi import FastAPI, File, UploadFile, HTTPException
from fastapi.responses import JSONResponse
from pydantic import BaseModel
import uvicorn

# Lazy imports - defer until first request
# from receipt_intelligence.pipeline import run_pipeline
# from receipt_intelligence.models import ExtractedReceipt, ValidatedReceipt

logger = logging.getLogger(__name__)

# Initialize FastAPI app
app = FastAPI(
    title="Receipt Intelligence API",
    description="Bilingual receipt extraction and validation",
    version="0.1.0",
)


# Response models
class ExtractionResponse(BaseModel):
    """Response from /extract endpoint."""
    success: bool
    merchant_name: str | None
    date: str | None
    total_ttc: float | None
    total_ht: float | None
    tva_amount: float | None
    line_items: list[dict]
    payment_method: str | None
    currency: str
    language_detected: str
    extraction_confidence: str
    validation_passed: bool
    validation_flags: list[str]
    error: str | None = None


@app.get("/health")
async def health_check():
    """Health check endpoint."""
    return {
        "status": "healthy",
        "service": "receipt-intelligence",
        "version": "0.1.0",
    }


@app.post("/extract", response_model=ExtractionResponse)
async def extract_receipt(file: UploadFile = File(...)):
    """
    Extract structured data from a receipt image.
    
    Args:
        file: Receipt image file (JPG, PNG)
    
    Returns:
        Extracted receipt data with validation results
    """
    try:
        # Validate file type
        if file.content_type not in ["image/jpeg", "image/png", "image/jpg"]:
            raise HTTPException(
                status_code=400,
                detail=f"Invalid file type: {file.content_type}. Expected JPG or PNG.",
            )
        
        # Save uploaded file to temp location
        with tempfile.NamedTemporaryFile(
            delete=False,
            suffix=Path(file.filename).suffix,
            dir="data/tmp",
        ) as tmp:
            contents = await file.read()
            tmp.write(contents)
            tmp_path = tmp.name
        
        logger.info(f"Processing uploaded file: {file.filename} (saved to {tmp_path})")
        
        # Lazy import - only when first request comes in
        from receipt_intelligence.pipeline import run_pipeline
        
        # Run pipeline
        result = run_pipeline(tmp_path)
        
        # Extract results
        extracted = result.get("extracted", {})
        validated = result.get("validated", {})
        
        return ExtractionResponse(
            success=True,
            merchant_name=extracted.get("merchant_name"),
            date=extracted.get("date"),
            total_ttc=extracted.get("total_ttc"),
            total_ht=extracted.get("total_ht"),
            tva_amount=extracted.get("tva_amount"),
            line_items=[
                {
                    "description": item.get("description"),
                    "quantity": item.get("quantity"),
                    "unit_price": item.get("unit_price"),
                    "amount": item.get("amount"),
                }
                for item in extracted.get("line_items", [])
            ],
            payment_method=extracted.get("payment_method"),
            currency=extracted.get("currency", ""),
            language_detected=extracted.get("language_detected", "unknown"),
            extraction_confidence=extracted.get("extraction_confidence", "low"),
            validation_passed=validated.get("validation_passed", False),
            validation_flags=validated.get("validation_flags", []),
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Extraction failed: {e}", exc_info=True)
        raise HTTPException(
            status_code=500,
            detail=f"Extraction failed: {str(e)}",
        )


@app.post("/extract-base64")
async def extract_receipt_base64(image_data: dict):
    """
    Extract structured data from a base64-encoded image.
    
    Args:
        image_data: Dict with 'image' (base64 string) and optional 'filename'
    
    Returns:
        Extracted receipt data with validation results
    """
    try:
        import base64
        
        image_b64 = image_data.get("image")
        filename = image_data.get("filename", "receipt.jpg")
        
        if not image_b64:
            raise HTTPException(
                status_code=400,
                detail="Missing 'image' field",
            )
        
        # Decode base64
        try:
            image_bytes = base64.b64decode(image_b64)
        except Exception:
            raise HTTPException(
                status_code=400,
                detail="Invalid base64 encoding",
            )
        
        # Save to temp file
        with tempfile.NamedTemporaryFile(
            delete=False,
            suffix=Path(filename).suffix or ".jpg",
            dir="data/tmp",
        ) as tmp:
            tmp.write(image_bytes)
            tmp_path = tmp.name
        
        logger.info(f"Processing base64 image: {filename} (saved to {tmp_path})")
        
        # Lazy import - only when first request comes in
        from receipt_intelligence.pipeline import run_pipeline
        
        # Run pipeline
        result = run_pipeline(tmp_path)
        
        # Extract results
        extracted = result.get("extracted", {})
        validated = result.get("validated", {})
        
        return ExtractionResponse(
            success=True,
            merchant_name=extracted.get("merchant_name"),
            date=extracted.get("date"),
            total_ttc=extracted.get("total_ttc"),
            total_ht=extracted.get("total_ht"),
            tva_amount=extracted.get("tva_amount"),
            line_items=[
                {
                    "description": item.get("description"),
                    "quantity": item.get("quantity"),
                    "unit_price": item.get("unit_price"),
                    "amount": item.get("amount"),
                }
                for item in extracted.get("line_items", [])
            ],
            payment_method=extracted.get("payment_method"),
            currency=extracted.get("currency", ""),
            language_detected=extracted.get("language_detected", "unknown"),
            extraction_confidence=extracted.get("extraction_confidence", "low"),
            validation_passed=validated.get("validation_passed", False),
            validation_flags=validated.get("validation_flags", []),
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Base64 extraction failed: {e}", exc_info=True)
        raise HTTPException(
            status_code=500,
            detail=f"Extraction failed: {str(e)}",
        )


def main():
    """Run FastAPI server."""
    import os
    from dotenv import load_dotenv
    
    # Load environment
    load_dotenv()
    
    # Ensure temp directory exists
    Path("data/tmp").mkdir(parents=True, exist_ok=True)
    
    # Run server
    uvicorn.run(
        app,
        host="127.0.0.1",
        port=8000,
        log_level="info",
    )


if __name__ == "__main__":
    main()
