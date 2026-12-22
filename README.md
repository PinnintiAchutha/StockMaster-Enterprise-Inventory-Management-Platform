# StockMaster – Enterprise Inventory Management Platform

StockMaster is a commercial-quality, offline-first **Enterprise Inventory Management Platform** built with **Python 3.12+**, **FastAPI**, **SQLAlchemy 2.0**, **Pydantic v2**, **Alembic**, **Streamlit**, **Plotly**, **Pandas**, and **NumPy**.

> **100% Offline & Zero External API Keys**: StockMaster runs completely locally with embedded SQLite (or optional local PostgreSQL), local bcrypt/JWT authentication, local deterministic forecasting & intelligence algorithms, and local PDF/Excel/CSV/JSON reporting.

## Key Capabilities

- **40+ Enterprise Modules**: Products, Categories, Brands, Suppliers, Customers, Multi-Warehouse & Multi-Branch, Zones/Bins, Stock Movements, Adjustments, Reconciliations, Inter-Warehouse Transfers, Batches & Expiry Tracking, Serial Numbers, Purchase Orders, Goods Receiving, Sales Orders, Dispatch, Invoices (PDF), Payments, Returns, Tax & Discount Rules, RBAC (8 roles, 43 permissions), Audit Logs, Login History, Notifications, and Local ZIP Backup/Restore.
- **Supply Chain Intelligence**: ABC/XYZ Pareto Classification, EOQ & Reorder Point Optimization, Holt-Winters & Linear Demand Forecasting, Inventory Aging Analysis, Multi-Echelon Warehouse Rebalancing, Margin Optimization, Supplier Scorecards, FEFO Batch Allocation, and Credit Control.
- **Enterprise Dashboard**: Executive Streamlit + Plotly UI with warehouse/category filters, 18 real-time KPIs, interactive charts, and one-click PDF/Excel/CSV/JSON report downloads.

## Quick Start

```bash
pip install -r requirements.txt
cp .env.example .env
python scripts/init_db.py
python scripts/seed_data.py

# Start FastAPI Backend (http://127.0.0.1:8000/docs)
uvicorn stockmaster.api.app:app --reload --port 8000

# Start Streamlit Enterprise UI (http://127.0.0.1:8501)
streamlit run stockmaster/frontend/app.py --server.port 8501
```

Default local administrator: `admin` / `Admin@12345`

## Documentation

- [ARCHITECTURE.md](ARCHITECTURE.md)
- [DATABASE_SCHEMA.md](DATABASE_SCHEMA.md)
- [API_DOCUMENTATION.md](API_DOCUMENTATION.md)
- [INSTALLATION.md](INSTALLATION.md)
- [USER_GUIDE.md](USER_GUIDE.md)
- [SECURITY.md](SECURITY.md)
- [TESTING.md](TESTING.md)
- [CONTRIBUTING.md](CONTRIBUTING.md)
- [DEVELOPMENT_PROGRESS.md](DEVELOPMENT_PROGRESS.md)
- [CHANGELOG.md](CHANGELOG.md)
