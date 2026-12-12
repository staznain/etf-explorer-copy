"""Flask REST API for ETF Explorer.

The API is the boundary between the browser and the data layer. Routes query
PostgreSQL for structured/time-series data, query Neo4j for relationship views,
calculate selected analytics, and return JSON that the frontend can render."""

from flask import Flask, jsonify, request
from flask_cors import CORS
import psycopg2
import math
import statistics
import os
import csv
from datetime import timedelta, datetime
from neo4j import GraphDatabase

app = Flask(__name__)
CORS(app)


def get_connection():
    """Open a PostgreSQL connection for a single API request."""
    return psycopg2.connect(
        host=os.getenv("POSTGRES_HOST", "localhost"),
        port=os.getenv("POSTGRES_PORT", "5432"),
        dbname=os.getenv("POSTGRES_DB", "project_test"),
        user=os.getenv("POSTGRES_USER", "postgres"),
        password=os.getenv("POSTGRES_PASSWORD") or None
    )


def get_neo4j_driver():
    """Create a Neo4j driver using environment variables with local-development defaults."""
    return GraphDatabase.driver(
        os.getenv("NEO4J_URI", "neo4j://127.0.0.1:7687"),
        auth=(
            os.getenv("NEO4J_USER", "neo4j"),
            os.getenv("NEO4J_PASSWORD", "")
        )
    )


def clean_number(value):
    """Convert database numeric values to JSON-safe floats while preserving missing values as None."""
    if value is None:
        return None

    number = float(value)

    if math.isnan(number):
        return None

    return number


def calculate_return(start_price, end_price):
    """Calculate simple percentage return while guarding against missing or zero starting prices."""
    if start_price in (None, 0) or end_price is None:
        return None

    return (end_price / start_price) - 1


@app.route("/")
def home():
    """Return a minimal health-check response so the frontend can confirm the API is running."""
    return {
        "message": "ETF API is running"
    }


# -----------------------------------
# ALL ETFS
# -----------------------------------

@app.route("/etfs")
def get_etfs():
    """Return the ETF universe with core profile fields in symbol order."""

    conn = get_connection()
    cur = conn.cursor()

    cur.execute("""
        SELECT
            symbol,
            net_assets,
            expense_ratio,
            portfolio_turnover,
            dividend_yield,
            inception_date,
            last_updated
        FROM etfs
        ORDER BY symbol;
    """)

    rows = cur.fetchall()

    etfs = []

    for row in rows:
        etfs.append({
            "symbol": row[0],
            "net_assets": clean_number(row[1]),
            "expense_ratio": clean_number(row[2]),
            "portfolio_turnover": clean_number(row[3]),
            "dividend_yield": clean_number(row[4]),
            "inception_date": str(row[5]),
            "last_updated": row[6]
        })

    cur.close()
    conn.close()

    return jsonify(etfs)


# -----------------------------------
# SINGLE ETF PROFILE
# -----------------------------------

@app.route("/etf/<symbol>")
def get_etf(symbol):
    """Return one ETF profile plus its latest stored adjusted price."""

    symbol = symbol.upper()

    conn = get_connection()
    cur = conn.cursor()

    cur.execute("""
        SELECT
            symbol,
            net_assets,
            expense_ratio,
            portfolio_turnover,
            dividend_yield,
            inception_date,
            last_updated,
            (
                SELECT adjusted_close
                FROM etf_prices
                WHERE etf_symbol = etfs.symbol
                ORDER BY price_date DESC
                LIMIT 1
            ) AS latest_price
        FROM etfs
        WHERE symbol = %s;
    """, (symbol,))

    row = cur.fetchone()

    if row is None:

        cur.close()
        conn.close()

        return jsonify({
            "error": "ETF not found"
        }), 404

    etf = {
        "symbol": row[0],
        "net_assets": clean_number(row[1]),
        "expense_ratio": clean_number(row[2]),
        "portfolio_turnover": clean_number(row[3]),
        "dividend_yield": clean_number(row[4]),
        "inception_date": str(row[5]),
        "last_updated": row[6],
        "latest_price": clean_number(row[7])
    }

    cur.close()
    conn.close()

    return jsonify(etf)


# -----------------------------------
# ETF HOLDINGS
# -----------------------------------

@app.route("/etf/<symbol>/holdings")
def get_holdings(symbol):
    """Return an ETF's holdings ordered from largest to smallest portfolio weight."""

    symbol = symbol.upper()

    conn = get_connection()
    cur = conn.cursor()

    cur.execute("""
        SELECT
            symbol,
            description,
            weight
        FROM etf_holdings
        WHERE etf_symbol = %s
        ORDER BY weight DESC
        LIMIT 10;
    """, (symbol,))

    rows = cur.fetchall()

    holdings = []

    for row in rows:
        holdings.append({
            "symbol": row[0],
            "description": row[1],
            "weight": clean_number(row[2])
        })

    cur.close()
    conn.close()

    return jsonify(holdings)


# -----------------------------------
# ETF SECTOR EXPOSURE
# -----------------------------------

@app.route("/etf/<symbol>/sectors")
def get_sectors(symbol):
    """Return an ETF's sector exposures ordered from largest to smallest weight."""

    symbol = symbol.upper()

    conn = get_connection()
    cur = conn.cursor()

    cur.execute("""
        SELECT
            sector,
            weight
        FROM etf_sectors
        WHERE etf_symbol = %s
        ORDER BY weight DESC;
    """, (symbol,))

    rows = cur.fetchall()

    sectors = []

    for row in rows:
        sectors.append({
            "sector": row[0],
            "weight": clean_number(row[1])
        })

    cur.close()
    conn.close()

    return jsonify(sectors)


# -----------------------------------
# ETF ANALYTICS
# -----------------------------------

@app.route("/etf/<symbol>/analytics")
def get_etf_analytics(symbol):
    """Calculate diversification, return, volatility, Sharpe ratio, drawdown, and five-year performance for one ETF."""

    symbol = symbol.upper()

    conn = get_connection()
    cur = conn.cursor()

    cur.execute("""
        SELECT COUNT(*)
        FROM etf_holdings
        WHERE etf_symbol = %s;
    """, (symbol,))

    holdings_count = cur.fetchone()[0]

    cur.execute("""
        SELECT COALESCE(SUM(weight), 0)
        FROM (
            SELECT weight
            FROM etf_holdings
            WHERE etf_symbol = %s
            ORDER BY weight DESC
            LIMIT 10
        ) top_holdings;
    """, (symbol,))

    top_10_concentration = clean_number(cur.fetchone()[0])

    cur.execute("""
        SELECT price_date, adjusted_close
        FROM etf_prices
        WHERE etf_symbol = %s
        ORDER BY price_date ASC;
    """, (symbol,))

    price_rows = cur.fetchall()

    cur.close()
    conn.close()

    # Convert database rows into a simple JSON-ready series before performing
    # analytics. Invalid/missing prices have already been removed by the query.
    prices = [
        {
            "date": row[0],
            "price": clean_number(row[1])
        }
        for row in price_rows
        if row[1] is not None
    ]

    if len(prices) < 2:
        return jsonify({
            "holdings_count": holdings_count,
            "top_10_concentration": top_10_concentration,
            "one_year_return": None,
            "volatility": None,
            "max_drawdown": None,
            "sharpe_ratio": None,
            "risk_free_rate": 0.04,
            "five_year_series": []
        })

    latest_date = prices[-1]["date"]
    five_year_cutoff = latest_date - timedelta(days=365 * 5)
    one_year_cutoff = latest_date - timedelta(days=365)

    five_year_prices = [
        point for point in prices
        if point["date"] >= five_year_cutoff
    ]

    one_year_prices = [
        point for point in prices
        if point["date"] >= one_year_cutoff
    ]

    one_year_return = None

    if len(one_year_prices) >= 2:
        one_year_return = calculate_return(
            one_year_prices[0]["price"],
            one_year_prices[-1]["price"]
        )

    # Weekly simple returns are the common input for both volatility and Sharpe
    # calculations. The five-year window keeps the comparison period consistent.
    weekly_returns = []

    for index in range(1, len(five_year_prices)):
        previous_price = five_year_prices[index - 1]["price"]
        current_price = five_year_prices[index]["price"]

        if previous_price not in (None, 0) and current_price is not None:
            weekly_returns.append(
                (current_price / previous_price) - 1
            )

    volatility = None
    sharpe_ratio = None
    risk_free_rate = 0.04

    if len(weekly_returns) >= 2:
        weekly_std = statistics.stdev(weekly_returns)
        annualized_return = statistics.mean(weekly_returns) * 52
        volatility = weekly_std * math.sqrt(52)

        if volatility > 0:
            sharpe_ratio = (
                annualized_return - risk_free_rate
            ) / volatility

    # Maximum drawdown is calculated by tracking the running price peak and then
    # recording the largest percentage fall from any prior peak.
    max_drawdown = None

    if five_year_prices:
        running_peak = five_year_prices[0]["price"]
        worst_drawdown = 0

        for point in five_year_prices:
            price = point["price"]

            if price > running_peak:
                running_peak = price

            drawdown = (price / running_peak) - 1

            if drawdown < worst_drawdown:
                worst_drawdown = drawdown

        max_drawdown = worst_drawdown

    five_year_series = []

    if five_year_prices:
        starting_price = five_year_prices[0]["price"]

        for point in five_year_prices:
            cumulative_return = calculate_return(
                starting_price,
                point["price"]
            )

            five_year_series.append({
                "date": str(point["date"]),
                "return": cumulative_return
            })

    return jsonify({
        "holdings_count": holdings_count,
        "top_10_concentration": top_10_concentration,
        "one_year_return": one_year_return,
        "volatility": volatility,
        "max_drawdown": max_drawdown,
        "sharpe_ratio": sharpe_ratio,
        "risk_free_rate": risk_free_rate,
        "five_year_series": five_year_series
    })


# -----------------------------------
# ETF EXPLORER / FILTERING
# -----------------------------------

@app.route("/explore")
def explore_etfs():
    """Translate structured beginner preferences into parameterized SQL filters and return matching ETFs."""

    goal = request.args.get("goal")
    risk = request.args.get("risk")
    diversification = request.args.get("diversification")
    fees = request.args.get("fees")
    income = request.args.get("income")

    selected_sectors = request.args.getlist("sector")

    max_expense_ratio = request.args.get(
        "max_expense_ratio",
        type=float
    )

    min_aum = request.args.get(
        "min_aum",
        type=float
    )

    min_dividend_yield = request.args.get(
        "min_dividend_yield",
        type=float
    )

    max_volatility = request.args.get(
        "max_volatility",
        type=float
    )

    min_holdings = request.args.get(
        "min_holdings",
        type=int
    )

    conn = get_connection()
    cur = conn.cursor()

    # The explorer query computes reusable ETF-level statistics in CTEs before
    # applying any user-selected filters. This keeps the filtering logic readable
    # and avoids duplicating the same calculations in multiple conditions.
    query = """
        WITH ranked_holdings AS (
            SELECT
                etf_symbol,
                weight,
                ROW_NUMBER() OVER (
                    PARTITION BY etf_symbol
                    ORDER BY weight DESC
                ) AS holding_rank
            FROM etf_holdings
        ),

        holding_stats AS (
            SELECT
                etf_symbol,
                COUNT(*) AS holdings_count,
                SUM(
                    CASE
                        WHEN holding_rank <= 10 THEN weight
                        ELSE 0
                    END
                ) AS top_10_concentration
            FROM ranked_holdings
            GROUP BY etf_symbol
        ),

        weekly_returns AS (
            SELECT
                etf_symbol,
                (
                    adjusted_close /
                    LAG(adjusted_close) OVER (
                        PARTITION BY etf_symbol
                        ORDER BY price_date
                    )
                ) - 1 AS weekly_return
            FROM etf_prices
        ),

        risk_stats AS (
            SELECT
                etf_symbol,
                STDDEV_SAMP(weekly_return) * SQRT(52) AS volatility
            FROM weekly_returns
            WHERE weekly_return IS NOT NULL
            GROUP BY etf_symbol
        ),

        ranked_sectors AS (
            SELECT
                etf_symbol,
                sector,
                weight,
                ROW_NUMBER() OVER (
                    PARTITION BY etf_symbol
                    ORDER BY weight DESC
                ) AS sector_rank
            FROM etf_sectors
        )

        SELECT
            e.symbol,
            e.net_assets,
            e.expense_ratio,
            e.dividend_yield,
            hs.holdings_count,
            hs.top_10_concentration,
            rs.volatility,
            top_sector.sector,
            top_sector.weight,
            (
                SELECT adjusted_close
                FROM etf_prices latest_price
                WHERE latest_price.etf_symbol = e.symbol
                ORDER BY latest_price.price_date DESC
                LIMIT 1
            ) AS latest_price
        FROM etfs e

        LEFT JOIN holding_stats hs
            ON e.symbol = hs.etf_symbol

        LEFT JOIN risk_stats rs
            ON e.symbol = rs.etf_symbol

        LEFT JOIN ranked_sectors top_sector
            ON e.symbol = top_sector.etf_symbol
            AND top_sector.sector_rank = 1

        WHERE 1=1
    """

    params = []

    # Beginner-friendly labels deliberately map to explicit quantitative rules.
    # The UI remains simple while the backend logic stays inspectable and testable.
    # Beginner-friendly goal
    if goal == "broad":
        query += """
            AND hs.holdings_count >= %s
            AND hs.top_10_concentration <= %s
        """
        params.extend([500, 0.40])

    elif goal == "income":
        query += """
            AND e.dividend_yield >= %s
        """
        params.append(0.01)

    elif goal == "stability":
        query += """
            AND rs.volatility <= %s
        """
        params.append(0.20)

    # Beginner-friendly risk
    if risk == "lower":
        query += """
            AND rs.volatility <= %s
        """
        params.append(0.18)

    elif risk == "moderate":
        query += """
            AND rs.volatility <= %s
        """
        params.append(0.25)

    elif risk == "higher":
        query += """
            AND rs.volatility >= %s
        """
        params.append(0.20)

    # Beginner-friendly diversification
    if diversification == "very":
        query += """
            AND hs.holdings_count >= %s
            AND hs.top_10_concentration <= %s
        """
        params.extend([500, 0.40])

    elif diversification == "balanced":
        query += """
            AND hs.holdings_count >= %s
            AND hs.top_10_concentration <= %s
        """
        params.extend([100, 0.50])

    elif diversification == "focused":
        query += """
            AND hs.top_10_concentration >= %s
        """
        params.append(0.40)

    # Beginner-friendly fees
    if fees == "very":
        query += """
            AND e.expense_ratio <= %s
        """
        params.append(0.001)

    elif fees == "somewhat":
        query += """
            AND e.expense_ratio <= %s
        """
        params.append(0.0025)

    # Beginner-friendly income
    if income == "prioritize":
        query += """
            AND e.dividend_yield >= %s
        """
        params.append(0.01)

    elif income == "some":
        query += """
            AND e.dividend_yield >= %s
        """
        params.append(0.005)

    # Sector choices require at least 5% exposure. EXISTS avoids duplicating ETF
    # result rows while ensuring the requested sector has meaningful weight.
    # Sector preferences
    for sector in selected_sectors:
        query += """
            AND EXISTS (
                SELECT 1
                FROM etf_sectors preferred_sector
                WHERE preferred_sector.etf_symbol = e.symbol
                AND preferred_sector.sector = %s
                AND preferred_sector.weight >= %s
            )
        """
        params.extend([sector, 0.05])

    # Advanced filters
    if max_expense_ratio is not None:
        query += """
            AND e.expense_ratio <= %s
        """
        params.append(max_expense_ratio)

    if min_aum is not None:
        query += """
            AND e.net_assets >= %s
        """
        params.append(min_aum)

    if min_dividend_yield is not None:
        query += """
            AND e.dividend_yield >= %s
        """
        params.append(min_dividend_yield)

    if max_volatility is not None:
        query += """
            AND rs.volatility <= %s
        """
        params.append(max_volatility)

    if min_holdings is not None:
        query += """
            AND hs.holdings_count >= %s
        """
        params.append(min_holdings)

    query += """
        ORDER BY e.expense_ratio ASC, e.net_assets DESC;
    """

    cur.execute(query, params)

    rows = cur.fetchall()

    results = []

    for row in rows:
        results.append({
            "symbol": row[0],
            "net_assets": clean_number(row[1]),
            "expense_ratio": clean_number(row[2]),
            "dividend_yield": clean_number(row[3]),
            "holdings_count": row[4],
            "top_10_concentration": clean_number(row[5]),
            "volatility": clean_number(row[6]),
            "top_sector": row[7],
            "top_sector_weight": clean_number(row[8]),
            "latest_price": clean_number(row[9]),
            "matched_sectors": []
        })

    if selected_sectors and results:
        symbols = [item["symbol"] for item in results]

        cur.execute("""
            SELECT
                etf_symbol,
                sector
            FROM etf_sectors
            WHERE etf_symbol = ANY(%s)
            AND sector = ANY(%s)
            AND weight >= %s;
        """, (
            symbols,
            selected_sectors,
            0.05
        ))

        matched_rows = cur.fetchall()

        matched_map = {}

        for etf_symbol, sector in matched_rows:
            matched_map.setdefault(
                etf_symbol,
                []
            ).append(sector)

        for item in results:
            item["matched_sectors"] = matched_map.get(
                item["symbol"],
                []
            )

    cur.close()
    conn.close()

    return jsonify(results)


# -----------------------------------
# AI-GUIDED ETF SEARCH
# -----------------------------------

def normalize_score(value, minimum, maximum, reverse=False):
    """Scale a metric to the 0-1 range so different ETF measures can contribute to one weighted ranking."""
    if value is None:
        return 0.5

    if maximum == minimum:
        score = 0.5
    else:
        score = (value - minimum) / (maximum - minimum)

    score = max(0, min(score, 1))

    return 1 - score if reverse else score


def parse_investment_prompt(prompt):
    """Map plain-English phrases to predefined investment intents and standardized sector names."""
    text = (prompt or "").lower()

    intents = {
        "low_fee": False,
        "diversified": False,
        "income": False,
        "low_risk": False,
        "growth": False,
        "established": False,
        "sectors": []
    }

    # Phrase matching is deterministic rather than model-driven. Each user phrase
    # maps to a financial intent that has a predefined scoring rule below.
    phrase_map = {
        "low_fee": [
            "low fee", "low fees", "cheap", "low cost",
            "low-cost", "inexpensive", "expense ratio"
        ],
        "diversified": [
            "diversified", "diversification", "broad",
            "broad market", "spread out", "many companies"
        ],
        "income": [
            "income", "dividend", "dividends",
            "yield", "cash flow"
        ],
        "low_risk": [
            "low risk", "lower risk", "safe", "stable",
            "stability", "conservative", "less volatile",
            "low volatility", "smooth"
        ],
        "growth": [
            "growth", "aggressive", "high growth",
            "upside", "higher return"
        ],
        "established": [
            "established", "large fund", "big fund",
            "popular", "well known", "liquid"
        ]
    }

    for intent, phrases in phrase_map.items():
        intents[intent] = any(
            phrase in text
            for phrase in phrases
        )

    # User vocabulary is normalized to the same sector labels stored in
    # etf_sectors so free-text prompts can be compared with database data.
    sector_terms = {
        "INFORMATION TECHNOLOGY": [
            "technology", "tech", "software", "ai", "semiconductor"
        ],
        "HEALTHCARE": [
            "healthcare", "health care", "medical", "pharma", "biotech"
        ],
        "FINANCIALS": [
            "financial", "financials", "bank", "banks", "finance"
        ],
        "CONSUMER DISCRETIONARY": [
            "consumer", "retail", "consumer discretionary"
        ],
        "ENERGY": [
            "energy", "oil", "gas", "renewable"
        ],
        "INDUSTRIALS": [
            "industrial", "industrials", "manufacturing"
        ],
        "COMMUNICATION SERVICES": [
            "communication", "communications", "media", "telecom"
        ],
        "REAL ESTATE": [
            "real estate", "reit", "property"
        ],
        "UTILITIES": [
            "utilities", "utility"
        ],
        "MATERIALS": [
            "materials", "mining", "chemicals"
        ]
    }

    for sector, terms in sector_terms.items():
        if any(term in text for term in terms):
            intents["sectors"].append(sector)

    if not any([
        intents["low_fee"],
        intents["diversified"],
        intents["income"],
        intents["low_risk"],
        intents["growth"],
        intents["established"],
        intents["sectors"]
    ]):
        intents["low_fee"] = True
        intents["diversified"] = True

    return intents


@app.route("/ai-search", methods=["POST"])
def ai_search():
    """Rank ETFs against the intents detected in a natural-language prompt; this is rule-based scoring, not an autonomous agent."""

    payload = request.get_json(silent=True) or {}
    prompt = payload.get("prompt", "").strip()

    if not prompt:
        return jsonify({
            "error": "Prompt is required"
        }), 400

    conn = get_connection()
    cur = conn.cursor()

    cur.execute("""
        WITH ranked_holdings AS (
            SELECT
                etf_symbol,
                weight,
                ROW_NUMBER() OVER (
                    PARTITION BY etf_symbol
                    ORDER BY weight DESC
                ) AS holding_rank
            FROM etf_holdings
        ),

        holding_stats AS (
            SELECT
                etf_symbol,
                COUNT(*) AS holdings_count,
                SUM(
                    CASE
                        WHEN holding_rank <= 10 THEN weight
                        ELSE 0
                    END
                ) AS top_10_concentration
            FROM ranked_holdings
            GROUP BY etf_symbol
        ),

        weekly_returns AS (
            SELECT
                etf_symbol,
                (
                    adjusted_close /
                    LAG(adjusted_close) OVER (
                        PARTITION BY etf_symbol
                        ORDER BY price_date
                    )
                ) - 1 AS weekly_return
            FROM etf_prices
        ),

        risk_stats AS (
            SELECT
                etf_symbol,
                STDDEV_SAMP(weekly_return) * SQRT(52) AS volatility
            FROM weekly_returns
            WHERE weekly_return IS NOT NULL
            GROUP BY etf_symbol
        )

        SELECT
            e.symbol,
            e.net_assets,
            e.expense_ratio,
            e.dividend_yield,
            hs.holdings_count,
            hs.top_10_concentration,
            rs.volatility
        FROM etfs e

        LEFT JOIN holding_stats hs
            ON e.symbol = hs.etf_symbol

        LEFT JOIN risk_stats rs
            ON e.symbol = rs.etf_symbol;
    """)

    rows = cur.fetchall()

    etfs = []

    for row in rows:
        etfs.append({
            "symbol": row[0],
            "net_assets": clean_number(row[1]),
            "expense_ratio": clean_number(row[2]),
            "dividend_yield": clean_number(row[3]),
            "holdings_count": row[4],
            "top_10_concentration": clean_number(row[5]),
            "volatility": clean_number(row[6]),
            "sectors": {}
        })

    cur.execute("""
        SELECT
            etf_symbol,
            sector,
            weight
        FROM etf_sectors;
    """)

    sector_rows = cur.fetchall()

    sector_map = {}

    for etf_symbol, sector, weight in sector_rows:
        sector_map.setdefault(
            etf_symbol,
            {}
        )[sector] = clean_number(weight)

    cur.close()
    conn.close()

    if not etfs:
        return jsonify({
            "error": "No ETFs are available"
        }), 404

    for etf in etfs:
        etf["sectors"] = sector_map.get(
            etf["symbol"],
            {}
        )

    symbols = {
        etf["symbol"]
        for etf in etfs
    }

    prompt_upper = prompt.upper()

    direct_symbol = next(
        (
            symbol
            for symbol in symbols
            if symbol in prompt_upper.split()
        ),
        None
    )

    if direct_symbol:
        return jsonify({
            "symbol": direct_symbol,
            "score": 1.0,
            "interpreted_intent": ["specific ticker"],
            "reason": f"You mentioned {direct_symbol} directly."
        })

    intents = parse_investment_prompt(prompt)

    numeric_fields = {
        "net_assets": [
            etf["net_assets"]
            for etf in etfs
            if etf["net_assets"] is not None
        ],
        "expense_ratio": [
            etf["expense_ratio"]
            for etf in etfs
            if etf["expense_ratio"] is not None
        ],
        "dividend_yield": [
            etf["dividend_yield"]
            for etf in etfs
            if etf["dividend_yield"] is not None
        ],
        "holdings_count": [
            etf["holdings_count"]
            for etf in etfs
            if etf["holdings_count"] is not None
        ],
        "top_10_concentration": [
            etf["top_10_concentration"]
            for etf in etfs
            if etf["top_10_concentration"] is not None
        ],
        "volatility": [
            etf["volatility"]
            for etf in etfs
            if etf["volatility"] is not None
        ]
    }

    ranges = {}

    for field, values in numeric_fields.items():
        if values:
            ranges[field] = (
                min(values),
                max(values)
            )
        else:
            ranges[field] = (
                0,
                1
            )

    # Every detected intent contributes a weighted normalized score. This allows
    # unlike metrics such as AUM, volatility, yield, and sector weight to be
    # combined without comparing their raw units directly.
    scored = []

    for etf in etfs:
        score = 0
        weight_total = 0
        reasons = []

        if intents["low_fee"]:
            metric_score = normalize_score(
                etf["expense_ratio"],
                *ranges["expense_ratio"],
                reverse=True
            )

            score += metric_score * 3
            weight_total += 3
            reasons.append("low fees")

        if intents["diversified"]:
            holdings_score = normalize_score(
                etf["holdings_count"],
                *ranges["holdings_count"]
            )

            concentration_score = normalize_score(
                etf["top_10_concentration"],
                *ranges["top_10_concentration"],
                reverse=True
            )

            score += holdings_score * 2
            score += concentration_score * 2
            weight_total += 4
            reasons.append("broad diversification")

        if intents["income"]:
            metric_score = normalize_score(
                etf["dividend_yield"],
                *ranges["dividend_yield"]
            )

            score += metric_score * 3
            weight_total += 3
            reasons.append("dividend income")

        if intents["low_risk"]:
            metric_score = normalize_score(
                etf["volatility"],
                *ranges["volatility"],
                reverse=True
            )

            score += metric_score * 3
            weight_total += 3
            reasons.append("lower volatility")

        if intents["growth"]:
            tech_weight = etf["sectors"].get(
                "INFORMATION TECHNOLOGY",
                0
            ) or 0

            score += min(tech_weight / 0.50, 1) * 2
            weight_total += 2
            reasons.append("growth-oriented exposure")

        if intents["established"]:
            metric_score = normalize_score(
                etf["net_assets"],
                *ranges["net_assets"]
            )

            score += metric_score * 2
            weight_total += 2
            reasons.append("large fund size")

        for sector in intents["sectors"]:
            sector_weight = (
                etf["sectors"].get(
                    sector,
                    0
                )
                or 0
            )

            score += min(
                sector_weight / 0.40,
                1
            ) * 4

            weight_total += 4

            if sector_weight >= 0.05:
                reasons.append(
                    sector.lower().title()
                )

        final_score = (
            score / weight_total
            if weight_total > 0
            else 0
        )

        scored.append({
            "symbol": etf["symbol"],
            "score": final_score,
            "reasons": reasons
        })

    scored.sort(
        key=lambda item: item["score"],
        reverse=True
    )

    best = scored[0]

    interpreted = []

    if intents["low_fee"]:
        interpreted.append("low fees")

    if intents["diversified"]:
        interpreted.append("diversification")

    if intents["income"]:
        interpreted.append("income")

    if intents["low_risk"]:
        interpreted.append("lower risk")

    if intents["growth"]:
        interpreted.append("growth")

    if intents["established"]:
        interpreted.append("established fund")

    interpreted.extend(
        sector.lower().title()
        for sector in intents["sectors"]
    )

    return jsonify({
        "symbol": best["symbol"],
        "score": round(
            best["score"],
            4
        ),
        "interpreted_intent": interpreted,
        "reason": (
            "Best match for "
            + ", ".join(
                interpreted
            )
            + "."
        )
    })



# -----------------------------------
# NEO4J RELATIONSHIP GRAPH
# -----------------------------------

@app.route("/graph/<symbol1>/<symbol2>")
def relationship_graph(symbol1, symbol2):
    """Read two ETFs from Neo4j and return frontend-ready graph nodes, edges, and shared-relationship flags."""

    symbol1 = symbol1.upper()
    symbol2 = symbol2.upper()

    if symbol1 == symbol2:
        return jsonify({
            "error": "Choose two different ETFs"
        }), 400

    driver = None

    try:
        driver = get_neo4j_driver()

        with driver.session(database="neo4j") as session:
            etf_records = list(session.run("""
                MATCH (e:ETF)
                WHERE e.symbol IN [$symbol1, $symbol2]
                RETURN
                    e.symbol AS symbol,
                    e.net_assets AS net_assets,
                    e.expense_ratio AS expense_ratio,
                    e.dividend_yield AS dividend_yield
            """, symbol1=symbol1, symbol2=symbol2))

            found_symbols = {
                record["symbol"]
                for record in etf_records
            }

            etf_metrics = {
                record["symbol"]: {
                    "net_assets": clean_number(record["net_assets"]),
                    "expense_ratio": clean_number(record["expense_ratio"]),
                    "dividend_yield": clean_number(record["dividend_yield"])
                }
                for record in etf_records
            }

            if symbol1 not in found_symbols or symbol2 not in found_symbols:
                return jsonify({
                    "error": (
                        "ETF graph data is missing. Run "
                        "src/database/load_neo4j.py first."
                    )
                }), 404

            graph_data = {}

            for symbol in [symbol1, symbol2]:
                holding_records = session.run("""
                    MATCH (:ETF {symbol: $symbol})-[r:HOLDS]->(s:Stock)
                    RETURN
                        s.symbol AS symbol,
                        s.description AS description,
                        r.weight AS weight
                    ORDER BY r.weight DESC
                    LIMIT 10
                """, symbol=symbol)

                holdings = [
                    {
                        "symbol": record["symbol"],
                        "description": record["description"],
                        "weight": clean_number(record["weight"])
                    }
                    for record in holding_records
                ]

                sector_records = session.run("""
                    MATCH (:ETF {symbol: $symbol})-[r:EXPOSED_TO]->(s:Sector)
                    RETURN
                        s.name AS sector,
                        r.weight AS weight
                    ORDER BY r.weight DESC
                    LIMIT 5
                """, symbol=symbol)

                sectors = [
                    {
                        "sector": record["sector"],
                        "weight": clean_number(record["weight"])
                    }
                    for record in sector_records
                ]

                graph_data[symbol] = {
                    "holdings": holdings,
                    "sectors": sectors
                }

    except Exception as error:
        return jsonify({
            "error": (
                "Could not connect to Neo4j. Make sure the apan5400 "
                "instance is running and the graph data has been loaded."
            ),
            "details": str(error)
        }), 500

    finally:
        if driver is not None:
            driver.close()

    # After querying each ETF independently, group identical stock/sector labels
    # to determine which nodes are shared by both selected funds.
    holding_etfs = {}

    for symbol in [symbol1, symbol2]:
        for holding in graph_data[symbol]["holdings"]:
            holding_etfs.setdefault(
                holding["symbol"],
                set()
            ).add(symbol)

    sector_etfs = {}

    for symbol in [symbol1, symbol2]:
        for sector in graph_data[symbol]["sectors"]:
            sector_etfs.setdefault(
                sector["sector"],
                set()
            ).add(symbol)

    nodes = [
        {
            "id": f"etf:{symbol1}",
            "label": symbol1,
            "type": "etf",
            "etfs": [symbol1],
            **etf_metrics.get(symbol1, {})
        },
        {
            "id": f"etf:{symbol2}",
            "label": symbol2,
            "type": "etf",
            "etfs": [symbol2],
            **etf_metrics.get(symbol2, {})
        }
    ]

    for stock_symbol, etfs in holding_etfs.items():
        description = None

        for etf_symbol in [symbol1, symbol2]:
            match = next(
                (
                    item
                    for item in graph_data[etf_symbol]["holdings"]
                    if item["symbol"] == stock_symbol
                ),
                None
            )

            if match and match["description"]:
                description = match["description"]
                break

        weights = {}

        for etf_symbol in [symbol1, symbol2]:
            match = next(
                (
                    item
                    for item in graph_data[etf_symbol]["holdings"]
                    if item["symbol"] == stock_symbol
                ),
                None
            )

            if match:
                weights[etf_symbol] = match["weight"]

        nodes.append({
            "id": f"stock:{stock_symbol}",
            "label": stock_symbol,
            "description": description,
            "type": "stock",
            "shared": len(etfs) == 2,
            "etfs": sorted(etfs),
            "weights": weights
        })

    for sector_name, etfs in sector_etfs.items():
        weights = {}

        for etf_symbol in [symbol1, symbol2]:
            match = next(
                (
                    item
                    for item in graph_data[etf_symbol]["sectors"]
                    if item["sector"] == sector_name
                ),
                None
            )

            if match:
                weights[etf_symbol] = match["weight"]

        nodes.append({
            "id": f"sector:{sector_name}",
            "label": sector_name,
            "type": "sector",
            "shared": len(etfs) == 2,
            "etfs": sorted(etfs),
            "weights": weights
        })

    edges = []

    for symbol in [symbol1, symbol2]:
        for holding in graph_data[symbol]["holdings"]:
            edges.append({
                "source": f"etf:{symbol}",
                "target": f"stock:{holding['symbol']}",
                "type": "holding",
                "weight": holding["weight"],
                "label": f"{symbol} holds {holding['symbol']}"
            })

        for sector in graph_data[symbol]["sectors"]:
            edges.append({
                "source": f"etf:{symbol}",
                "target": f"sector:{sector['sector']}",
                "type": "sector",
                "weight": sector["weight"],
                "label": f"{symbol} sector exposure"
            })

    return jsonify({
        "symbols": [symbol1, symbol2],
        "nodes": nodes,
        "edges": edges,
        "summary": {
            "shared_holdings": sum(
                1
                for node in nodes
                if node["type"] == "stock"
                and node.get("shared")
            ),
            "shared_sectors": sum(
                1
                for node in nodes
                if node["type"] == "sector"
                and node.get("shared")
            )
        }
    })


# -----------------------------------
# ETF COMPARISON
# -----------------------------------

@app.route("/compare/<symbol1>/<symbol2>")
def compare_etfs(symbol1, symbol2):
    """Return side-by-side ETF metrics, sectors, concentration, and shared holdings for two funds."""

    symbol1 = symbol1.upper()
    symbol2 = symbol2.upper()

    conn = get_connection()
    cur = conn.cursor()

    cur.execute("""
        SELECT
            symbol,
            net_assets,
            expense_ratio,
            dividend_yield,
            (
                SELECT adjusted_close
                FROM etf_prices
                WHERE etf_symbol = etfs.symbol
                ORDER BY price_date DESC
                LIMIT 1
            ) AS latest_price
        FROM etfs
        WHERE symbol IN (%s, %s);
    """, (symbol1, symbol2))

    profile_rows = cur.fetchall()

    profiles = {}

    for row in profile_rows:
        profiles[row[0]] = {
            "symbol": row[0],
            "net_assets": clean_number(row[1]),
            "expense_ratio": clean_number(row[2]),
            "dividend_yield": clean_number(row[3]),
            "latest_price": clean_number(row[4])
        }

    cur.execute("""
        SELECT
            etf_symbol,
            sector,
            weight
        FROM etf_sectors
        WHERE etf_symbol IN (%s, %s)
        ORDER BY sector;
    """, (symbol1, symbol2))

    sector_rows = cur.fetchall()

    sectors = {
        symbol1: {},
        symbol2: {}
    }

    for row in sector_rows:
        sectors[row[0]][row[1]] = clean_number(row[2])

    # A self-join on constituent symbol identifies holdings that appear in both
    # portfolios while preserving each ETF's individual weight.
    cur.execute("""
        SELECT
            a.symbol,
            a.description,
            a.weight,
            b.weight
        FROM etf_holdings a

        JOIN etf_holdings b
            ON a.symbol = b.symbol

        WHERE a.etf_symbol = %s
        AND b.etf_symbol = %s

        ORDER BY (a.weight + b.weight) DESC

        LIMIT 15;
    """, (symbol1, symbol2))

    shared_rows = cur.fetchall()

    shared_holdings = []

    for row in shared_rows:
        shared_holdings.append({
            "symbol": row[0],
            "description": row[1],
            f"{symbol1}_weight": clean_number(row[2]),
            f"{symbol2}_weight": clean_number(row[3])
        })

    cur.execute("""
        SELECT
            etf_symbol,
            SUM(weight)
        FROM (
            SELECT
                etf_symbol,
                weight,
                ROW_NUMBER() OVER (
                    PARTITION BY etf_symbol
                    ORDER BY weight DESC
                ) AS ranking
            FROM etf_holdings
            WHERE etf_symbol IN (%s, %s)
        ) ranked

        WHERE ranking <= 10

        GROUP BY etf_symbol;
    """, (symbol1, symbol2))

    concentration_rows = cur.fetchall()

    concentration = {}

    for row in concentration_rows:
        concentration[row[0]] = clean_number(row[1])

    cur.close()
    conn.close()

    return jsonify({
        "etfs": profiles,
        "sectors": sectors,
        "shared_holdings": shared_holdings,
        "top_10_concentration": concentration
    })


# -----------------------------------
# STOCK HISTORY
# -----------------------------------

@app.route("/stock/<symbol>/history")
def get_stock_history(symbol):
    """Return a constituent's full stored price series plus latest price and one-year return."""
    symbol = symbol.upper()

    conn = get_connection()
    cur = conn.cursor()

    cur.execute("""
        SELECT description
        FROM etf_holdings
        WHERE symbol = %s
        AND description IS NOT NULL
        AND LOWER(description) <> 'n/a'
        ORDER BY weight DESC
        LIMIT 1;
    """, (symbol,))

    name_row = cur.fetchone()
    company_name = name_row[0] if name_row else symbol

    # Prefer adjusted close when available because it reflects corporate actions;
    # fall back to raw close so usable history is not discarded unnecessarily.
    cur.execute("""
        SELECT
            price_date,
            COALESCE(adjusted_close, close) AS price
        FROM stock_prices
        WHERE ticker = %s
        AND COALESCE(adjusted_close, close) IS NOT NULL
        ORDER BY price_date ASC;
    """, (symbol,))

    price_rows = cur.fetchall()

    cur.close()
    conn.close()

    if len(price_rows) < 2:
        return jsonify({
            "error": f"Historical price data is unavailable for {symbol}."
        }), 404

    rows = [
        {
            "date": str(row[0]),
            "price": clean_number(row[1])
        }
        for row in price_rows
    ]

    latest_price = rows[-1]["price"]
    latest_date = datetime.strptime(rows[-1]["date"], "%Y-%m-%d")
    one_year_cutoff = latest_date - timedelta(days=365)

    one_year_rows = [
        row for row in rows
        if datetime.strptime(row["date"], "%Y-%m-%d") >= one_year_cutoff
    ]

    one_year_return = None

    if len(one_year_rows) >= 2:
        one_year_return = calculate_return(
            one_year_rows[0]["price"],
            one_year_rows[-1]["price"]
        )

    return jsonify({
        "symbol": symbol,
        "company_name": company_name,
        "latest_price": latest_price,
        "one_year_return": one_year_return,
        "series": rows
    })


if __name__ == "__main__":
    app.run(debug=True)
