# StockMaster Testing Guide

## Test Pyramid

- `tests/unit/` — Core config, security, validators, ORM schema, services, intelligence engines, automation, and utilities.
- `tests/api/` — FastAPI `TestClient` endpoint tests covering auth, RBAC, CRUD, orders, analytics, and PDF/CSV/XLSX exports.
- `tests/integration/` — Cross-module transactional workflows (PO -> Receive -> Transfer -> SO -> Dispatch -> Return -> Backup).
- `tests/security/` — JWT tampering, RBAC permission matrix, lockout enforcement, and input sanitization.

## Running Tests & Coverage

```bash
python -m pytest
python -m pytest --cov=stockmaster --cov-report=term-missing
```

## Code Quality Checks

```bash
python -m ruff check .
python -m mypy stockmaster
python scripts/count_loc.py
```
