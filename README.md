# ETF Explorer Copy

Public copy of the ETF Explorer data engineering term project.

This repository contains the application source code, ETL pipeline, PostgreSQL integration, Neo4j graph integration, and frontend used for project review and presentation preparation.

## Architecture

Alpha Vantage API -> Python/Pandas ETL -> PostgreSQL + Neo4j -> Flask API -> HTML/CSS/JavaScript frontend.

## Security

API keys and local credentials are intentionally excluded. Copy `.env.example` to `.env` and add your own credentials before running extraction scripts.
