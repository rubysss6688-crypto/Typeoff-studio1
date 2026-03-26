import os, sys, json, requests

RELAY_BASE_URL = "https://api.gpt.ge/v1"
RELAY_API_KEY  = "sk-lUmYFkjwviDcgR4P50C81f7cDb624965Aa133c7bE6B59a4a"
MODEL = "nano-banana-2-2k"

def test_raw():
    url = f"{RELAY_BASE_URL}/images/generations"
    headers = {
        "Authorization": f"Bearer {RELAY_API_KEY}",
        "Content-Type": "application/json"
    }
    payload = {
        "model": MODEL,
        "prompt": "A simple 2D illustration of an office worker.",
        "n": 1,
        "size": "1024x1024"
    }
    
    print(f"Connecting to {url}...")
    try:
        response = requests.post(url, headers=headers, json=payload, timeout=30)
        print(f"Status Code: {response.status_code}")
        print(f"Response: {response.text}")
    except Exception as e:
        print(f"ERROR: {e}")

if __name__ == "__main__":
    test_raw()
