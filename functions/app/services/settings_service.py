"""
Global configuration and audit services for PlayOrderBot.
"""

from datetime import datetime
import json
import logging
from typing import Any, Dict, List, Optional
from app.database.connection import Database

logger = logging.getLogger("PlayOrderBot.Services.Settings")


class SettingsService:
    _runtime_settings: Dict[str, str] = {
        "default_reward_bdt_paisa": "6000",
        "min_payout_bdt_paisa": "30000",
        "default_usd_bdt_rate": "60.0",
        "maintenance_mode": "false",
        "commission_rate_percent": "0",
        "profile_rate_gpc_bdt": "85",
        "profile_rate_coupon_bdt": "75",
        "rate_gpc_bdt": "85",
        "rate_coupon_bdt": "75",
        "gpc_coupon_threshold_usd": "0.20",
        "binance_usdt_bdt_rate": "129",
    }

    def __init__(self, db: Optional[Database] = None, firestore_repo: Optional[Any] = None) -> None:
        self.db = db
        self.firestore_repo = firestore_repo

    def get(self, key: str, default: str = "") -> str:
        if self.firestore_repo is not None:
            try:
                v = self.firestore_repo.get_setting(key)
                if v is not None:
                    return str(v)
            except Exception:
                pass
        if self.db is None:
            return self._runtime_settings.get(key, default)
        try:
            with self.db.get_connection() as conn:
                cursor = conn.execute(
                    "SELECT value FROM settings WHERE key = ?;",
                    (key,),
                )
                row = cursor.fetchone()
                return str(row["value"]) if row else self._runtime_settings.get(key, default)
        except Exception:
            return self._runtime_settings.get(key, default)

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
        self._runtime_settings[key] = str(value)
        if self.firestore_repo is not None:
            try:
                self.firestore_repo.set_setting(key, value, updated_by=updated_by)
            except Exception:
                pass
        if self.db is not None:
            try:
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
            except Exception:
                pass

    def is_maintenance_mode(self) -> bool:
        return self.get_bool("maintenance_mode", False)

    def get_all(self) -> Dict[str, str]:
        res = dict(self._runtime_settings)
        if self.firestore_repo is not None:
            try:
                res.update(self.firestore_repo.get_all_settings())
            except Exception:
                pass
        if self.db is not None:
            try:
                with self.db.get_connection() as conn:
                    cursor = conn.execute("SELECT key, value FROM settings;")
                    for r in cursor.fetchall():
                        res[r["key"]] = str(r["value"])
            except Exception:
                pass
        return res


class AuditService:
    _runtime_logs: List[Dict[str, Any]] = []

    def __init__(self, db: Optional[Database] = None, firestore_repo: Optional[Any] = None) -> None:
        self.db = db
        self.firestore_repo = firestore_repo

    def log(
        self,
        actor_telegram_id: int,
        action: str,
        entity_type: str,
        entity_id: Optional[str] = None,
        details: Optional[Dict[str, Any] | str] = None,
    ) -> None:
        details_str = json.dumps(details) if isinstance(details, dict) else (details or "")
        log_entry = {
            "id": len(self._runtime_logs) + 1,
            "actor_telegram_id": actor_telegram_id,
            "action": action,
            "entity_type": entity_type,
            "entity_id": entity_id,
            "details": details_str,
            "created_at": datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S"),
        }
        self._runtime_logs.append(log_entry)
        if self.firestore_repo is not None:
            try:
                self.firestore_repo.record_audit(
                    actor_telegram_id=actor_telegram_id,
                    action=action,
                    entity_type=entity_type,
                    entity_id=entity_id,
                    details=details_str,
                )
            except Exception:
                pass
        if self.db is not None:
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
        if self.db is None:
            return list(reversed(self._runtime_logs[-limit:]))
        try:
            with self.db.get_connection() as conn:
                cursor = conn.execute(
                    "SELECT * FROM audit_logs ORDER BY created_at DESC LIMIT ?;",
                    (limit,),
                )
                return [dict(r) for r in cursor.fetchall()]
        except Exception:
            return list(reversed(self._runtime_logs[-limit:]))

