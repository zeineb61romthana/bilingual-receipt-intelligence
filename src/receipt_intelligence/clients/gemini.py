"""Gemini 2.0 Flash VLM client for receipt extraction."""
import base64
import os
from pathlib import Path

# Load environment variables from .env file
from dotenv import load_dotenv
load_dotenv()

import google.generativeai as genai
from PIL import Image


def setup_gemini() -> None:
    """Initialize Gemini client with API key from environment."""
    api_key = os.getenv("GOOGLE_API_KEY")
    if not api_key:
        raise ValueError(
            "GOOGLE_API_KEY not set in environment. "
            "Get your key from https://ai.google.dev/ and set it in .env"
        )
    genai.configure(api_key=api_key)


def call_gemini(
    image_path: str,
    prompt: str,
    model: str = "gemini-2.0-flash",
    max_retries: int = 3,
) -> str:
    """
    Call Gemini VLM with image and prompt.
    
    Includes exponential backoff retry logic for quota limits (429 errors).
    
    Args:
        image_path: Path to receipt image
        prompt: Text prompt for extraction
        model: Model name (default: gemini-2.0-flash for better free tier quotas)
        max_retries: Number of retries on quota limit errors
    
    Returns:
        Model response as string
    
    Raises:
        FileNotFoundError: If image_path doesn't exist
        ValueError: If GOOGLE_API_KEY not set
    """
    import time
    
    if not Path(image_path).exists():
        raise FileNotFoundError(f"Image not found: {image_path}")
    
    # Ensure client is initialized
    try:
        genai.get_model(model)
    except Exception:
        setup_gemini()
    
    # Load image using PIL
    image = Image.open(image_path)
    
    # Call Gemini with retries for quota limits
    client = genai.GenerativeModel(model)
    
    for attempt in range(max_retries):
        try:
            response = client.generate_content([image, prompt])
            return response.text
        except Exception as e:
            error_str = str(e)
            
            # Check if it's a quota error (429)
            if "429" in error_str or "quota" in error_str.lower():
                if attempt < max_retries - 1:
                    # Exponential backoff: 2^attempt seconds
                    wait_time = 2 ** attempt
                    print(f"⚠️  Quota limit hit. Retrying in {wait_time}s... (attempt {attempt + 1}/{max_retries})")
                    time.sleep(wait_time)
                    continue
                else:
                    raise  # Re-raise if all retries exhausted
            else:
                # For non-quota errors, fail immediately
                raise
