"""Exploratory yfinance fallback test using DGRW.

This script tests whether Yahoo can reproduce the same broad raw-file shapes used
by the Alpha Vantage pipeline: profile metadata, sectors, holdings, and weekly
prices. It is a development experiment rather than the production batch downloader."""

import json
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
import yfinance as yf

SYMBOL = "DGRW"
RAW_DIR = Path("data/raw")
RAW_DIR.mkdir(parents=True, exist_ok=True)


def first_existing_column(df, candidates):
    """Find the first matching column name across yfinance versions that may label the same field differently."""
    normalized = {str(col).strip().lower(): col for col in df.columns}
    for candidate in candidates:
        key = candidate.lower()
        if key in normalized:
            return normalized[key]
    return None


def epoch_to_date(value):
    """Convert a Unix timestamp to an ISO date while preserving unexpected source values for inspection."""
    if value in (None, "", "n/a"):
        return None
    try:
        return datetime.fromtimestamp(
            int(value),
            tz=timezone.utc
        ).date().isoformat()
    except (TypeError, ValueError, OSError):
        return str(value)


print(f"Downloading Yahoo/yfinance test data for {SYMBOL}...")

# yfinance exposes fund metadata and holdings through different objects, so the
# test reads both the general ticker info and the fund-specific data interface.
ticker = yf.Ticker(SYMBOL)
info = ticker.info or {}
funds = ticker.funds_data

# -----------------------
# SECTORS
# Convert Yahoo's mapping into the sector/weight row shape used by the main ETL.
# -----------------------

sector_weights = funds.sector_weightings or {}
sectors = [
    {
        "sector": str(sector).replace("_", " ").upper(),
        "weight": float(weight)
    }
    for sector, weight in sector_weights.items()
    if weight is not None
]

# -----------------------
# TOP HOLDINGS
# Column names can vary across yfinance versions, so candidate-name matching keeps
# this test resilient to minor schema differences.
# -----------------------

top = funds.top_holdings

holdings = []

if isinstance(top, pd.DataFrame) and not top.empty:
    symbol_col = first_existing_column(
        top,
        ["Symbol", "symbol", "Ticker", "ticker"]
    )
    name_col = first_existing_column(
        top,
        ["Name", "name", "Holding Name", "holdingName"]
    )
    weight_col = first_existing_column(
        top,
        [
            "Holding Percent",
            "holdingPercent",
            "Weight",
            "weight",
            "% Assets"
        ]
    )

    for index, row in top.iterrows():
        holding_symbol = (
            row.get(symbol_col)
            if symbol_col is not None
            else index
        )

        description = (
            row.get(name_col)
            if name_col is not None
            else ""
        )

        weight = (
            row.get(weight_col)
            if weight_col is not None
            else None
        )

        if pd.isna(holding_symbol):
            continue

        try:
            weight = float(weight)
        except (TypeError, ValueError):
            weight = None

        holdings.append({
            "symbol": str(holding_symbol),
            "description": (
                ""
                if pd.isna(description)
                else str(description)
            ),
            "weight": weight
        })

# -----------------------
# PROFILE
# -----------------------

profile = {
    "net_assets": info.get("totalAssets"),
    "net_expense_ratio": info.get("annualReportExpenseRatio"),
    "portfolio_turnover": info.get("annualHoldingsTurnover"),
    "dividend_yield": info.get("yield"),
    "inception_date": epoch_to_date(info.get("fundInceptionDate")),
    "last_updated": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
    "leveraged": "NO",
    "sectors": sectors,
    "holdings": holdings,
    "description": getattr(funds, "description", None)
}

with open(
    RAW_DIR / f"{SYMBOL.lower()}_profile.json",
    "w",
    encoding="utf-8"
) as file:
    json.dump(profile, file, indent=4)

pd.DataFrame(
    sectors,
    columns=["sector", "weight"]
).to_csv(
    RAW_DIR / f"{SYMBOL.lower()}_sectors.csv",
    index=False
)

pd.DataFrame(
    holdings,
    columns=["symbol", "description", "weight"]
).to_csv(
    RAW_DIR / f"{SYMBOL.lower()}_holdings.csv",
    index=False
)

# -----------------------
# WEEKLY PRICE HISTORY
# Repackage Yahoo history into the Alpha Vantage-like JSON shape expected by the
# existing weekly-price transformation script.
# -----------------------

history = ticker.history(
    period="max",
    interval="1wk",
    auto_adjust=False
)

weekly = {}

if not history.empty:
    adjusted_column = (
        "Adj Close"
        if "Adj Close" in history.columns
        else "Close"
    )

    for timestamp, row in history.iterrows():
        adjusted_close = row.get(adjusted_column)

        if pd.isna(adjusted_close):
            continue

        weekly[timestamp.date().isoformat()] = {
            "5. adjusted close": str(float(adjusted_close))
        }

with open(
    RAW_DIR / f"{SYMBOL.lower()}_weekly_prices.json",
    "w",
    encoding="utf-8"
) as file:
    json.dump(
        {"Weekly Adjusted Time Series": weekly},
        file,
        indent=4
    )

print()
print("Yahoo/yfinance test download complete.")
print(f"ETF: {SYMBOL}")
print(f"Net assets: {profile['net_assets']}")
print(f"Expense ratio: {profile['net_expense_ratio']}")
print(f"Turnover: {profile['portfolio_turnover']}")
print(f"Dividend yield: {profile['dividend_yield']}")
print(f"Inception date: {profile['inception_date']}")
print(f"Sectors: {len(sectors)}")
print(f"Holdings returned: {len(holdings)}")
print(f"Weekly price rows: {len(weekly)}")
print()
print("Files created:")
print(f"  data/raw/{SYMBOL.lower()}_profile.json")
print(f"  data/raw/{SYMBOL.lower()}_sectors.csv")
print(f"  data/raw/{SYMBOL.lower()}_holdings.csv")
print(f"  data/raw/{SYMBOL.lower()}_weekly_prices.json")
