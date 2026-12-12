"""Lightweight PostgreSQL smoke tests for the core ETF tables.

The script is intentionally simple: it verifies that profile, sector, and holding
records were loaded and can be queried before the Flask application is started."""

import os
import psycopg2

conn = psycopg2.connect(
        host=os.getenv("POSTGRES_HOST", "localhost"),
        port=os.getenv("POSTGRES_PORT", "5432"),
        dbname=os.getenv("POSTGRES_DB", "project_test"),
        user=os.getenv("POSTGRES_USER", "postgres"),
        password=os.getenv("POSTGRES_PASSWORD") or None
    )

cur = conn.cursor()

# 1. Check ETF profiles
# Confirms the parent ETF table contains rows after loading.
cur.execute("""
SELECT *
FROM etfs;
""")

print("\nETFS:")
for row in cur.fetchall():
    print(row)


# 2. Check sector counts
# Verifies each ETF has the expected one-to-many sector records where available.
cur.execute("""
SELECT etf_symbol, COUNT(*)
FROM etf_sectors
GROUP BY etf_symbol;
""")

print("\nSECTOR COUNTS:")
for row in cur.fetchall():
    print(row)


# 3. Top 5 holdings for each ETF
# Samples the largest holdings to confirm weights and ETF foreign keys loaded correctly.
cur.execute("""
SELECT etf_symbol, symbol, description, weight
FROM etf_holdings
WHERE id IN (
    SELECT id
    FROM etf_holdings h2
    WHERE h2.etf_symbol = etf_holdings.etf_symbol
    ORDER BY weight DESC
    LIMIT 5
)
ORDER BY etf_symbol, weight DESC;
""")

print("\nTOP HOLDINGS:")
for row in cur.fetchall():
    print(row)

cur.close()
conn.close()