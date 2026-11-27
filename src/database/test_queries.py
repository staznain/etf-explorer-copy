import psycopg2

conn = psycopg2.connect(
    host="localhost",
    port="5432",
    dbname="project_test",
    user="hasnain"
)

cur = conn.cursor()

# 1. Check ETF profiles
cur.execute("""
SELECT *
FROM etfs;
""")

print("\nETFS:")
for row in cur.fetchall():
    print(row)


# 2. Check sector counts
cur.execute("""
SELECT etf_symbol, COUNT(*)
FROM etf_sectors
GROUP BY etf_symbol;
""")

print("\nSECTOR COUNTS:")
for row in cur.fetchall():
    print(row)


# 3. Top 5 holdings for each ETF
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