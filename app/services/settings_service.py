"""
Global configuration and audit services for PlayOrderBot.
"""

import json
import logging
from typing import Any, Dict, List, Optional
from app.database.connection import Database

logger = logging.getLogger("PlayOrderBot.Services.Settings")


class SettingsService:
    def __init__(self, db: Database) -> None:
        self.db = db

    def get(self, key: str, default: str = "") -> str:
        with self.db.get_connection() as conn:
            cursor = conn.execute(
                "SELECT value FROM settings WHERE key = ?;",
                (key,),
            )
            row = cursor.fetchone()
            return str(row["value"]) if row else default

    def get_int(self, key: str, default: int = 0) -> int:
        try:
            return int(self.get(key, str(default)))
        except ValueError:
            return default

    def get_float(self, key: str, default: float = 0.0) -> float:
        try:
            return float(self.get(key, str(default)))
        except ValueError:
            return default

    def get_bool(self, key: str, default: bool = False) -> bool:
        val = self.get(key, "true" if default else "false").lower()
        return val in ("true", "1", "yes")

    def set(self, key: str, value: str, updated_by: str = "SYSTEM") -> None:
        with self.db.transaction() as conn:
            conn.execute(
                """
                INSERT INTO settings (key, value, updated_by, updated_at)
                VALUES (?, ?, ?, CURRENT_TIMESTAMP)
                ON CONFLICT(key) DO UPDATE SET
                    value = excluded.value,
                    updated_by = excluded.updated_by,
                    updated_at = CURRENT_TIMESTAMP;
                """,
                (key, str(value), updated_by),
            )

    def is_maintenance_mode(self) -> bool:
        return self.get_bool("maintenance_mode", False)

    def get_all(self) -> Dict[str, str]:
        with self.db.get_connection() as conn:
            cursor = conn.execute("SELECT key, value FROM settings;")
            return {r["key"]: r["value"] for r in cursor.fetchall()}


class AuditService:
    def __init__(self, db: Database) -> None:
        self.db = db

    def log(
        self,
        actor_telegram_id: int,
        action: str,
        entity_type: str,
        entity_id: Optional[str] = None,
        details: Optional[Dict[str, Any] | str] = None,
    ) -> None:
        details_str = json.dumps(details) if isinstance(details, dict) else (details or "")
        try:
            with self.db.transaction() as conn:
                conn.execute(
                    """
                    INSERT INTO audit_logs (actor_telegram_id, action, entity_type, entity_id, details)
                    VALUES (?, ?, ?, ?, ?);
                    """,
                    (actor_telegram_id, action, entity_type, entity_id, details_str),
                )
        except Exception as exc:
            logger.error("Failed to write audit log: %s", exc)

    def list_logs(self, limit: int = 25) -> List[Dict[str, Any]]:
        with self.db.get_connection() as conn:
            cursor = conn.execute(
                "SELECT * FROM audit_logs ORDER BY created_at DESC LIMIT ?;",
                (limit,),
            )
            return [dict(r) for r in cursor.fetchall()]

