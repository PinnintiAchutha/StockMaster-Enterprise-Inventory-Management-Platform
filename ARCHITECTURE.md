# StockMaster System Architecture

## Overview

StockMaster is an offline-first, enterprise-grade inventory management platform designed with a clean, layered architecture in Python 3.12+. It operates **100% locally** with zero external API keys or cloud dependencies.

```mermaid
flowchart TB
    UI["Streamlit + Plotly Enterprise UI (Port 8501)"] --> Client["HTTPX API Client"]
    Client --> API["FastAPI REST API /api/v1 (Port 8000)"]
    API --> Deps["JWT Auth & RBAC Dependencies"]
    Deps --> Services["Domain & Intelligence Services"]
    Services --> Repos["SQLAlchemy 2.0 Repositories"]
    Repos --> DB["SQLite (WAL + FK) / PostgreSQL"]
    Services --> Utils["ReportLab PDF / OpenPyXL / Code128 SVG"]
```

## Layer Responsibilities

1. **`stockmaster/core/`**: Configuration (`Pydantic Settings`), domain enums (`StrEnum`), custom exceptions (`StockMasterError`), bcrypt + JWT security, sliding-window rate limiter, pagination, and input validators.
2. **`stockmaster/db/`**: SQLAlchemy 2.0 `DeclarativeBase`, reusable mixins (`TimestampMixin`, `SoftDeleteMixin`, `AuditUserMixin`, `ActiveStatusMixin`), engine/session management with `transactional_session`, RBAC bootstrap (`init_db.py`), and deterministic sample seeder (`seed.py`).
3. **`stockmaster/models/`**: 35+ normalized relational tables covering RBAC, multi-branch, catalog, products, partners, warehouses/zones/bins, inventory ledger, transfers, batches/serials, purchases, sales, invoices, payments, returns, audit logs, and settings.
4. **`stockmaster/schemas/`**: Strict Pydantic v2 request/response contracts.
5. **`stockmaster/repositories/`**: Generic `BaseRepository` with soft-delete awareness, sorting, filtering, and pagination.
6. **`stockmaster/services/`**:
   - Core transactional services (`InventoryService`, `PurchaseService`, `SalesService`, `InvoiceService`, `ProductService`, `WarehouseService`, `AuthService`, `UserService`, `AuditService`, `BackupService`, `ReportingService`)
   - Intelligence engines (`ABCXYZAnalyzer`, `EOQOptimizer`, `InventoryAgingAnalyzer`, `holt_double_exponential_smoothing`)
   - Automation engines (`InventoryHealthScanner`, `FEFOAllocator`, `CreditControlService`)
7. **`stockmaster/api/`**: Versioned FastAPI `/api/v1` routers with security headers and structured JSON error responses.
8. **`stockmaster/frontend/`**: Multi-page Streamlit + Plotly enterprise dashboard.
