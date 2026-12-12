"""Extract ETF structure and weekly price data from Alpha Vantage.

This script is intentionally resumable: it writes each ETF's raw response to disk
as soon as it is received and skips files that already exist on later runs. That
design matters because free-tier API limits can interrupt a full-universe pull."""

import json
import os
import sys
import time

import pandas as pd
import requests
from dotenv import load_dotenv

sys.path.append(os.path.dirname(os.path.dirname(__file__)))
from etf_universe import ETF_SYMBOLS

load_dotenv()

# API credentials stay outside source control. Multiple keys can be supplied so
# long extraction jobs can rotate when one key reaches its request limit.

single_key = (
    os.getenv("ALPHA_VANTAGE_API_KEY")
    or os.getenv("API_KEY")
)

multi_key_value = os.getenv("ALPHA_VANTAGE_API_KEYS", "")

API_KEYS = [
    key.strip()
    for key in multi_key_value.split(",")
    if key.strip()
]

if single_key and single_key not in API_KEYS:
    API_KEYS.insert(0, single_key)

if not API_KEYS:
    raise RuntimeError(
        "Set ALPHA_VANTAGE_API_KEY or ALPHA_VANTAGE_API_KEYS before running."
    )

URL = "https://www.alphavantage.co/query"
RAW_DIR = "data/raw"

os.makedirs(RAW_DIR, exist_ok=True)

current_key_index = 0


def rate_limited(data):
    """Return True when Alpha Vantage responds with a rate-limit message instead of market data."""
    return (
        isinstance(data, dict)
        and any(key in data for key in ["Information", "Note"])
    )


def request_alpha_vantage(params):
    """Call Alpha Vantage with the active API key and rotate keys when a rate limit is reached."""
    global current_key_index

    while current_key_index < len(API_KEYS):
        response = requests.get(
            URL,
            params={
                **params,
                "apikey": API_KEYS[current_key_index]
            },
            timeout=30
        )
        response.raise_for_status()
        data = response.json()

        if not rate_limited(data):
            return data

        print(
            f"  API key {current_key_index + 1}/{len(API_KEYS)} "
            "hit its rate limit. Switching keys..."
        )
        current_key_index += 1
        time.sleep(1)

    raise RuntimeError(
        "All configured Alpha Vantage API keys have hit their rate limits."
    )


def profile_complete(symbol):
    """Check whether all three raw ETF-profile outputs already exist for a symbol."""
    return all([
        os.path.exists(f"{RAW_DIR}/{symbol.lower()}_profile.json"),
        os.path.exists(f"{RAW_DIR}/{symbol.lower()}_sectors.csv"),
        os.path.exists(f"{RAW_DIR}/{symbol.lower()}_holdings.csv")
    ])


def prices_complete(symbol):
    """Check whether the raw weekly-price response already exists for a symbol."""
    return os.path.exists(
        f"{RAW_DIR}/{symbol.lower()}_weekly_prices.json"
    )


def save_profile(symbol, data):
    """Persist the raw profile JSON plus normalized sector and holding CSV extracts."""
    with open(
        f"{RAW_DIR}/{symbol.lower()}_profile.json",
        "w"
    ) as file:
        json.dump(data, file, indent=4)

    pd.DataFrame(
        data.get("sectors", [])
    ).to_csv(
        f"{RAW_DIR}/{symbol.lower()}_sectors.csv",
        index=False
    )

    pd.DataFrame(
        data.get("holdings", [])
    ).to_csv(
        f"{RAW_DIR}/{symbol.lower()}_holdings.csv",
        index=False
    )


def save_prices(symbol, data):
    """Persist the weekly adjusted price response exactly as returned by the API."""
    with open(
        f"{RAW_DIR}/{symbol.lower()}_weekly_prices.json",
        "w"
    ) as file:
        json.dump(data, file, indent=4)


completed_before = sum(
    profile_complete(symbol) and prices_complete(symbol)
    for symbol in ETF_SYMBOLS
)

print(f"ETF universe: {len(ETF_SYMBOLS)}")
print(f"Already complete: {completed_before}")
print(f"API keys available: {len(API_KEYS)}")
print()

stopped_for_limits = False

# Process the universe one ETF at a time. Existing raw files are treated as a
# checkpoint, which makes the extraction safe to resume after a rate-limit stop.
for index, symbol in enumerate(ETF_SYMBOLS, start=1):
    has_profile = profile_complete(symbol)
    has_prices = prices_complete(symbol)

    if has_profile and has_prices:
        print(
            f"[{index}/{len(ETF_SYMBOLS)}] "
            f"{symbol}: complete, skipping."
        )
        continue

    print(
        f"[{index}/{len(ETF_SYMBOLS)}] "
        f"Syncing {symbol}..."
    )

    if not has_profile:
        try:
            profile = request_alpha_vantage({
                "function": "ETF_PROFILE",
                "symbol": symbol
            })
        except RuntimeError as error:
            print(f"\n{error}")
            stopped_for_limits = True
            break
        except Exception as error:
            print(f"{symbol}: profile request failed: {error}")
            continue

        if (
            not isinstance(profile, dict)
            or "holdings" not in profile
            or "sectors" not in profile
        ):
            print(f"{symbol}: no valid ETF profile returned. Skipping.")
            continue

        save_profile(symbol, profile)
        print(
            f"  profile saved using API key "
            f"{current_key_index + 1}/{len(API_KEYS)}"
        )
        time.sleep(1)

    if not has_prices:
        try:
            prices = request_alpha_vantage({
                "function": "TIME_SERIES_WEEKLY_ADJUSTED",
                "symbol": symbol
            })
        except RuntimeError as error:
            print(f"\n{error}")
            stopped_for_limits = True
            break
        except Exception as error:
            print(f"{symbol}: price request failed: {error}")
            continue

        if "Weekly Adjusted Time Series" not in prices:
            print(f"{symbol}: no valid weekly price data returned. Skipping.")
            continue

        save_prices(symbol, prices)
        print(
            f"  weekly prices saved using API key "
            f"{current_key_index + 1}/{len(API_KEYS)}"
        )
        time.sleep(1)


completed_after = sum(
    profile_complete(symbol) and prices_complete(symbol)
    for symbol in ETF_SYMBOLS
)

print()
print("ETF sync stopped/finished.")
print(f"Complete ETFs: {completed_after}/{len(ETF_SYMBOLS)}")
print(f"Remaining: {len(ETF_SYMBOLS) - completed_after}")

if stopped_for_limits:
    print(
        "All configured keys are exhausted. "
        "Run again after one or more keys reset."
    )
