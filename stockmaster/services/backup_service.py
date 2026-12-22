"""Local database backup and restoration service."""

from __future__ import annotations

import json
import shutil
import zipfile
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from stockmaster.core.config import get_settings
from stockmaster.core.exceptions import BusinessRuleError, NotFoundError
from stockmaster.db.session import reset_engine


class BackupService:
    """Manages local ZIP backups and restoration of the SQLite database."""

    def __init__(self) -> None:
        self.settings = get_settings()
        self.settings.ensure_directories()

    def _sqlite_db_path(self) -> Path:
        if not self.settings.is_sqlite:
            raise BusinessRuleError("Automated file backup is supported for SQLite databases.")
        raw_path = self.settings.database_url.replace("sqlite:///", "", 1)
        return Path(raw_path)

    def create_backup(self, *, label: str = "manual") -> dict[str, Any]:
        """Create a timestamped ZIP archive of the local SQLite database."""
        db_path = self._sqlite_db_path()
        if not db_path.exists():
            raise NotFoundError("Database file does not exist yet.")

        stamp = datetime.now(UTC).strftime("%Y%m%d_%H%M%S")
        backup_name = f"stockmaster_backup_{label}_{stamp}.zip"
        backup_path = self.settings.backup_dir / backup_name

        metadata = {
            "app_name": self.settings.app_name,
            "app_version": self.settings.app_version,
            "created_at_utc": datetime.now(UTC).isoformat(),
            "label": label,
            "db_filename": db_path.name,
        }

        with zipfile.ZipFile(backup_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            zf.write(db_path, arcname=db_path.name)
            zf.writestr("metadata.json", json.dumps(metadata, indent=2))

        return {
            "filename": backup_name,
            "path": str(backup_path),
            "size_bytes": backup_path.stat().st_size,
            "created_at": metadata["created_at_utc"],
        }

    def list_backups(self) -> list[dict[str, Any]]:
        """List all available backup archives in backup_dir."""
        files = sorted(self.settings.backup_dir.glob("stockmaster_backup_*.zip"), reverse=True)
        return [
            {
                "filename": f.name,
                "size_bytes": f.stat().st_size,
                "modified_at": datetime.fromtimestamp(f.stat().st_mtime, tz=UTC).isoformat(),
            }
            for f in files
        ]

    def restore_backup(self, filename: str) -> dict[str, str]:
        """Restore the SQLite database from a named backup archive."""
        safe_name = Path(filename).name
        backup_path = self.settings.backup_dir / safe_name
        if not backup_path.exists():
            raise NotFoundError(f"Backup '{safe_name}' not found.")

        db_path = self._sqlite_db_path()
        reset_engine()

        with zipfile.ZipFile(backup_path, "r") as zf:
            if db_path.name not in zf.namelist():
                raise BusinessRuleError("Backup archive does not contain expected database file.")
            temp_extract = self.settings.backup_dir / f"_restore_{db_path.name}"
            with zf.open(db_path.name) as src, open(temp_extract, "wb") as dst:
                shutil.copyfileobj(src, dst)
            shutil.move(str(temp_extract), str(db_path))

        return {"status": "restored", "backup": safe_name}
