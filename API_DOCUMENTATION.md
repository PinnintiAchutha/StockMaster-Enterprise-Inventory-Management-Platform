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
