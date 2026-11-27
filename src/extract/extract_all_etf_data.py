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


def request_alpha_vantage(params):
    response = requests.get(
        URL,
        params={
            **params,
            "apikey": API_KEY
        },
        timeout=30
    )
    response.raise_for_status()
    return response.json()


def rate_limited(data):
    return (
        isinstance(data, dict)
        and any(key in data for key in ["Information", "Note"])
    )


def profile_complete(symbol):
    return all([
        os.path.exists(f"{RAW_DIR}/{symbol.lower()}_profile.json"),
        os.path.exists(f"{RAW_DIR}/{symbol.lower()}_sectors.csv"),
        os.path.exists(f"{RAW_DIR}/{symbol.lower()}_holdings.csv")
    ])


def prices_complete(symbol):
    return os.path.exists(
        f"{RAW_DIR}/{symbol.lower()}_weekly_prices.json"
    )


def save_profile(symbol, data):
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
print()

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
        except Exception as error:
            print(f"{symbol}: profile request failed: {error}")
            continue

        if rate_limited(profile):
            print("\nAlpha Vantage rate limit reached while loading profiles.")
            print("Run this command again later. It will resume automatically.")
            break

        if (
            not isinstance(profile, dict)
            or "holdings" not in profile
            or "sectors" not in profile
        ):
            print(f"{symbol}: no valid ETF profile returned. Skipping.")
            continue

        save_profile(symbol, profile)
        print(f"  profile saved")
        time.sleep(1)

    if not has_prices:
        try:
            prices = request_alpha_vantage({
                "function": "TIME_SERIES_WEEKLY_ADJUSTED",
                "symbol": symbol
            })
        except Exception as error:
            print(f"{symbol}: price request failed: {error}")
            continue

        if rate_limited(prices):
            print("\nAlpha Vantage rate limit reached while loading prices.")
            print("Run this command again later. It will resume automatically.")
            break

        if "Weekly Adjusted Time Series" not in prices:
            print(f"{symbol}: no valid weekly price data returned. Skipping.")
            continue

        save_prices(symbol, prices)
        print(f"  weekly prices saved")
        time.sleep(1)

completed_after = sum(
    profile_complete(symbol) and prices_complete(symbol)
    for symbol in ETF_SYMBOLS
)

print()
print("ETF sync stopped/finished.")
print(f"Complete ETFs: {completed_after}/{len(ETF_SYMBOLS)}")
print(f"Remaining: {len(ETF_SYMBOLS) - completed_after}")
