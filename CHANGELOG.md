# Changelog

## [1.2.0] - 2026-12-22

### Added
- Phase 4 Advanced Inventory Intelligence (`PredictiveStockoutEngine`, `InventoryTurnoverAnalyzer`, `LeadTimeForecaster`, `DeadStockDispositionEngine`).
- Enterprise Warehouse Management (`WarehouseHierarchyService`, `PackingDispatchService`, `WarehouseAuditService`, `WarehouseSlottingOptimizer` with Manhattan pick-path routing).
- Quality Control inspection lots, defect severity tracking, supplier quality scorecards (PPM/grade), onboarding compliance readiness, and tiered supplier rebate settlements.
- Department purchase budget encumbrance, customer credit limit reviews, sales territories, tiered commission ledger, and offline threshold alert rule engine.
- Offline multi-currency FX triangulation, persisted landed cost vouchers, multi-sheet Executive Operations Pack (JSON/XLSX), and RBAC Security Compliance Analyzer.

## [1.1.0] - 2026-12-22

### Added
- Multi-tenant `Organization`, `TenantBranchLink`, and `BranchBudget` models, quota checks, and Branch P&L comparison.
- Stock reservations with TTL expiration, customer backorder queue, and bin-level putaway/picking allocator.
- Advanced inventory valuation engine (`InventoryCostLayer`, landed costs, FIFO/LIFO/WAC, GMROI, `ValuationSnapshot`), shelf-life monitoring, batch quarantine, and serial lifecycle tracking.
- Tiered Purchase Order approval workflows, supplier lead-time variance tracking, and budget-constrained MRP purchase planning engine.
- Pick-Pack-Ship fulfillment waves, RMA inspection grading & credit memo refunds, and tiered volume discount/tax quoting engine.
- GL-lite financial journal, trial balance, AR/AP/Inventory reconciliation, and employee activity anomaly monitoring.
- In-transit partial/damaged transfer workflows, multi-echelon auto-rebalancing, and blind cycle-count tolerance reconciliation.
- Expanded Streamlit UI (`Fulfillment & RMA`, `Enterprise Governance`) and comprehensive unit, API, regression, and security tests.

## [1.0.0] - 2026-12-22

### Added
- Core configuration, domain enumerations, exception hierarchy, rotating logging, bcrypt/JWT security, sliding-window rate limiter, pagination, and validators.
- SQLAlchemy 2.0 relational schema (35+ tables) with Alembic migration support, RBAC bootstrap, and deterministic offline sample seeder.
- Complete domain services: Inventory (WAC & FIFO), Purchases, Sales, Invoices (PDF), Warehouses, Catalog, Products (CSV/XLSX I/O, local images), Partners, Analytics, Forecasting (Linear + Holt-Winters), ABC/XYZ, EOQ/ROP, Aging, Health Scanner, FEFO Allocator, Credit Control, Reporting (PDF/XLSX/CSV/JSON), and Backup/Restore.
- Versioned FastAPI `/api/v1` REST API and multi-page Streamlit + Plotly Enterprise UI.
- Comprehensive unit, API, integration, and security test suite.
