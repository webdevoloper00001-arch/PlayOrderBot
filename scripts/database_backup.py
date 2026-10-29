"""
Automated SQLite snapshot and backup utility for PlayOrderBot.
Uses sqlite3.Connection.backup() for safe, non-blocking live database backups.
"""

from datetime import datetime
import logging
from pathlib import Path
import sqlite3
import sys

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger("DatabaseBackup")

BASE_DIR = Path(__file__).resolve().parent.parent
SOURCE_DB = BASE_DIR / "data" / "playorderbot.db"
BACKUP_DIR = BASE_DIR / "data" / "backups"


def run_backup() -> Path:
    if not SOURCE_DB.exists():
        logger.error("Source database not found at %s", SOURCE_DB)
        sys.exit(1)

    BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    dest_path = BACKUP_DIR / f"playorderbot_backup_{timestamp}.db"

    logger.info("Starting database snapshot to %s...", dest_path)
    source_conn = sqlite3.connect(SOURCE_DB)
    dest_conn = sqlite3.connect(dest_path)

    try:
        with dest_conn:
            source_conn.backup(dest_conn, pages=100)
        logger.info("Backup completed successfully! Size: %.1f KB", dest_path.stat().st_size / 1024.0)
        return dest_path
    finally:
        source_conn.close()
        dest_conn.close()


if __name__ == "__main__":
    run_backup()

