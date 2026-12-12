# ETF Explorer

ETF Explorer is a beginner-friendly ETF education and exploration platform built for Columbia University APAN 5400.

The project combines the main course tools into one end-to-end application:

- **Pandas / Python ETL** for cleaning and transforming ETF, holdings, sector, and price data
- **PostgreSQL** for relational storage, filtering, joins, and historical price queries
- **Neo4j** for ETF-to-stock and ETF-to-sector relationship modeling
- **Flask** for the REST API connecting the databases to the frontend
- **JavaScript / HTML / CSS** for the interactive application
- **Lovable.dev** was used to accelerate frontend layout and styling; backend logic, ETL, SQL, analytics, search rules, and graph logic were implemented separately

## Main application features

- Natural-language ETF search using rule-based intent mapping and weighted scoring
- Beginner-friendly ETF filtering by risk, diversification, fees, income, and sector exposure
- ETF detail pages with holdings, sectors, and analytics
- ETF comparison with shared holdings
- Neo4j relationship graph
- Stock-level historical price drill-down

## Project structure

```
src/
  extract/      # Alpha Vantage and yfinance data collection
  transform/    # Pandas cleaning and transformation
  database/     # PostgreSQL schema/loaders and Neo4j loader
  api/          # Flask REST API

frontend/       # HTML, CSS, and JavaScript application
```

The source code is commented around the main course concepts and non-obvious implementation choices, including ETL decisions, SQL logic, analytics calculations, Neo4j relationships, API flow, and frontend-to-backend integration.

## Environment variables

Copy `.env.example` to `.env` and provide your own credentials.

```
ALPHA_VANTAGE_API_KEY=
POSTGRES_HOST=localhost
POSTGRES_PORT=5432
POSTGRES_DB=project_test
POSTGRES_USER=postgres
POSTGRES_PASSWORD=
NEO4J_URI=neo4j://127.0.0.1:7687
NEO4J_USER=neo4j
NEO4J_PASSWORD=
```

## Run locally

Install dependencies:

```bash
pip install -r requirements.txt
```

Start the Flask backend:

```bash
python src/api/app.py
```

Serve the frontend:

```bash
python -m http.server 8000 --directory frontend
```

Then open:

```
http://127.0.0.1:8000
```

PostgreSQL and Neo4j must also be running locally with the environment variables above configured.

## Data

Large raw and historical data files are intentionally excluded from this public submission repository. The extraction and transformation scripts used to generate them are included.
