# StockMaster REST API Documentation (`/api/v1`)

Interactive OpenAPI/Swagger documentation is available locally at `http://127.0.0.1:8000/docs`.

## Endpoint Groups

| Prefix | Description |
| :--- | :--- |
| `/api/v1/health` | API & database health check |
| `/api/v1/auth` | JWT login, refresh token, `/me`, password change |
| `/api/v1/users`, `/roles`, `/permissions`, `/branches` | User management, RBAC, and multi-branch orgs |
| `/api/v1/categories`, `/brands`, `/tax-rates`, `/discount-rules` | Catalog taxonomy & pricing rules |
| `/api/v1/products` | Product CRUD, SKU generator, barcodes, image upload, CSV/XLSX import & export |
| `/api/v1/suppliers`, `/customers` | Partner master records |
| `/api/v1/warehouses` | Warehouses, zones, bins, and capacity utilization |
| `/api/v1/inventory` | Balances, movements, adjustments, reconciliations, transfers, batches, serials |
| `/api/v1/purchases` | Purchase orders, approval, goods receiving, supplier payments |
| `/api/v1/sales` | Sales orders, stock reservation, dispatch, customer payments, returns |
| `/api/v1/invoices` | Purchase/sales invoice generation and PDF download |
| `/api/v1/analytics` | KPIs, reorder suggestions, dead stock, demand forecast, profitability, valuation |
| `/api/v1/intelligence` | ABC/XYZ matrix, EOQ/ROP, aging, health scan, AR aging, Code128 SVG & PDF labels |
| `/api/v1/reports` | 15 enterprise reports with PDF/XLSX/CSV/JSON export & history |
| `/api/v1/admin` | Notifications, audit logs, login history, system settings, ZIP backup & restore |
| `/api/v1/tenants`, `/branches/{id}/pnl`, `/budgets` | Multi-tenant organizations, quota checks, branch P&L, and fiscal budgets |
| `/api/v1/fulfillment` | Stock reservations (TTL), backorder queue, and bin putaway/pick-plan/move |
| `/api/v1/valuation` | Cost layers (FIFO/LIFO/landed), snapshots, GMROI, shelf-life, quarantine, serial lifecycle |
| `/api/v1/procurement` | Tiered PO approval workflows, supplier lead-time stats, and MRP purchase planner |
| `/api/v1/commerce` | Pick-Pack-Ship fulfillment waves, RMA inspection/refunds, tiered discounts, and price quotes |
| `/api/v1/finance` | GL-lite double-entry journals, trial balance, financial reconciliation, employee activity monitoring |
| `/api/v1/warehouse-ops` | In-transit partial/damaged transfer receipts, auto-rebalance, and blind cycle counts |
| `/api/v1/intelligence-pro` | Predictive stockout risk, turnover/DIO, EWMA lead-time forecast, dead stock disposition |
| `/api/v1/warehouse-p4` | Warehouse location tree, outbound packing slips, and scheduled warehouse audits |
| `/api/v1/operations-p4` | Department purchase budgets (encumbrance/spend) and customer credit limit reviews |
| `/api/v1/quality-control` | Quality inspection lots, defect tracking, supplier scorecards, compliance docs & volume rebates |
| `/api/v1/enterprise-ops` | Sales territories, tiered commissions, local alert rules, slotting & pick-path optimization |
| `/api/v1/landed-cost` | Offline multi-currency FX rates, USD triangulation, and landed cost voucher allocation |
| `/api/v1/executive` | Cross-module executive pack export (JSON/XLSX) and RBAC security posture compliance audit |
