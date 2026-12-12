"""Legacy single-key weekly ETF price extractor.

The script requests Alpha Vantage weekly adjusted prices for the shared ETF
universe, writes each raw JSON response separately, and skips symbols already
downloaded so interrupted runs can resume."""

import requests
import json
import os
import sys
import time
from dotenv import load_dotenv

sys.path.append(os.path.dirname(os.path.dirname(__file__)))
from etf_universe import ETF_SYMBOLS

load_dotenv()

API_KEY = (
    os.getenv("ALPHA_VANTAGE_API_KEY")
    or os.getenv("API_KEY")
)

if not API_KEY:
    raise RuntimeError(
        "ALPHA_VANTAGE_API_KEY is missing from your .env file."
    )

URL = "https://www.alphavantage.co/query"
RAW_DIR = "data/raw"

os.makedirs(RAW_DIR, exist_ok=True)


def is_rate_limited(data):
    """Detect Alpha Vantage quota messages so the script stops cleanly instead of saving them as price data."""
    if not isinstance(data, dict):
        return False

    return any(
        key in data
        for key in ["Information", "Note"]
    )


saved = 0
skipped = 0

# Per-symbol files serve as extraction checkpoints and prevent duplicate API calls.
for index, symbol in enumerate(ETF_SYMBOLS, start=1):
    output_path = f"{RAW_DIR}/{symbol.lower()}_weekly_prices.json"

    if os.path.exists(output_path):
        print(f"[{index}/{len(ETF_SYMBOLS)}] {symbol}: prices already downloaded, skipping.")
        skipped += 1
        continue

    print(f"[{index}/{len(ETF_SYMBOLS)}] Pulling weekly prices for {symbol}...")

    try:
        response = requests.get(
            URL,
            params={
                "function": "TIME_SERIES_WEEKLY_ADJUSTED",
                "symbol": symbol,
                "apikey": API_KEY
            },
            timeout=30
        )
        response.raise_for_status()
        data = response.json()

    except Exception as error:
        print(f"{symbol}: request failed: {error}")
        continue

    if is_rate_limited(data):
        print("\nAlpha Vantage rate limit reached.")
        print("Run this same command again later. Existing files will be skipped automatically.")
        break

    # Validate the expected response key before writing the raw file; error or
    # informational API payloads should never enter the price transformation step.
    if "Weekly Adjusted Time Series" not in data:
        print(f"{symbol}: weekly price data was not returned. Skipping.")
        print(data)
        continue

    with open(output_path, "w") as file:
        json.dump(data, file, indent=4)

    saved += 1
    print(f"{symbol}: prices saved.")
    time.sleep(1)

print("\nPrice extraction finished.")
print(f"Downloaded this run: {saved}")
print(f"Already present: {skipped}")
