"""Streamlit dashboard for receipt extraction."""
import streamlit as st
from pathlib import Path
import json
import pandas as pd

from receipt_intelligence.pipeline import run_pipeline

st.set_page_config(
    page_title="Receipt Intelligence Dashboard",
    page_icon="📋",
    layout="wide",
)

st.title("📋 Bilingual Receipt Intelligence System")
st.write("Upload a receipt image to extract structured data (Arabic/French/English)")

# Create tabs
tab1, tab2 = st.tabs(["📤 Live Demo", "📊 Evaluation Results"])

# ============================================================================
# TAB 1: LIVE DEMO
# ============================================================================
with tab1:
    st.header("Live Receipt Extraction Demo")
    
    # File uploader
    uploaded_file = st.file_uploader(
        "Upload a receipt image (JPG, PNG)",
        type=["jpg", "jpeg", "png"],
    )
    
    if uploaded_file is not None:
        # Display uploaded image
        col1, col2 = st.columns(2)
        
        with col1:
            st.subheader("Uploaded Receipt")
            st.image(uploaded_file, use_column_width=True)
        
        with col2:
            st.subheader("Extraction Progress")
            
            # Process image
            import tempfile
            
            with tempfile.NamedTemporaryFile(
                delete=False,
                suffix=Path(uploaded_file.name).suffix,
                dir="data/tmp",
            ) as tmp:
                tmp.write(uploaded_file.getbuffer())
                tmp_path = tmp.name
            
            progress_bar = st.progress(0)
            status = st.empty()
            
            try:
                # Run pipeline with progress tracking
                status.info("🔄 Running OCR...")
                progress_bar.progress(33)
                
                result = run_pipeline(tmp_path)
                
                status.info("🔄 Extracting with Gemini...")
                progress_bar.progress(66)
                
                extracted = result.get("extracted", {})
                validated = result.get("validated", {})
                
                status.success("✅ Extraction complete!")
                progress_bar.progress(100)
                
                # Display results
                st.subheader("📋 Extracted Data")
                
                # Header info
                col_a, col_b, col_c = st.columns(3)
                with col_a:
                    st.metric("Merchant", extracted.get("merchant_name") or "Unknown")
                with col_b:
                    st.metric("Date", extracted.get("date") or "N/A")
                with col_c:
                    st.metric("Total", f"{extracted.get('currency', '')} {extracted.get('total_ttc') or 0}")
                
                # Line items
                if extracted.get("line_items"):
                    st.subheader("📦 Line Items")
                    items_data = []
                    for item in extracted["line_items"]:
                        items_data.append({
                            "Description": item.get("description"),
                            "Qty": item.get("quantity"),
                            "Unit Price": item.get("unit_price"),
                            "Amount": item.get("amount"),
                        })
                    st.dataframe(pd.DataFrame(items_data), use_container_width=True)
                
                # Validation status
                st.subheader("✅ Validation Status")
                col_v1, col_v2, col_v3 = st.columns(3)
                
                with col_v1:
                    lang = extracted.get("language_detected", "unknown")
                    st.info(f"🌐 Language: **{lang}**")
                
                with col_v2:
                    conf = extracted.get("extraction_confidence", "low")
                    st.info(f"💪 Confidence: **{conf}**")
                
                with col_v3:
                    if validated.get("validation_passed"):
                        st.success("✅ Validation Passed")
                    else:
                        st.error("❌ Validation Failed")
                
                # Validation flags
                if validated.get("validation_flags"):
                    st.warning("⚠️ **Validation Issues:**")
                    for flag in validated["validation_flags"]:
                        st.write(f"  • {flag}")
                
                # Raw JSON
                with st.expander("📄 Raw JSON Data"):
                    st.json({
                        "extracted": extracted,
                        "validation": validated,
                    })
                
            except Exception as e:
                st.error(f"❌ Error: {str(e)}")
    
    else:
        st.info("👆 Upload a receipt image to get started!")

# ============================================================================
# TAB 2: EVALUATION RESULTS
# ============================================================================
with tab2:
    st.header("Evaluation Results")
    
    results_dir = Path("data/results")
    results_dir.mkdir(parents=True, exist_ok=True)
    
    # Check for results files
    csv_files = list(results_dir.glob("*.csv"))
    
    if csv_files:
        st.write(f"Found {len(csv_files)} evaluation result(s)")
        
        for csv_file in sorted(csv_files, reverse=True):
            with st.expander(f"📊 {csv_file.name}"):
                df = pd.read_csv(csv_file)
                st.dataframe(df, use_container_width=True)
                
                # Summary statistics
                if "validation_passed" in df.columns:
                    pass_rate = (df["validation_passed"].sum() / len(df)) * 100
                    st.metric("Validation Pass Rate", f"{pass_rate:.1f}%")
    else:
        st.info("No evaluation results yet. Run the evaluation runner to generate results.")
        st.code(
            "conda run -n receipt-intelligence python -m receipt_intelligence.eval.runner",
            language="bash",
        )

# Footer
st.divider()
st.caption(
    "Bilingual Receipt Intelligence System | "
    "PaddleOCR + Gemini 3.5-Flash | "
    "For portfolio evaluation"
)
