"""Standalone SQL examples used to validate and demonstrate the relational design.

These queries exercise common application questions such as fees, AUM, sector
exposure, holdings overlap, unique holdings, and portfolio concentration."""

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


# 1. LOWEST EXPENSE RATIO
# Demonstrates sorting a fund-level metric directly from the etfs table.
print("\n1. LOWEST EXPENSE RATIO")

cur.execute("""
SELECT symbol, expense_ratio
FROM etfs
ORDER BY expense_ratio ASC;
""")

for row in cur.fetchall():
    print(row)


# 2. LARGEST AUM
print("\n2. LARGEST AUM")

cur.execute("""
SELECT symbol, net_assets
FROM etfs
ORDER BY net_assets DESC;
""")

for row in cur.fetchall():
    print(row)


# 3. HIGHEST DIVIDEND YIELD
print("\n3. HIGHEST DIVIDEND YIELD")

cur.execute("""
SELECT symbol, dividend_yield
FROM etfs
ORDER BY dividend_yield DESC;
""")

for row in cur.fetchall():
    print(row)


# 4. TECHNOLOGY EXPOSURE
# Filters the one-to-many sector table to compare technology weights across ETFs.
print("\n4. TECHNOLOGY EXPOSURE")

cur.execute("""
SELECT etf_symbol, weight
FROM etf_sectors
WHERE sector = 'INFORMATION TECHNOLOGY'
ORDER BY weight ASC;
""")

for row in cur.fetchall():
    print(row)


# 5. TOP 10 HOLDINGS FOR VOO
print("\n5. TOP 10 HOLDINGS FOR VOO")

cur.execute("""
SELECT symbol, description, weight
FROM etf_holdings
WHERE etf_symbol = 'VOO'
ORDER BY weight DESC
LIMIT 10;
""")

for row in cur.fetchall():
    print(row)


# 6. TOP 10 HOLDINGS FOR QQQ
print("\n6. TOP 10 HOLDINGS FOR QQQ")

cur.execute("""
SELECT symbol, description, weight
FROM etf_holdings
WHERE etf_symbol = 'QQQ'
ORDER BY weight DESC
LIMIT 10;
""")

for row in cur.fetchall():
    print(row)


# 7. SHARED HOLDINGS BETWEEN VOO AND QQQ
# Self-join on constituent symbol to find securities owned by both portfolios.
print("\n7. SHARED HOLDINGS BETWEEN VOO AND QQQ")

cur.execute("""
SELECT
    a.symbol,
    a.weight AS voo_weight,
    b.weight AS qqq_weight
FROM etf_holdings a
JOIN etf_holdings b
    ON a.symbol = b.symbol
WHERE a.etf_symbol = 'VOO'
AND b.etf_symbol = 'QQQ'
ORDER BY (a.weight + b.weight) DESC
LIMIT 20;
""")

for row in cur.fetchall():
    print(row)


# 8. HOLDINGS UNIQUE TO VOO
# NOT IN removes any constituent also present in QQQ, leaving VOO-only holdings.
print("\n8. HOLDINGS UNIQUE TO VOO")

cur.execute("""
SELECT symbol, description, weight
FROM etf_holdings
WHERE etf_symbol = 'VOO'
AND symbol NOT IN (
    SELECT symbol
    FROM etf_holdings
    WHERE etf_symbol = 'QQQ'
)
ORDER BY weight DESC
LIMIT 20;
""")

for row in cur.fetchall():
    print(row)


# 9. WHICH ETFS CONTAIN NVIDIA
print("\n9. WHICH ETFS CONTAIN NVIDIA")

cur.execute("""
SELECT etf_symbol, weight
FROM etf_holdings
WHERE symbol = 'NVDA'
ORDER BY weight DESC;
""")

for row in cur.fetchall():
    print(row)


# 10. TOP 10 HOLDINGS CONCENTRATION
# ROW_NUMBER ranks holdings within each ETF before summing the ten largest weights.
print("\n10. TOP 10 HOLDINGS CONCENTRATION")

cur.execute("""
SELECT
    etf_symbol,
    SUM(weight) AS top_10_concentration
FROM (
    SELECT
        etf_symbol,
        weight,
        ROW_NUMBER() OVER (
            PARTITION BY etf_symbol
            ORDER BY weight DESC
        ) AS rank
    FROM etf_holdings
) ranked
WHERE rank <= 10
GROUP BY etf_symbol
ORDER BY top_10_concentration DESC;
""")

for row in cur.fetchall():
    print(row)


cur.close()
conn.close()