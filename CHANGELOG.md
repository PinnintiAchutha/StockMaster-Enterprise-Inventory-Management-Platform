# Changelog

## [1.0.0] - 2026-12-22

### Added
- Core configuration, domain enumerations, exception hierarchy, rotating logging, bcrypt/JWT security, sliding-window rate limiter, pagination, and validators.
- SQLAlchemy 2.0 relational schema (35+ tables) with Alembic migration support, RBAC bootstrap, and deterministic offline sample seeder.
- Complete domain services: Inventory (WAC & FIFO), Purchases, Sales, Invoices (PDF), Warehouses, Catalog, Products (CSV/XLSX I/O, local images), Partners, Analytics, Forecasting (Linear + Holt-Winters), ABC/XYZ, EOQ/ROP, Aging, Health Scanner, FEFO Allocator, Credit Control, Reporting (PDF/XLSX/CSV/JSON), and Backup/Restore.
- Versioned FastAPI `/api/v1` REST API and multi-page Streamlit + Plotly Enterprise UI.
- Comprehensive unit, API, integration, and security test suite.
