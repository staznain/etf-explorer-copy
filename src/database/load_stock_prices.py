"""Bulk-load daily stock and ETF histories from yfinance CSV files into PostgreSQL.

This table contains roughly 19.4 million rows, so the loader uses execute_values
in batches instead of issuing one INSERT per observation. The composite primary
key and ON CONFLICT logic make reruns safe."""

import os
import csv
import math
from pathlib import Path

import psycopg2
from psycopg2.extras import execute_values

DATA_DIR = Path("data/yfinance_history")
BATCH_SIZE = 5000

conn = psycopg2.connect(
        host=os.getenv("POSTGRES_HOST", "localhost"),
        port=os.getenv("POSTGRES_PORT", "5432"),
        dbname=os.getenv("POSTGRES_DB", "project_test"),
        user=os.getenv("POSTGRES_USER", "postgres"),
        password=os.getenv("POSTGRES_PASSWORD") or None
    )

cur = conn.cursor()

# One observation is uniquely identified by ticker + trading date.
cur.execute("""
CREATE TABLE IF NOT EXISTS stock_prices (
    ticker VARCHAR(40),
    price_date DATE,
    open NUMERIC,
    high NUMERIC,
    low NUMERIC,
    close NUMERIC,
    adjusted_close NUMERIC,
    volume BIGINT,
    PRIMARY KEY (ticker, price_date)
);
""")

# Historical detail pages repeatedly filter by ticker and date, so an index keeps
# those lookups responsive even with millions of rows.
cur.execute("""
CREATE INDEX IF NOT EXISTS idx_stock_prices_ticker_date
ON stock_prices (ticker, price_date);
""")

conn.commit()


def clean_float(value):
    """Convert CSV text to a finite float, returning None for blanks or NaN values."""
    if value in (None, "", "nan", "NaN"):
        return None

    try:
        number = float(value)
        if math.isnan(number):
            return None
        return number
    except (TypeError, ValueError):
        return None


def clean_int(value):
    """Convert a numeric CSV field to an integer after applying the same missing-value handling."""
    number = clean_float(value)
    return int(number) if number is not None else None


def flush(rows):
    """Bulk-insert one batch of historical rows and upsert any ticker/date observations already present."""
    if not rows:
        return 0

    execute_values(
        cur,
        """
        INSERT INTO stock_prices (
            ticker,
            price_date,
            open,
            high,
            low,
            close,
            adjusted_close,
            volume
        )
        VALUES %s
        ON CONFLICT (ticker, price_date)
        DO UPDATE SET
            open = EXCLUDED.open,
            high = EXCLUDED.high,
            low = EXCLUDED.low,
            close = EXCLUDED.close,
            adjusted_close = EXCLUDED.adjusted_close,
            volume = EXCLUDED.volume;
        """,
        rows,
        page_size=BATCH_SIZE
    )

    conn.commit()
    return len(rows)


if not DATA_DIR.exists():
    raise FileNotFoundError(
        "data/yfinance_history was not found. "
        "Run the yfinance historical downloader first."
    )

files = sorted(DATA_DIR.glob("*.csv"))

print(f"Historical CSV files found: {len(files)}")

loaded_files = 0
loaded_rows = 0
failed_files = []

for index, path in enumerate(files, start=1):
    ticker = path.stem.upper()
    batch = []

    try:
        with path.open("r", encoding="utf-8", newline="") as file:
            reader = csv.DictReader(file)

            for row in reader:
                date = row.get("Date")

                if not date:
                    continue

                batch.append((
                    (row.get("Ticker") or ticker).upper(),
                    date[:10],
                    clean_float(row.get("Open")),
                    clean_float(row.get("High")),
                    clean_float(row.get("Low")),
                    clean_float(row.get("Close")),
                    clean_float(row.get("Adj Close")),
                    clean_int(row.get("Volume"))
                ))

                if len(batch) >= BATCH_SIZE:
                    loaded_rows += flush(batch)
                    batch = []

            if batch:
                loaded_rows += flush(batch)

        loaded_files += 1

        if index % 25 == 0 or index == len(files):
            print(
                f"[{index}/{len(files)}] "
                f"Loaded files: {loaded_files} | "
                f"Rows processed: {loaded_rows:,}"
            )

    except Exception as error:
        conn.rollback()
        failed_files.append((path.name, str(error)))
        print(f"{path.name} failed: {error}")

cur.execute("ANALYZE stock_prices;")
conn.commit()

cur.execute("SELECT COUNT(*) FROM stock_prices;")
final_rows = cur.fetchone()[0]

cur.execute("SELECT COUNT(DISTINCT ticker) FROM stock_prices;")
ticker_count = cur.fetchone()[0]

cur.execute("""
SELECT pg_size_pretty(pg_total_relation_size('stock_prices'));
""")
table_size = cur.fetchone()[0]

print()
print("Stock history load complete.")
print(f"Tickers in PostgreSQL: {ticker_count}")
print(f"Rows in PostgreSQL: {final_rows:,}")
print(f"stock_prices table size: {table_size}")

if failed_files:
    print(f"Files that failed: {len(failed_files)}")
    for name, error in failed_files[:20]:
        print(f"  {name}: {error}")

cur.close()
conn.close()
