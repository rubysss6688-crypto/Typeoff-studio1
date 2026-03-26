import os, sys, json
from openai import OpenAI

RELAY_BASE_URL = "https://api.gpt.ge/v1"
RELAY_API_KEY  = "sk-lUmYFkjwviDcgR4P50C81f7cDb624965Aa133c7bE6B59a4a"
MODEL = "nano-banana-2-2k"

client = OpenAI(api_key=RELAY_API_KEY, base_url=RELAY_BASE_URL, timeout=30.0)
try:
    print(f"Testing model: {MODEL}...")
    res = client.images.generate(
        model=MODEL,
        prompt="A single professional office worker using voice input, 2D flat illustration.",
        size="1024x1024",
        n=1
    )
    print("SUCCESS!")
    print(res.data[0].url)
except Exception as e:
    print(f"FAILED: {type(e).__name__}: {e}")
