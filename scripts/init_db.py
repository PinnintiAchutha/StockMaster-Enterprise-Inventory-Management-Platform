"""Initialize StockMaster SQLite/PostgreSQL database schema and RBAC defaults."""

from stockmaster.db.init_db import init_database


def main() -> None:
    """Create tables and bootstrap default roles, permissions, branch, warehouse, and admin."""
    init_database()
    print("StockMaster database initialized successfully.")


if __name__ == "__main__":
    main()
