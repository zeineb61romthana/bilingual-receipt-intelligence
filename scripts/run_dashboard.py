#!/usr/bin/env python
"""Run Streamlit dashboard - Fast startup version."""
import subprocess
import sys
import os
import logging

logging.basicConfig(level=logging.INFO, format='%(levelname)s: %(message)s')
logger = logging.getLogger(__name__)

if __name__ == "__main__":
    try:
        logger.info("🚀 Starting Receipt Intelligence Dashboard...")
        
        # Set environment to disable telemetry
        env = os.environ.copy()
        env["STREAMLIT_LOGGER_LEVEL"] = "error"
        env["STREAMLIT_SERVER_HEADLESS"] = "true"
        env["STREAMLIT_SERVER_PORT"] = "8501"
        
        logger.info("✓ Dashboard will open at http://localhost:8501\n")
        
        # Run streamlit
        result = subprocess.run([
            sys.executable, "-m", "streamlit", "run",
            "src/receipt_intelligence/dashboard/app.py",
            "--logger.level=error",
        ], env=env)
        
        sys.exit(result.returncode)
        
    except KeyboardInterrupt:
        logger.info("\n⏹️  Dashboard stopped")
        sys.exit(0)
    except Exception as e:
        logger.error(f"✗ Failed to start dashboard: {e}")
        sys.exit(1)
