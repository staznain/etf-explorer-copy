"""Minimal Alpha Vantage connectivity test.

The API key is read from environment variables rather than stored or printed in
source code. This script is only intended to confirm that ETF_PROFILE requests
work before running the larger extraction pipeline."""

import os
import requests
from dotenv import load_dotenv

load_dotenv()

API_KEY = os.getenv("ALPHA_VANTAGE_API_KEY") or os.getenv("API_KEY")

if not API_KEY:
    raise RuntimeError(
        "Set ALPHA_VANTAGE_API_KEY or API_KEY in your environment before running."
    )

url = "https://www.alphavantage.co/query"

# Request one well-known ETF profile as a quick connectivity/response-shape test.
params = {
    "function": "ETF_PROFILE",
    "symbol": "VOO",
    "apikey": API_KEY
}

response = requests.get(url, params=params, timeout=30)
response.raise_for_status()
data = response.json()

print(data)