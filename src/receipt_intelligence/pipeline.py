"""LangGraph pipeline orchestration for receipt extraction."""
import logging
from typing import Any

from langgraph.graph import StateGraph

from .models import ReceiptState, ExtractedReceipt
from .stages.ocr import run_ocr
from .stages.extractor import extract_receipt
from .stages.validator import ReceiptValidator

logger = logging.getLogger(__name__)


def build_pipeline() -> StateGraph:
    """
    Build LangGraph state graph for receipt extraction pipeline.
    
    Graph structure:
        input -> ocr_node -> extraction_node -> validation_node -> output
    
    Returns:
        Compiled StateGraph ready to invoke
    """
    
    def ocr_node(state: ReceiptState) -> ReceiptState:
        """Extract text blocks via PaddleOCR."""
        logger.info(f"OCR Stage: Processing {state['image_path']}")
        
        ocr_blocks = run_ocr(state["image_path"])
        state["ocr_blocks"] = ocr_blocks
        
        logger.info(f"OCR Stage: Extracted {len(ocr_blocks)} blocks")
        return state
    
    def extraction_node(state: ReceiptState) -> ReceiptState:
        """Extract structured fields via Gemini."""
        logger.info("Extraction Stage: Processing with Gemini")
        
        extracted = extract_receipt(
            image_path=state["image_path"],
            ocr_blocks=state["ocr_blocks"],
        )
        state["extracted"] = extracted
        
        logger.info("Extraction Stage: Complete")
        return state
    
    def validation_node(state: ReceiptState) -> ReceiptState:
        """Validate extracted data."""
        logger.info("Validation Stage: Checking arithmetic")
        
        if not state.get("extracted"):
            state["validated"] = {
                "data": {},
                "validation_flags": ["extraction_failed"],
                "validation_passed": False,
            }
        else:
            validated = ReceiptValidator.validate(
                receipt=state["extracted"],
                image_path=state["image_path"],
            )
            state["validated"] = validated
        
        logger.info("Validation Stage: Complete")
        return state
    
    # Build graph
    graph = StateGraph(ReceiptState)
    
    graph.add_node("ocr", ocr_node)
    graph.add_node("extract", extraction_node)
    graph.add_node("validate", validation_node)
    
    # Connect nodes
    graph.add_edge("ocr", "extract")
    graph.add_edge("extract", "validate")
    
    graph.set_entry_point("ocr")
    graph.set_finish_point("validate")
    
    return graph.compile()


def run_pipeline(image_path: str) -> dict[str, Any]:
    """
    Run complete receipt extraction pipeline on a single image.
    
    Args:
        image_path: Path to receipt image
    
    Returns:
        Final ReceiptState with all stages completed
    """
    pipeline = build_pipeline()
    
    initial_state = ReceiptState(image_path=image_path)
    
    logger.info(f"Starting pipeline: {image_path}")
    result = pipeline.invoke(initial_state)
    logger.info("Pipeline complete")
    
    return result
