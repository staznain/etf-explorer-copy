"""Convert raw Alpha Vantage weekly ETF price JSON into a single time-series table.

Only valid adjusted closes are retained. Dates are parsed and sorted so later
return, volatility, Sharpe-ratio, and drawdown calculations operate on a
chronological series."""

import json
import pandas as pd
import os
import sys

sys.path.append(os.path.dirname(os.path.dirname(__file__)))
from etf_universe import ETF_SYMBOLS

os.makedirs("data/processed", exist_ok=True)

rows = []
loaded_symbols = []

# Flatten each ETF's date-keyed JSON response into one row per ETF/date pair.
for symbol in ETF_SYMBOLS:
    price_path = f"data/raw/{symbol.lower()}_weekly_prices.json"

    if not os.path.exists(price_path):
        continue

    with open(price_path, "r") as file:
        data = json.load(file)

    series = data.get("Weekly Adjusted Time Series", {})

    if not series:
        print(f"{symbol}: invalid price file, skipping.")
        continue

    print(f"Transforming weekly prices for {symbol}...")
    loaded_symbols.append(symbol)

    for date, values in series.items():
        adjusted_close = pd.to_numeric(
            values.get("5. adjusted close"),
            errors="coerce"
        )

        # Invalid numeric values are ignored rather than introducing unusable
        # observations into downstream return calculations.
        if pd.isna(adjusted_close):
            continue

        rows.append({
            "etf_symbol": symbol,
            "price_date": date,
            "adjusted_close": float(adjusted_close)
        })


prices_df = pd.DataFrame(
    rows,
    columns=["etf_symbol", "price_date", "adjusted_close"]
)

# Standardize the date type and ordering after all ETF observations are combined.
if not prices_df.empty:
    prices_df["price_date"] = pd.to_datetime(
        prices_df["price_date"]
    )

    prices_df = prices_df.sort_values(
        ["etf_symbol", "price_date"]
    )

prices_df.to_csv(
    "data/processed/etf_prices.csv",
    index=False
)

print("\nPrice transformation complete.")
print(f"ETFs transformed: {len(loaded_symbols)}")
print("Price rows:", len(prices_df))
