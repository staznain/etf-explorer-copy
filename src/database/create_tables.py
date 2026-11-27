import psycopg2

conn = psycopg2.connect(
    host="localhost",
    port="5432",
    dbname="project_test",
    user="hasnain"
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

conn.commit()

cur.close()
conn.close()

print("Tables created successfully.")