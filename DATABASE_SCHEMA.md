# StockMaster Database Schema

StockMaster uses a normalized relational schema managed by SQLAlchemy 2.0 and Alembic migrations.

```mermaid
erDiagram
    ROLES ||--o{ USERS : assigns
    BRANCHES ||--o{ USERS : employs
    BRANCHES ||--o{ WAREHOUSES : owns
    CATEGORIES ||--o{ PRODUCTS : classifies
    BRANDS ||--o{ PRODUCTS : manufactures
    PRODUCTS ||--o{ INVENTORY : tracked_in
    WAREHOUSES ||--o{ INVENTORY : stores
    PRODUCTS ||--o{ STOCK_MOVEMENTS : ledger
    WAREHOUSES ||--o{ STOCK_MOVEMENTS : location
    SUPPLIERS ||--o{ PURCHASE_ORDERS : supplies
    PURCHASE_ORDERS ||--o{ PURCHASE_ITEMS : contains
    CUSTOMERS ||--o{ SALES_ORDERS : places
    SALES_ORDERS ||--o{ SALES_ITEMS : contains
    PRODUCTS ||--o{ PRODUCT_BATCHES : lot_tracked
    PRODUCTS ||--o{ SERIAL_NUMBERS : serialized
```

## Core Tables

| Domain | Tables |
| :--- | :--- |
| **RBAC & Org** | `users`, `roles`, `permissions`, `role_permissions`, `branches` |
| **Catalog** | `products`, `product_barcodes`, `categories`, `brands`, `tax_rates`, `discount_rules` |
| **Partners** | `suppliers`, `customers` |
| **Warehousing** | `warehouses`, `warehouse_zones`, `warehouse_bins` |
| **Inventory** | `inventory`, `stock_movements`, `stock_adjustments`, `stock_reconciliations`, `stock_transfers`, `stock_transfer_items` |
| **Traceability** | `product_batches`, `serial_numbers` |
| **Procurement** | `purchase_orders`, `purchase_items`, `goods_receipts`, `supplier_payments` |
| **Sales & Finance** | `sales_orders`, `sales_items`, `goods_dispatches`, `customer_payments`, `invoices`, `invoice_lines`, `returns` |
| **Governance** | `audit_logs`, `login_history`, `notifications`, `report_executions`, `system_settings` |
