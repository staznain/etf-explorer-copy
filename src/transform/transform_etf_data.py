"""Transform raw Alpha Vantage ETF profiles into consistent processed tables.

The raw API response mixes fund-level fields, sector arrays, and holding arrays.
This script separates those structures, coerces numeric fields, adds join keys,
and writes clean CSV checkpoints for the database-loading stage."""

import json
import pandas as pd
import os
import sys

sys.path.append(os.path.dirname(os.path.dirname(__file__)))
from etf_universe import ETF_SYMBOLS

os.makedirs("data/processed", exist_ok=True)

all_profiles = []
all_sectors = []
all_holdings = []


def safe_float(value):
    """Convert an API value to float when possible; return None so invalid values can become SQL NULLs."""
    try:
        return float(value)
    except (ValueError, TypeError):
        return None


loaded_symbols = []

# Build one combined profile, sector, and holdings dataset from the per-ETF raw
# files. Missing files are skipped rather than stopping the entire transformation.
for symbol in ETF_SYMBOLS:
    profile_path = f"data/raw/{symbol.lower()}_profile.json"

    if not os.path.exists(profile_path):
        continue

    with open(profile_path, "r") as file:
        data = json.load(file)

    if "holdings" not in data or "sectors" not in data:
        print(f"{symbol}: invalid profile file, skipping.")
        continue

    print(f"Transforming {symbol}...")
    loaded_symbols.append(symbol)

    all_profiles.append({
        "symbol": symbol,
        "net_assets": safe_float(data.get("net_assets")),
        "expense_ratio": safe_float(data.get("net_expense_ratio")),
        "portfolio_turnover": safe_float(data.get("portfolio_turnover")),
        "dividend_yield": safe_float(data.get("dividend_yield")),
        "inception_date": data.get("inception_date"),
        "last_updated": data.get("last_updated")
    })

    # Sector weights arrive as strings in some responses, so they are explicitly
    # coerced to numeric values before storage.
    sectors_df = pd.DataFrame(data.get("sectors", []))

    if not sectors_df.empty:
        sectors_df["weight"] = pd.to_numeric(
            sectors_df["weight"],
            errors="coerce"
        )
        sectors_df["etf_symbol"] = symbol
        all_sectors.append(sectors_df)

    # etf_symbol is added as the parent key that links every holding back to its
    # fund. Placeholder "n/a" securities are removed because they cannot be used
    # for ticker-level joins or historical-price drill-down.
    holdings_df = pd.DataFrame(data.get("holdings", []))

    if not holdings_df.empty:
        holdings_df["weight"] = pd.to_numeric(
            holdings_df["weight"],
            errors="coerce"
        )
        holdings_df["etf_symbol"] = symbol

        if "symbol" in holdings_df.columns:
            holdings_df = holdings_df[
                holdings_df["symbol"].astype(str).str.lower() != "n/a"
            ]

        all_holdings.append(holdings_df)


profiles_df = pd.DataFrame(all_profiles)

sectors_df = (
    pd.concat(all_sectors, ignore_index=True)
    if all_sectors
    else pd.DataFrame(columns=["sector", "weight", "etf_symbol"])
)

holdings_df = (
    pd.concat(all_holdings, ignore_index=True)
    if all_holdings
    else pd.DataFrame(columns=["symbol", "description", "weight", "etf_symbol"])
)

# The processed CSVs form an inspectable checkpoint between ETL and PostgreSQL.
# This avoids having to call the external API again when only the database changes.
profiles_df.to_csv(
    "data/processed/etf_profiles.csv",
    index=False
)

sectors_df.to_csv(
    "data/processed/etf_sectors.csv",
    index=False
)

holdings_df.to_csv(
    "data/processed/etf_holdings.csv",
    index=False
)

print("\nETF transformation complete.")
print(f"ETFs transformed: {len(loaded_symbols)}")
print("Sector rows:", len(sectors_df))
print("Holding rows:", len(holdings_df))
