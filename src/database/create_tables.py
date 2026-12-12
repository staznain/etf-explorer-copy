"""Create the core PostgreSQL schema for ETF Explorer.

The schema separates fund-level attributes, holdings, sectors, and ETF prices so
each table has a clear grain. Foreign keys connect child records to the ETF
symbol, while composite keys prevent duplicate time-series observations."""

import os
import psycopg2

# Local development connection used by the course project.
conn = psycopg2.connect(
        host=os.getenv("POSTGRES_HOST", "localhost"),
        port=os.getenv("POSTGRES_PORT", "5432"),
        dbname=os.getenv("POSTGRES_DB", "project_test"),
        user=os.getenv("POSTGRES_USER", "postgres"),
        password=os.getenv("POSTGRES_PASSWORD") or None
    )

cur = conn.cursor()

cur.execute("""
CREATE TABLE IF NOT EXISTS etfs (
    symbol VARCHAR(10) PRIMARY KEY,
    net_assets NUMERIC,
    expense_ratio NUMERIC,
    portfolio_turnover NUMERIC,
    dividend_yield NUMERIC,
    inception_date DATE,
    last_updated VARCHAR(50)
);
""")

cur.execute("""
CREATE TABLE IF NOT EXISTS etf_sectors (
    id SERIAL PRIMARY KEY,
    sector VARCHAR(100),
    weight NUMERIC,
    etf_symbol VARCHAR(10),
    FOREIGN KEY (etf_symbol) REFERENCES etfs(symbol)
);
""")

cur.execute("""
CREATE TABLE IF NOT EXISTS etf_holdings (
    id SERIAL PRIMARY KEY,
    symbol VARCHAR(20),
    description VARCHAR(255),
    weight NUMERIC,
    etf_symbol VARCHAR(10),
    FOREIGN KEY (etf_symbol) REFERENCES etfs(symbol)
);
""")

cur.execute("""
CREATE TABLE IF NOT EXISTS etf_prices (
    etf_symbol VARCHAR(10),
    price_date DATE,
    adjusted_close NUMERIC,
    PRIMARY KEY (etf_symbol, price_date),
    FOREIGN KEY (etf_symbol) REFERENCES etfs(symbol)
);
""")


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

cur.execute("""
CREATE INDEX IF NOT EXISTS idx_stock_prices_ticker_date
ON stock_prices (ticker, price_date);
""")

conn.commit()

cur.close()
conn.close()

print("Tables created successfully.")