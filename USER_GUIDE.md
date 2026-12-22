# StockMaster User Guide

## 1. Signing In
Navigate to `http://127.0.0.1:8501` and sign in with your enterprise credentials (default local admin: `admin` / `Admin@12345`).

## 2. Executive Dashboard
- Filter KPIs by **Warehouse** and **Category**.
- Monitor Total Inventory Value, Available Units, Monthly Revenue, Turnover Ratio, Low Stock, Out-of-Stock, Expiring Batches, and Damaged Units.
- Review **Automatic Reorder Suggestions** and interactive Plotly charts.

## 3. Product Catalog
- Search by SKU, name, or barcode; filter by category or brand.
- Auto-generate unique SKUs, configure min/max/reorder thresholds, and upload local product images.
- Bulk import/export products using CSV or Excel (`.xlsx`).

## 4. Inventory & Batches
- Inspect warehouse-level stock balances and the immutable **Stock Movement Ledger**.
- Apply audited **Stock Adjustments** or submit **Physical Count Reconciliations**.
- Track lot batches and monitor **Expiring Batches** within configurable day windows.

## 5. Procurement & Sales
- Create **Purchase Orders**, approve them, and receive goods (partial or full) to auto-update stock and weighted average costs.
- Create **Sales Orders** (automatically reserving stock), dispatch shipments, generate **PDF Invoices**, and process **Customer/Supplier Returns**.

## 6. Warehouses & Transfers
- View capacity utilization across all warehouses and manage **Inter-Warehouse Transfers** with approval and completion workflows.

## 7. Analytics & Enterprise Reports
- Run local **Demand Forecasting** (linear trend + Holt-Winters + safety stock).
- Inspect **Product Profitability**, **FIFO vs Weighted Average Valuation**, **ABC/XYZ Matrix**, and **EOQ/ROP**.
- Export 15 enterprise reports in **PDF**, **Excel (`.xlsx`)**, **CSV**, or **JSON**.

## 8. Administration & Backups
- Manage users, RBAC roles, branches, audit logs, login history, system settings, and one-click local ZIP database backups.
