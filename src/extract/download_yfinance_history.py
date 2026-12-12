"""Download daily historical prices for ETFs and their underlying constituents.

Alpha Vantage is used for ETF-specific structure, while yfinance is used here for
the much larger historical dataset. Downloads are batched and resumable because
the full constituent universe contains several thousand tickers."""

from pathlib import Path
import os
import sys
import time

import pandas as pd
import yfinance as yf

sys.path.append(os.path.dirname(os.path.dirname(__file__)))
from etf_universe import ETF_SYMBOLS

HOLDINGS_FILE = Path("data/processed/etf_holdings.csv")
OUTPUT_DIR = Path("data/yfinance_history")
BATCH_SIZE = 25
PAUSE_SECONDS = 3
MIN_BYTES_TO_KEEP = 100

OUTPUT_DIR.mkdir(parents=True, exist_ok=True)


def folder_size_bytes(path):
    """Return the total byte size of all files below a directory."""
    total = 0
    for file in path.rglob("*"):
        if file.is_file():
            total += file.stat().st_size
    return total


def human_size(num_bytes):
    """Format a byte count into a readable B/KB/MB/GB/TB string for progress reporting."""
    value = float(num_bytes)
    for unit in ["B", "KB", "MB", "GB", "TB"]:
        if value < 1024 or unit == "TB":
            return f"{value:.2f} {unit}"
        value /= 1024


def yahoo_symbol(symbol):
    """Translate source ticker conventions into the symbols expected by Yahoo Finance."""
    symbol = str(symbol).strip().upper()

    replacements = {
        "BRK.B": "BRK-B",
        "BRK/B": "BRK-B",
        "BF.B": "BF-B",
        "BF/B": "BF-B",
    }

    return replacements.get(symbol, symbol)


if not HOLDINGS_FILE.exists():
    raise FileNotFoundError(
        "data/processed/etf_holdings.csv was not found. "
        "Run transform_etf_data.py first."
    )

# Holdings provide the constituent universe. ETF symbols are added separately so
# the same downloader can also populate history for the funds themselves.
holdings = pd.read_csv(HOLDINGS_FILE)

if "symbol" not in holdings.columns:
    raise ValueError("etf_holdings.csv does not contain a symbol column.")

holding_symbols = {
    yahoo_symbol(symbol)
    for symbol in holdings["symbol"].dropna().astype(str)
    if symbol.strip().lower() not in {"", "n/a", "nan", "cash"}
}

etf_symbols = {yahoo_symbol(symbol) for symbol in ETF_SYMBOLS}

symbols = sorted(holding_symbols | etf_symbols)

print(f"ETF symbols: {len(etf_symbols)}")
print(f"Unique constituent symbols: {len(holding_symbols)}")
print(f"Total unique Yahoo tickers requested: {len(symbols)}")
print(f"Output directory: {OUTPUT_DIR}")
print()

already_complete = []
pending = []

for symbol in symbols:
    path = OUTPUT_DIR / f"{symbol.replace('/', '_')}.csv"

    if path.exists() and path.stat().st_size >= MIN_BYTES_TO_KEEP:
        already_complete.append(symbol)
    else:
        pending.append(symbol)

print(f"Already downloaded: {len(already_complete)}")
print(f"Still to download: {len(pending)}")
print(f"Current historical-data size: {human_size(folder_size_bytes(OUTPUT_DIR))}")
print()

successful = 0
failed = []

# Download in small batches to balance throughput with API/network reliability.
# Completed CSVs are excluded from pending, so rerunning only retries missing data.
for start in range(0, len(pending), BATCH_SIZE):
    batch = pending[start:start + BATCH_SIZE]
    batch_number = (start // BATCH_SIZE) + 1
    total_batches = (len(pending) + BATCH_SIZE - 1) // BATCH_SIZE

    print(
        f"Batch {batch_number}/{total_batches}: "
        f"{', '.join(batch[:5])}"
        + (" ..." if len(batch) > 5 else "")
    )

    try:
        data = yf.download(
            tickers=batch,
            period="max",
            interval="1d",
            group_by="ticker",
            auto_adjust=False,
            actions=True,
            threads=4,
            progress=False,
            timeout=30,
        )
    except Exception as error:
        print(f"  Batch download failed: {error}")
        failed.extend(batch)
        time.sleep(PAUSE_SECONDS)
        continue

    for symbol in batch:
        try:
            if len(batch) == 1:
                ticker_df = data.copy()
            elif isinstance(data.columns, pd.MultiIndex):
                top_level = set(data.columns.get_level_values(0))
                if symbol not in top_level:
                    failed.append(symbol)
                    continue
                ticker_df = data[symbol].copy()
            else:
                failed.append(symbol)
                continue

            ticker_df = ticker_df.dropna(how="all")

            if ticker_df.empty:
                failed.append(symbol)
                continue

            ticker_df = ticker_df.reset_index()

            date_column = ticker_df.columns[0]
            ticker_df = ticker_df.rename(columns={date_column: "Date"})

            ticker_df.insert(1, "Ticker", symbol)

            output_path = OUTPUT_DIR / f"{symbol.replace('/', '_')}.csv"
            ticker_df.to_csv(output_path, index=False)

            if output_path.stat().st_size < MIN_BYTES_TO_KEEP:
                output_path.unlink(missing_ok=True)
                failed.append(symbol)
                continue

            successful += 1

        except Exception as error:
            print(f"  {symbol} failed: {error}")
            failed.append(symbol)

    downloaded_total = len(already_complete) + successful
    current_size = folder_size_bytes(OUTPUT_DIR)

    print(
        f"  Saved so far: {downloaded_total}/{len(symbols)} tickers | "
        f"Folder size: {human_size(current_size)}"
    )

    time.sleep(PAUSE_SECONDS)

final_size = folder_size_bytes(OUTPUT_DIR)
final_downloaded = len([
    path for path in OUTPUT_DIR.glob("*.csv")
    if path.stat().st_size >= MIN_BYTES_TO_KEEP
])

print()
print("Historical download stopped/finished.")
print(f"Ticker CSVs present: {final_downloaded}/{len(symbols)}")
print(f"Historical-data folder size: {human_size(final_size)}")
print(f"Historical-data folder size in bytes: {final_size:,}")

one_gib = 1024 ** 3
one_gb_decimal = 1_000_000_000

print()
print(f"At least 1.00 GB decimal: {'YES' if final_size >= one_gb_decimal else 'NO'}")
print(f"At least 1.00 GiB: {'YES' if final_size >= one_gib else 'NO'}")

if failed:
    unique_failed = sorted(set(failed))
    print()
    print(f"Failed/missing tickers this run: {len(unique_failed)}")
    print(", ".join(unique_failed[:100]))
    if len(unique_failed) > 100:
        print(f"... plus {len(unique_failed) - 100} more")
    print("Rerun the same command later; completed CSVs will be skipped.")
