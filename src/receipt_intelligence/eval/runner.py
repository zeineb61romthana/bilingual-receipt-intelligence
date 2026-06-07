"""Evaluation runner for comparing extraction conditions."""
import logging
import csv
from datetime import datetime
from pathlib import Path

# Load environment variables from .env file
from dotenv import load_dotenv
load_dotenv()

from receipt_intelligence.eval.dataset import iter_receipt_samples
from receipt_intelligence.pipeline import run_pipeline
from receipt_intelligence.eval.metrics import evaluate_extraction

logger = logging.getLogger(__name__)


def run_evaluation(
    max_samples: int = 50,
    output_dir: str = "data/results",
    split: str = "test",
):
    """
    Run evaluation on CORU test set.
    
    Args:
        max_samples: Maximum number of receipts to evaluate
        output_dir: Directory to save results CSV
        split: Dataset split ("train" or "test")
    """
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    
    # Results file
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    results_file = output_dir / f"evaluation_{timestamp}.csv"
    
    logger.info(f"Starting evaluation on {split} split (max {max_samples} samples)")
    logger.info(f"Results will be saved to {results_file}")
    
    # Collect results
    results = []
    
    try:
        for idx, (image_path, metadata, ground_truth) in enumerate(
            iter_receipt_samples(split=split, max_samples=max_samples)
        ):
            if idx % 10 == 0:
                logger.info(f"Processing sample {idx}...")
            
            try:
                # Run pipeline
                extraction_result = run_pipeline(image_path)
                
                predicted = extraction_result.get("extracted", {})
                validated = extraction_result.get("validated", {})
                
                # Evaluate
                metrics = evaluate_extraction(predicted, ground_truth)
                
                # Record result
                result_row = {
                    "receipt_id": idx,
                    "image_path": image_path,
                    "predicted_merchant": predicted.get("merchant_name"),
                    "ground_truth_merchant": ground_truth.get("merchant_name"),
                    "merchant_match": metrics.get("merchant_match"),
                    "date_match": metrics.get("date_match"),
                    "total_match": metrics.get("total_match"),
                    "language_match": metrics.get("language_match"),
                    "line_items_match_rate": metrics.get("line_items_match_rate"),
                    "overall_match_rate": metrics.get("overall_match_rate"),
                    "validation_passed": validated.get("validation_passed"),
                    "validation_flags": "; ".join(validated.get("validation_flags", [])),
                    "extraction_confidence": predicted.get("extraction_confidence"),
                }
                
                results.append(result_row)
                
            except Exception as e:
                logger.error(f"Failed to process sample {idx}: {e}")
                results.append({
                    "receipt_id": idx,
                    "error": str(e),
                })
    
    except Exception as e:
        logger.error(f"Evaluation failed: {e}", exc_info=True)
    
    # Write results to CSV
    if results:
        with open(results_file, "w", newline="", encoding="utf-8") as f:
            fieldnames = results[0].keys()
            writer = csv.DictWriter(f, fieldnames=fieldnames)
            writer.writeheader()
            writer.writerows(results)
        
        logger.info(f"✅ Evaluation complete! Results saved to {results_file}")
        
        # Summary stats
        successful = sum(1 for r in results if "error" not in r)
        failed = len(results) - successful
        
        if successful > 0:
            overall_rates = [
                r.get("overall_match_rate", 0) 
                for r in results 
                if "error" not in r
            ]
            avg_match_rate = sum(overall_rates) / len(overall_rates)
            
            logger.info(f"Processed: {successful} successful, {failed} failed")
            logger.info(f"Average match rate: {avg_match_rate:.1f}%")
    
    return results_file


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    run_evaluation(max_samples=50, split="test")
