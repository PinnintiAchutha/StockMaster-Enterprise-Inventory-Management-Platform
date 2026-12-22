"""Restore the StockMaster database from a local ZIP backup."""

import sys

from stockmaster.services.backup_service import BackupService


def main() -> None:
    """Restore from the specified backup filename."""
    if len(sys.argv) < 2:
        print("Usage: python scripts/restore_db.py <backup_filename.zip>")
        sys.exit(1)
    res = BackupService().restore_backup(sys.argv[1])
    print(f"Database restored from {res['backup']}.")


if __name__ == "__main__":
    main()
