"""Legacy single-key ETF-profile extractor.

This earlier extraction script downloads ETF profile, sector, and holdings data
one symbol at a time. It is resumable, but unlike extract_all_etf_data.py it
stops when the single configured Alpha Vantage key reaches its rate limit."""

import requests
import pandas as pd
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


def is_valid_profile(data):
    """Confirm the response contains the minimum ETF profile structures required by downstream transformation."""
    return (
        isinstance(data, dict)
        and "holdings" in data
        and "sectors" in data
        and "net_assets" in data
    )


def is_rate_limited(data):
    """Detect Alpha Vantage informational responses that indicate the request quota has been reached."""
    if not isinstance(data, dict):
        return False

    return any(
        key in data
        for key in ["Information", "Note"]
    )


saved = 0
skipped = 0

# Existing profile/sector/holding files act as checkpoints so a later run can
# continue from the first missing ETF instead of redownloading the universe.
for index, symbol in enumerate(ETF_SYMBOLS, start=1):
    profile_path = f"{RAW_DIR}/{symbol.lower()}_profile.json"
    sectors_path = f"{RAW_DIR}/{symbol.lower()}_sectors.csv"
    holdings_path = f"{RAW_DIR}/{symbol.lower()}_holdings.csv"

    if (
        os.path.exists(profile_path)
        and os.path.exists(sectors_path)
        and os.path.exists(holdings_path)
    ):
        print(f"[{index}/{len(ETF_SYMBOLS)}] {symbol}: already downloaded, skipping.")
        skipped += 1
        continue

    print(f"[{index}/{len(ETF_SYMBOLS)}] Pulling {symbol} profile...")

    try:
        response = requests.get(
            URL,
            params={
                "function": "ETF_PROFILE",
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

    if not is_valid_profile(data):
        print(f"{symbol}: ETF profile was not returned. Skipping.")
        print(data)
        continue

    # Preserve the full raw JSON for reproducibility, while also saving the two
    # nested arrays as CSV files that are easier to inspect and transform.
    with open(profile_path, "w") as file:
        json.dump(data, file, indent=4)

    pd.DataFrame(data.get("sectors", [])).to_csv(
        sectors_path,
        index=False
    )

    pd.DataFrame(data.get("holdings", [])).to_csv(
        holdings_path,
        index=False
    )

    saved += 1
    print(f"{symbol}: saved.")
    time.sleep(1)

print("\nETF profile extraction finished.")
print(f"Downloaded this run: {saved}")
print(f"Already present: {skipped}")
