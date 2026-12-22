# StockMaster – Enterprise Inventory Management Platform

StockMaster is a full-featured, offline-first enterprise inventory management platform built with **Python 3.12+**, **FastAPI**, **SQLAlchemy 2.0**, **Pydantic v2**, **Alembic**, **Streamlit**, **Plotly**, **Pandas**, and **NumPy**.

> **Zero External API Keys Required**: Operates 100% locally using embedded SQLite (or optional local PostgreSQL), local authentication, and deterministic analytics/forecasting algorithms.

## Quick Start

```bash
pip install -r requirements.txt
cp .env.example .env
python scripts/init_db.py
uvicorn stockmaster.api.app:app --reload --port 8000
streamlit run stockmaster/frontend/app.py
```

## Architecture Overview

- `stockmaster/core/` — Configuration, security, exceptions, pagination, validators
- `stockmaster/db/` — SQLAlchemy 2.0 engine, session management, mixins, seeding
- `stockmaster/models/` — Normalized enterprise relational models
- `stockmaster/schemas/` — Pydantic v2 request/response contracts
- `stockmaster/repositories/` — Data access layer with transaction-safe queries
- `stockmaster/services/` — Business logic, valuation (FIFO & Weighted Avg), forecasting, exports
- `stockmaster/api/` — Versioned FastAPI REST API (`/api/v1`)
- `stockmaster/frontend/` — Enterprise Streamlit + Plotly dashboard
- `tests/` — Unit, API, integration, security, and end-to-end tests
