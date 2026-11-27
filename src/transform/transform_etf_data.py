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
    try:
        return float(value)
    except (ValueError, TypeError):
        return None


loaded_symbols = []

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

    sectors_df = pd.DataFrame(data.get("sectors", []))

    if not sectors_df.empty:
        sectors_df["weight"] = pd.to_numeric(
            sectors_df["weight"],
            errors="coerce"
        )
        sectors_df["etf_symbol"] = symbol
        all_sectors.append(sectors_df)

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
