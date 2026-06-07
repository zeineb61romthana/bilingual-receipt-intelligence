"""Gemini 2.0 Flash VLM client for receipt extraction."""
import base64
import os
from pathlib import Path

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
    model: str = "gemini-3.5-flash",
) -> str:
    """
    Call Gemini VLM with image and prompt.
    
    Args:
        image_path: Path to receipt image
        prompt: Text prompt for extraction
        model: Model name (default: gemini-2.0-flash)
    
    Returns:
        Model response as string
    
    Raises:
        FileNotFoundError: If image_path doesn't exist
        ValueError: If GOOGLE_API_KEY not set
    """
    if not Path(image_path).exists():
        raise FileNotFoundError(f"Image not found: {image_path}")
    
    # Ensure client is initialized
    try:
        genai.get_model(model)
    except Exception:
        setup_gemini()
    
    # Load image using PIL
    image = Image.open(image_path)
    
    # Call Gemini with image and text
    client = genai.GenerativeModel(model)
    response = client.generate_content([image, prompt])
    
    return response.text
