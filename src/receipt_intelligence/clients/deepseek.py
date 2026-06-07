"""
DeepSeek Vision API client for receipt extraction.

DeepSeek provides free tier with generous quotas for Vision API calls.
Documentation: https://platform.deepseek.com/docs
"""

import base64
import os
import time
from pathlib import Path

import requests
from dotenv import load_dotenv

# Load environment variables
load_dotenv()


def setup_deepseek() -> str:
    """
    Initialize DeepSeek API key from environment.
    
    Returns:
        API key string
    
    Raises:
        ValueError: If DEEPSEEK_API_KEY not set
    """
    api_key = os.getenv("DEEPSEEK_API_KEY")
    if not api_key:
        raise ValueError(
            "DEEPSEEK_API_KEY not found in environment. "
            "Set it in .env file or export DEEPSEEK_API_KEY=your_key"
        )
    return api_key


def call_deepseek_vision(
    image_path: str,
    prompt: str,
    max_retries: int = 3,
) -> str:
    """
    Call DeepSeek Vision API with image and prompt.
    
    Includes exponential backoff retry logic for rate limits.
    
    Args:
        image_path: Path to receipt image
        prompt: Text prompt for extraction
        max_retries: Number of retries on rate limit errors
    
    Returns:
        Model response as string
    
    Raises:
        FileNotFoundError: If image_path doesn't exist
        ValueError: If DEEPSEEK_API_KEY not set
    """
    if not Path(image_path).exists():
        raise FileNotFoundError(f"Image not found: {image_path}")
    
    # Get API key
    api_key = setup_deepseek()
    
    # Read and encode image to base64
    with open(image_path, "rb") as img_file:
        image_data = base64.standard_b64encode(img_file.read()).decode("utf-8")
    
    # Determine image format from extension
    ext = Path(image_path).suffix.lower()
    media_type_map = {
        ".jpg": "image/jpeg",
        ".jpeg": "image/jpeg",
        ".png": "image/png",
        ".gif": "image/gif",
        ".webp": "image/webp",
    }
    media_type = media_type_map.get(ext, "image/jpeg")
    
    # DeepSeek API endpoint
    url = "https://api.deepseek.com/chat/completions"
    
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }
    
    payload = {
        "model": "deepseek-vl2",  # DeepSeek's vision model
        "messages": [
            {
                "role": "user",
                "content": [
                    {
                        "type": "image_url",
                        "image_url": {
                            "url": f"data:{media_type};base64,{image_data}",
                        },
                    },
                    {
                        "type": "text",
                        "text": prompt,
                    },
                ],
            }
        ],
        "max_tokens": 1024,
    }
    
    # Call API with retries for rate limits
    for attempt in range(max_retries):
        try:
            response = requests.post(url, headers=headers, json=payload, timeout=30)
            
            # Handle rate limiting (429)
            if response.status_code == 429:
                if attempt < max_retries - 1:
                    # Exponential backoff: 2^attempt seconds
                    wait_time = 2 ** attempt
                    print(
                        f"⚠️  Rate limit hit. Retrying in {wait_time}s... "
                        f"(attempt {attempt + 1}/{max_retries})"
                    )
                    time.sleep(wait_time)
                    continue
                else:
                    raise RuntimeError(
                        f"Rate limit exceeded after {max_retries} retries: {response.text}"
                    )
            
            # Raise for other HTTP errors
            response.raise_for_status()
            
            # Extract response text
            result = response.json()
            if "choices" in result and len(result["choices"]) > 0:
                content = result["choices"][0]["message"]["content"]
                return content
            else:
                raise ValueError(f"Unexpected API response: {result}")
        
        except requests.exceptions.RequestException as e:
            if attempt < max_retries - 1:
                print(f"⚠️  API error: {e}. Retrying...")
                time.sleep(2 ** attempt)
            else:
                raise
    
    return ""
