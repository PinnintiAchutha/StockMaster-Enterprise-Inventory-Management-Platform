"""Create a local ZIP backup of the StockMaster database."""

from stockmaster.services.backup_service import BackupService


def main() -> None:
    """Create a timestamped backup archive."""
    res = BackupService().create_backup(label="cli")
    print(f"Backup created: {res['filename']} ({res['size_bytes']} bytes)")


if __name__ == "__main__":
    main()
