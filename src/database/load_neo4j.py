"""Build the Neo4j relationship graph from the relational PostgreSQL source data.

PostgreSQL remains the source of truth for structured ETF data. This loader copies
only the relationship-oriented subset into Neo4j so the application can traverse
ETF -> Stock and ETF -> Sector connections directly."""

import os
import psycopg2
from neo4j import GraphDatabase

NEO4J_URI = os.getenv("NEO4J_URI", "neo4j://127.0.0.1:7687")
NEO4J_USER = os.getenv("NEO4J_USER", "neo4j")
NEO4J_PASSWORD = os.getenv("NEO4J_PASSWORD", "")


def get_postgres_connection():
    """Open the local PostgreSQL connection used to read the cleaned ETF tables."""
    return psycopg2.connect(
        host=os.getenv("POSTGRES_HOST", "localhost"),
        port=os.getenv("POSTGRES_PORT", "5432"),
        dbname=os.getenv("POSTGRES_DB", "project_test"),
        user=os.getenv("POSTGRES_USER", "postgres"),
        password=os.getenv("POSTGRES_PASSWORD") or None
    )


def read_postgres_data():
    """Read ETF profiles, holdings, and sectors from PostgreSQL into DataFrames for graph loading."""
    conn = get_postgres_connection()
    cur = conn.cursor()

    cur.execute("""
        SELECT
            symbol,
            net_assets,
            expense_ratio,
            dividend_yield
        FROM etfs
        ORDER BY symbol;
    """)

    etfs = [
        {
            "symbol": row[0],
            "net_assets": float(row[1]) if row[1] is not None else None,
            "expense_ratio": float(row[2]) if row[2] is not None else None,
            "dividend_yield": float(row[3]) if row[3] is not None else None
        }
        for row in cur.fetchall()
    ]

    cur.execute("""
        SELECT
            etf_symbol,
            symbol,
            description,
            weight
        FROM etf_holdings
        WHERE symbol IS NOT NULL
        ORDER BY etf_symbol, weight DESC;
    """)

    holdings = [
        {
            "etf_symbol": row[0],
            "symbol": row[1],
            "description": row[2],
            "weight": float(row[3]) if row[3] is not None else 0
        }
        for row in cur.fetchall()
    ]

    cur.execute("""
        SELECT
            etf_symbol,
            sector,
            weight
        FROM etf_sectors
        WHERE sector IS NOT NULL
        ORDER BY etf_symbol, weight DESC;
    """)

    sectors = [
        {
            "etf_symbol": row[0],
            "sector": row[1],
            "weight": float(row[2]) if row[2] is not None else 0
        }
        for row in cur.fetchall()
    ]

    cur.close()
    conn.close()

    return etfs, holdings, sectors


def load_neo4j():
    """Rebuild the Neo4j nodes, constraints, and weighted relationships used by the graph feature."""
    etfs, holdings, sectors = read_postgres_data()

    driver = GraphDatabase.driver(
        NEO4J_URI,
        auth=(NEO4J_USER, NEO4J_PASSWORD)
    )

    # The course project rebuilds this small relationship graph from the current
    # PostgreSQL snapshot, which avoids stale nodes or relationships between runs.
    with driver.session(database="neo4j") as session:
        session.run("MATCH (n) DETACH DELETE n")

        session.run("""
            CREATE CONSTRAINT etf_symbol_unique IF NOT EXISTS
            FOR (e:ETF)
            REQUIRE e.symbol IS UNIQUE
        """)

        session.run("""
            CREATE CONSTRAINT stock_symbol_unique IF NOT EXISTS
            FOR (s:Stock)
            REQUIRE s.symbol IS UNIQUE
        """)

        session.run("""
            CREATE CONSTRAINT sector_name_unique IF NOT EXISTS
            FOR (s:Sector)
            REQUIRE s.name IS UNIQUE
        """)

        session.run("""
            UNWIND $rows AS row
            MERGE (e:ETF {symbol: row.symbol})
            SET
                e.net_assets = row.net_assets,
                e.expense_ratio = row.expense_ratio,
                e.dividend_yield = row.dividend_yield
        """, rows=etfs)

        session.run("""
            UNWIND $rows AS row
            MATCH (e:ETF {symbol: row.etf_symbol})
            MERGE (s:Stock {symbol: row.symbol})
            SET s.description = row.description
            MERGE (e)-[r:HOLDS]->(s)
            SET r.weight = row.weight
        """, rows=holdings)

        session.run("""
            UNWIND $rows AS row
            MATCH (e:ETF {symbol: row.etf_symbol})
            MERGE (s:Sector {name: row.sector})
            MERGE (e)-[r:EXPOSED_TO]->(s)
            SET r.weight = row.weight
        """, rows=sectors)

        node_count = session.run(
            "MATCH (n) RETURN count(n) AS count"
        ).single()["count"]

        holding_count = session.run(
            "MATCH (:ETF)-[r:HOLDS]->(:Stock) RETURN count(r) AS count"
        ).single()["count"]

        sector_count = session.run(
            "MATCH (:ETF)-[r:EXPOSED_TO]->(:Sector) RETURN count(r) AS count"
        ).single()["count"]

    driver.close()

    print("Neo4j load complete.")
    print(f"Nodes: {node_count}")
    print(f"HOLD relationships: {holding_count}")
    print(f"EXPOSED_TO relationships: {sector_count}")


if __name__ == "__main__":
    load_neo4j()
