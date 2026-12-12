"""Load processed ETF profile, sector, holding, and weekly-price data into PostgreSQL.

Fund profiles and prices use upserts so the loader can be rerun safely. Sectors
and holdings are fully refreshed because their source files represent the latest
complete snapshot for each ETF."""

import os
import pandas as pd
import psycopg2

conn = psycopg2.connect(
        host=os.getenv("POSTGRES_HOST", "localhost"),
        port=os.getenv("POSTGRES_PORT", "5432"),
        dbname=os.getenv("POSTGRES_DB", "project_test"),
        user=os.getenv("POSTGRES_USER", "postgres"),
        password=os.getenv("POSTGRES_PASSWORD") or None
    )

cur = conn.cursor()

# -----------------------
# LOAD ETF PROFILES
# One row per ETF. ON CONFLICT keeps this stage idempotent: an existing symbol is
# updated instead of duplicated when the loader is rerun.
# -----------------------

profiles_df = pd.read_csv("data/processed/etf_profiles.csv")

for _, row in profiles_df.iterrows():

    cur.execute("""
        INSERT INTO etfs (
            symbol,
            net_assets,
            expense_ratio,
            portfolio_turnover,
            dividend_yield,
            inception_date,
            last_updated
        )
        VALUES (%s, %s, %s, %s, %s, %s, %s)
        ON CONFLICT (symbol)
        DO UPDATE SET
            net_assets = EXCLUDED.net_assets,
            expense_ratio = EXCLUDED.expense_ratio,
            portfolio_turnover = EXCLUDED.portfolio_turnover,
            dividend_yield = EXCLUDED.dividend_yield,
            inception_date = EXCLUDED.inception_date,
            last_updated = EXCLUDED.last_updated;
    """, (
        row["symbol"],
        row["net_assets"],
        row["expense_ratio"],
        row["portfolio_turnover"],
        row["dividend_yield"],
        row["inception_date"],
        row["last_updated"]
    ))


# -----------------------
# LOAD ETF SECTORS
# Sector rows represent a snapshot, so the table is cleared and rebuilt from the
# processed file rather than trying to reconcile old and new exposure rows.
# -----------------------

sectors_df = pd.read_csv("data/processed/etf_sectors.csv")

cur.execute("DELETE FROM etf_sectors;")

for _, row in sectors_df.iterrows():

    cur.execute("""
        INSERT INTO etf_sectors (
            sector,
            weight,
            etf_symbol
        )
        VALUES (%s, %s, %s);
    """, (
        row["sector"],
        row["weight"],
        row["etf_symbol"]
    ))


# -----------------------
# LOAD ETF HOLDINGS
# Holdings are also refreshed as a snapshot. Each row carries etf_symbol so it
# can be joined back to its parent fund.
# -----------------------

holdings_df = pd.read_csv("data/processed/etf_holdings.csv")

cur.execute("DELETE FROM etf_holdings;")

for _, row in holdings_df.iterrows():

    cur.execute("""
        INSERT INTO etf_holdings (
            symbol,
            description,
            weight,
            etf_symbol
        )
        VALUES (%s, %s, %s, %s);
    """, (
        row["symbol"],
        row["description"],
        row["weight"],
        row["etf_symbol"]
    ))


# -----------------------
# LOAD ETF PRICES
# ETF symbol + date is unique. Upserts allow revised adjusted-close values to be
# loaded without creating duplicate observations.
# -----------------------

prices_df = pd.read_csv("data/processed/etf_prices.csv")

for _, row in prices_df.iterrows():

    cur.execute("""
        INSERT INTO etf_prices (
            etf_symbol,
            price_date,
            adjusted_close
        )
        VALUES (%s, %s, %s)
        ON CONFLICT (etf_symbol, price_date)
        DO UPDATE SET adjusted_close = EXCLUDED.adjusted_close;
    """, (
        row["etf_symbol"],
        row["price_date"],
        row["adjusted_close"]
    ))


conn.commit()

cur.close()
conn.close()

print("Data loaded successfully.")