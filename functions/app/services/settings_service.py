"""
Global configuration, settings service, and audit integration for PlayOrderBot.

Provides centralized management for runtime-dynamic operational settings,
validation schemas, versioning, and authoritative audit logging.
"""

from __future__ import annotations

from datetime import datetime, timezone
import json
import logging
from typing import Any, Dict, List, Optional, Tuple, Union
from app.database.connection import Database

logger = logging.getLogger("PlayOrderBot.Services.Settings")


# -----------------------------------------------------------------------------
# Authoritative Settings Schema & Classification Registry
# -----------------------------------------------------------------------------

SETTING_DEFINITIONS: Dict[str, Dict[str, Any]] = {
    # 0. General Bot Settings
    "bot_display_name": {
        "key": "bot_display_name",
        "display_name": "Bot Display Name",
        "description": "Public display name of the Telegram automated bot.",
        "category": "general",
        "data_type": "string",
        "runtime_behavior": "runtime_dynamic",
        "default": "PlayOrderBot",
        "is_read_only": False,
    },
    "default_language": {
        "key": "default_language",
        "display_name": "Default Interface Language",
        "description": "Default localized language for bot messages and user interfaces.",
        "category": "general",
        "data_type": "string",
        "runtime_behavior": "runtime_dynamic",
        "default": "bn",
        "allowed_values": ["bn", "en"],
        "is_read_only": False,
    },
    "timezone": {
        "key": "timezone",
        "display_name": "Standard Operational Timezone",
        "description": "Standard business timezone for order evaluation and reporting (Asia/Dhaka, UTC+06:00).",
        "category": "general",
        "data_type": "string",
        "runtime_behavior": "deployment_required",
        "default": "Asia/Dhaka",
        "is_read_only": True,
    },
    "enable_user_registration": {
        "key": "enable_user_registration",
        "display_name": "User Registration",
        "description": "Allow new prospective sellers to initialize profiles and register via Telegram.",
        "category": "general",
        "data_type": "boolean",
        "runtime_behavior": "runtime_dynamic",
        "default": "true",
        "is_read_only": False,
    },

    # 1. Operational & Availability Settings
    "maintenance_mode": {
        "key": "maintenance_mode",
        "display_name": "Maintenance Mode",
        "description": "Temporarily pause user order submissions and withdrawals for system maintenance.",
        "category": "operations",
        "data_type": "boolean",
        "runtime_behavior": "runtime_dynamic",
        "default": "false",
        "is_read_only": False,
    },
    "enable_order_submission": {
        "key": "enable_order_submission",
        "display_name": "Order Submissions",
        "description": "Allow regular users to submit new Google Play purchase orders.",
        "category": "features",
        "data_type": "boolean",
        "runtime_behavior": "runtime_dynamic",
        "default": "true",
        "is_read_only": False,
    },
    "enable_withdrawals": {
        "key": "enable_withdrawals",
        "display_name": "Withdrawal Requests",
        "description": "Allow verified users to initiate payout withdrawal requests.",
        "category": "features",
        "data_type": "boolean",
        "runtime_behavior": "runtime_dynamic",
        "default": "true",
        "is_read_only": False,
    },

    # 1b. Order & Verification Settings
    "auto_verification_enabled": {
        "key": "auto_verification_enabled",
        "display_name": "Google Play Auto-Verification",
        "description": "Automated order validation and status verification via Google Play Developer API.",
        "category": "orders",
        "data_type": "boolean",
        "runtime_behavior": "runtime_dynamic",
        "default": "true",
        "is_read_only": False,
    },
    "max_daily_orders_per_user": {
        "key": "max_daily_orders_per_user",
        "display_name": "Max Daily Orders Per User",
        "description": "Daily ceiling for order submissions by a single verified user.",
        "category": "orders",
        "data_type": "integer",
        "runtime_behavior": "runtime_dynamic",
        "default": "20",
        "min_value": 1,
        "max_value": 100,
        "is_read_only": False,
    },

    # 1c. Notification & Alert Settings
    "enable_telegram_notifications": {
        "key": "enable_telegram_notifications",
        "display_name": "Telegram Automated Alerts",
        "description": "Global master toggle for operational Telegram automated notifications.",
        "category": "notifications",
        "data_type": "boolean",
        "runtime_behavior": "runtime_dynamic",
        "default": "true",
        "is_read_only": False,
    },
    "notify_admin_on_order": {
        "key": "notify_admin_on_order",
        "display_name": "Notify Admin on New Order",
        "description": "Dispatch administrative alert when a new purchase order is submitted.",
        "category": "notifications",
        "data_type": "boolean",
        "runtime_behavior": "runtime_dynamic",
        "default": "true",
        "is_read_only": False,
    },
    "notify_admin_on_withdrawal": {
        "key": "notify_admin_on_withdrawal",
        "display_name": "Notify Admin on Withdrawal",
        "description": "Dispatch administrative alert when a user initiates a payout request.",
        "category": "notifications",
        "data_type": "boolean",
        "runtime_behavior": "runtime_dynamic",
        "default": "true",
        "is_read_only": False,
    },
    "broadcast_live_enabled": {
        "key": "broadcast_live_enabled",
        "display_name": "Live Telegram Broadcast Dispatch",
        "description": "Fixed safety rule: Real Telegram broadcast transmission is locked to false.",
        "category": "notifications",
        "data_type": "boolean",
        "runtime_behavior": "deployment_required",
        "default": "false",
        "is_read_only": True,
    },

    # 2. Financial & Withdrawal Limits (Integer Paisa)
    "min_payout_bdt_paisa": {
        "key": "min_payout_bdt_paisa",
        "display_name": "Minimum Withdrawal (Paisa)",
        "description": "Minimum single withdrawal threshold in paisa (e.g. 30000 paisa = 300.00 BDT).",
        "category": "limits",
        "data_type": "integer",
        "runtime_behavior": "runtime_dynamic",
        "default": "30000",
        "min_value": 1000,       # 10.00 BDT
        "max_value": 5000000,    # 50,000.00 BDT
        "is_read_only": False,
    },
    "max_payout_bdt_paisa": {
        "key": "max_payout_bdt_paisa",
        "display_name": "Maximum Withdrawal (Paisa)",
        "description": "Maximum single withdrawal threshold in paisa (e.g. 2500000 paisa = 25,000.00 BDT).",
        "category": "limits",
        "data_type": "integer",
        "runtime_behavior": "runtime_dynamic",
        "default": "2500000",
        "min_value": 1000,       # 10.00 BDT
        "max_value": 10000000,   # 100,000.00 BDT
        "is_read_only": False,
    },

    # 3. Operational Rates & Rewards
    "default_reward_bdt_paisa": {
        "key": "default_reward_bdt_paisa",
        "display_name": "Default Order Reward (Paisa)",
        "description": "Cash reward credited per verified order in paisa (e.g. 6000 paisa = 60.00 BDT).",
        "category": "rates",
        "data_type": "integer",
        "runtime_behavior": "runtime_dynamic",
        "default": "6000",
        "min_value": 0,
        "max_value": 500000,     # 5,000.00 BDT
        "is_read_only": False,
    },
    "profile_rate_gpc_bdt": {
        "key": "profile_rate_gpc_bdt",
        "display_name": "GPC Display Rate (BDT)",
        "description": "Promotional reward rate in BDT for Google Play Card orders.",
        "category": "rates",
        "data_type": "integer",
        "runtime_behavior": "runtime_dynamic",
        "default": "85",
        "min_value": 1,
        "max_value": 1000,
        "is_read_only": False,
    },
    "profile_rate_coupon_bdt": {
        "key": "profile_rate_coupon_bdt",
        "display_name": "Coupon Display Rate (BDT)",
        "description": "Promotional reward rate in BDT for Coupon orders.",
        "category": "rates",
        "data_type": "integer",
        "runtime_behavior": "runtime_dynamic",
        "default": "75",
        "min_value": 1,
        "max_value": 1000,
        "is_read_only": False,
    },
    "rate_gpc_bdt": {
        "key": "rate_gpc_bdt",
        "display_name": "GPC Operational Rate (BDT)",
        "description": "Operational rate for Google Play Card rewards in BDT.",
        "category": "rates",
        "data_type": "integer",
        "runtime_behavior": "runtime_dynamic",
        "default": "85",
        "min_value": 1,
        "max_value": 1000,
        "is_read_only": False,
    },
    "rate_coupon_bdt": {
        "key": "rate_coupon_bdt",
        "display_name": "Coupon Operational Rate (BDT)",
        "description": "Operational rate for Coupon rewards in BDT.",
        "category": "rates",
        "data_type": "integer",
        "runtime_behavior": "runtime_dynamic",
        "default": "75",
        "min_value": 1,
        "max_value": 1000,
        "is_read_only": False,
    },
    "binance_usdt_bdt_rate": {
        "key": "binance_usdt_bdt_rate",
        "display_name": "Binance USDT/BDT Rate",
        "description": "USDT to BDT conversion rate for Binance payouts.",
        "category": "rates",
        "data_type": "float",
        "runtime_behavior": "runtime_dynamic",
        "default": "129",
        "min_value": 1.0,
        "max_value": 500.0,
        "is_read_only": False,
    },
    "default_usd_bdt_rate": {
        "key": "default_usd_bdt_rate",
        "display_name": "Reference USD/BDT Rate",
        "description": "Reference currency conversion rate from USD to BDT.",
        "category": "rates",
        "data_type": "float",
        "runtime_behavior": "runtime_dynamic",
        "default": "60.0",
        "min_value": 1.0,
        "max_value": 500.0,
        "is_read_only": False,
    },
    "commission_rate_percent": {
        "key": "commission_rate_percent",
        "display_name": "Commission Rate (%)",
        "description": "Operational platform fee percentage (0-100%).",
        "category": "rates",
        "data_type": "float",
        "runtime_behavior": "runtime_dynamic",
        "default": "0",
        "min_value": 0.0,
        "max_value": 100.0,
        "is_read_only": False,
    },

    # 4. Security & Session Settings (Restart-Required)
    "session_idle_timeout_seconds": {
        "key": "session_idle_timeout_seconds",
        "display_name": "Admin Session Idle Timeout (Seconds)",
        "description": "Inactivity idle timeout for admin web dashboard sessions.",
        "category": "system",
        "data_type": "integer",
        "runtime_behavior": "restart_required",
        "default": "604800",
        "min_value": 300,
        "max_value": 7776000,
        "is_read_only": False,
    },
    "password_max_attempts": {
        "key": "password_max_attempts",
        "display_name": "Admin Password Max Attempts",
        "description": "Consecutive failed password attempts before temporary security lockout.",
        "category": "system",
        "data_type": "integer",
        "runtime_behavior": "restart_required",
        "default": "5",
        "min_value": 3,
        "max_value": 20,
        "is_read_only": False,
    },
    "password_lockout_seconds": {
        "key": "password_lockout_seconds",
        "display_name": "Password Lockout Duration (Seconds)",
        "description": "Duration in seconds of administrator lockout after exceeding max attempts.",
        "category": "system",
        "data_type": "integer",
        "runtime_behavior": "restart_required",
        "default": "60",
        "min_value": 30,
        "max_value": 3600,
        "is_read_only": False,
    },

    # 5. Fixed Business Rules & Infrastructure (Deployment-Required / Read-Only)
    "gpc_coupon_threshold_usd": {
        "key": "gpc_coupon_threshold_usd",
        "display_name": "GPC / Coupon Price Boundary (USD)",
        "description": "Fixed business rule: Absolute price difference <= USD 0.20 is GPC, otherwise Coupon.",
        "category": "system",
        "data_type": "float",
        "runtime_behavior": "deployment_required",
        "default": "0.20",
        "is_read_only": True,
    },
    "order_eligibility_days": {
        "key": "order_eligibility_days",
        "display_name": "Order Eligibility Window (Days)",
        "description": "Fixed business rule: 60-day / 2 calendar months purchase eligibility with month-end clamping.",
        "category": "system",
        "data_type": "integer",
        "runtime_behavior": "deployment_required",
        "default": "60",
        "is_read_only": True,
    },
    "currency_code": {
        "key": "currency_code",
        "display_name": "Accounting Base Currency",
        "description": "Fixed system currency for balance calculations (BDT / paisa).",
        "category": "system",
        "data_type": "string",
        "runtime_behavior": "deployment_required",
        "default": "BDT",
        "is_read_only": True,
    },
}


class SettingsService:
    """
    Authoritative operational settings manager for PlayOrderBot.
    Provides schema-driven validation, versioning, runtime dynamic refresh,
    and institutional audit logging integration.
    """

    _runtime_settings: Dict[str, str] = {
        k: str(v["default"]) for k, v in SETTING_DEFINITIONS.items()
    }

    def __init__(self, db: Optional[Database] = None, firestore_repo: Optional[Any] = None) -> None:
        self.db = db
        self.firestore_repo = firestore_repo
        self._runtime_settings: Dict[str, str] = {
            k: str(v["default"]) for k, v in SETTING_DEFINITIONS.items()
        }

    # -------------------------------------------------------------------------
    # BASIC ACCESSORS (100% Backward Compatible)
    # -------------------------------------------------------------------------

    def get(self, key: str, default: str = "") -> str:
        """Reads setting string value with prioritized fallback."""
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
        return val in ("true", "1", "yes", "on")

    def set(
        self,
        key: str,
        value: str,
        updated_by: str = "SYSTEM",
        version: Optional[int] = None,
        reason: Optional[str] = None,
    ) -> None:
        """Stores raw setting string value across runtime cache, Firestore, and SQLite."""
        self._runtime_settings[key] = str(value)
        if self.firestore_repo is not None:
            try:
                self.firestore_repo.set_setting(
                    key,
                    value,
                    updated_by=updated_by,
                    version=version,
                    reason=reason,
                )
            except Exception as exc:
                logger.warning("Failed to persist setting in firestore_repo: %s", exc)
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
            except Exception as exc:
                logger.warning("Failed to persist setting in SQLite db: %s", exc)

    def is_maintenance_mode(self) -> bool:
        return self.get_bool("maintenance_mode", False)

    def is_order_submission_enabled(self) -> bool:
        """Returns True if order submissions are allowed (maintenance mode must also be False)."""
        if self.is_maintenance_mode():
            return False
        return self.get_bool("enable_order_submission", True)

    def is_withdrawals_enabled(self) -> bool:
        """Returns True if withdrawals are allowed (maintenance mode must also be False)."""
        if self.is_maintenance_mode():
            return False
        return self.get_bool("enable_withdrawals", True)

    def get_bot_display_name(self) -> str:
        """Returns public bot display name."""
        return self.get("bot_display_name", "PlayOrderBot")

    def get_default_language(self) -> str:
        """Returns default bot interface language (e.g. 'bn' or 'en')."""
        return self.get("default_language", "bn")

    def is_user_registration_enabled(self) -> bool:
        """Returns True if new user onboarding is active and bot is not in maintenance mode."""
        if self.is_maintenance_mode():
            return False
        return self.get_bool("enable_user_registration", True)

    def is_auto_verification_enabled(self) -> bool:
        """Returns True if Google Play automated verification is enabled."""
        return self.get_bool("auto_verification_enabled", True)

    def get_max_daily_orders_per_user(self) -> int:
        """Returns daily order ceiling per user."""
        return self.get_int("max_daily_orders_per_user", 20)

    def is_telegram_notifications_enabled(self) -> bool:
        """Returns True if automated Telegram notifications are active."""
        return self.get_bool("enable_telegram_notifications", True)

    def is_admin_order_notification_enabled(self) -> bool:
        """Returns True if administrators should receive alerts on new orders."""
        return self.is_telegram_notifications_enabled() and self.get_bool("notify_admin_on_order", True)

    def is_admin_withdrawal_notification_enabled(self) -> bool:
        """Returns True if administrators should receive alerts on new withdrawal requests."""
        return self.is_telegram_notifications_enabled() and self.get_bool("notify_admin_on_withdrawal", True)

    def get_all(self) -> Dict[str, str]:
        """Returns all system settings as key-value string dictionary."""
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

    # -------------------------------------------------------------------------
    # SCHEMA VALIDATION & METADATA
    # -------------------------------------------------------------------------

    @classmethod
    def get_definitions(cls) -> Dict[str, Dict[str, Any]]:
        """Returns copy of authoritative setting definitions dictionary."""
        return {k: dict(v) for k, v in SETTING_DEFINITIONS.items()}

    def validate_setting(self, key: str, value: Any) -> Tuple[bool, Optional[str], Optional[str]]:
        """
        Validates setting key and value against authoritative schema.
        Returns: (is_valid, error_message, normalized_string_value)
        """
        clean_key = str(key).strip()
        defn = SETTING_DEFINITIONS.get(clean_key)
        if not defn:
            return False, f"Unknown or unsupported setting key '{clean_key}'.", None

        if defn.get("is_read_only", False):
            return False, f"Setting '{clean_key}' is a fixed business rule / deployment configuration and cannot be modified via Live Settings.", None

        data_type = defn.get("data_type", "string")

        # 1. Boolean validation
        if data_type == "boolean":
            if isinstance(value, bool):
                return True, None, "true" if value else "false"
            val_str = str(value).strip().lower()
            if val_str in ("true", "1", "yes", "on"):
                return True, None, "true"
            if val_str in ("false", "0", "no", "off"):
                return True, None, "false"
            return False, f"Setting '{clean_key}' requires a boolean value (true/false). Got '{value}'.", None

        # 2. Integer validation
        if data_type == "integer":
            try:
                val_int = int(str(value).strip())
            except (ValueError, TypeError):
                return False, f"Setting '{clean_key}' requires a valid integer value. Got '{value}'.", None

            min_val = defn.get("min_value")
            if min_val is not None and val_int < min_val:
                return False, f"Setting '{clean_key}' value {val_int} is below the allowed minimum of {min_val}.", None

            max_val = defn.get("max_value")
            if max_val is not None and val_int > max_val:
                return False, f"Setting '{clean_key}' value {val_int} exceeds the allowed maximum of {max_val}.", None

            return True, None, str(val_int)

        # 3. Float validation
        if data_type == "float":
            try:
                val_flt = float(str(value).strip())
            except (ValueError, TypeError):
                return False, f"Setting '{clean_key}' requires a valid numeric/float value. Got '{value}'.", None

            min_val = defn.get("min_value")
            if min_val is not None and val_flt < min_val:
                return False, f"Setting '{clean_key}' value {val_flt} is below the allowed minimum of {min_val}.", None

            max_val = defn.get("max_value")
            if max_val is not None and val_flt > max_val:
                return False, f"Setting '{clean_key}' value {val_flt} exceeds the allowed maximum of {max_val}.", None

            return True, None, str(val_flt)

        # 4. String validation
        val_str = str(value).strip()
        if not val_str:
            return False, f"Setting '{clean_key}' cannot be empty.", None

        allowed = defn.get("allowed_values")
        if allowed and isinstance(allowed, (list, set, tuple)):
            if val_str not in allowed:
                return False, f"Setting '{clean_key}' value must be one of {list(allowed)}. Got '{val_str}'.", None

        return True, None, val_str

    def get_setting_with_metadata(self, key: str) -> Optional[Dict[str, Any]]:
        """
        Retrieves full setting object with metadata schema, current value,
        typed value, updated timestamp, and version.
        """
        clean_key = str(key).strip()
        defn = SETTING_DEFINITIONS.get(clean_key)
        if not defn:
            return None

        raw_val = self.get(clean_key, str(defn["default"]))
        data_type = defn.get("data_type", "string")

        # Parse typed value
        typed_val: Any = raw_val
        if data_type == "boolean":
            typed_val = raw_val.lower() in ("true", "1", "yes", "on")
        elif data_type == "integer":
            try:
                typed_val = int(raw_val)
            except ValueError:
                typed_val = int(defn["default"])
        elif data_type == "float":
            try:
                typed_val = float(raw_val)
            except ValueError:
                typed_val = float(defn["default"])

        record = dict(defn)
        record["value"] = raw_val
        record["typed_value"] = typed_val

        # Sensitive settings masking
        is_sensitive = defn.get("is_sensitive", False) or any(
            p in clean_key.lower() for p in ("token", "secret", "password", "api_key", "credential")
        )
        if is_sensitive:
            record["is_sensitive"] = True
            record["value"] = "********"
            record["typed_value"] = "********"
        else:
            record["is_sensitive"] = False

        # Enrich with stored document metadata if available
        if self.firestore_repo is not None and hasattr(self.firestore_repo, "get_setting_record"):
            try:
                doc = self.firestore_repo.get_setting_record(clean_key)
                if doc:
                    record["updated_by"] = doc.get("updated_by", "SYSTEM")
                    record["updated_at"] = doc.get("updated_at")
                    record["version"] = doc.get("version", 1)
                    if "reason" in doc:
                        record["reason"] = doc["reason"]
            except Exception:
                pass

        record.setdefault("updated_by", "SYSTEM")
        record.setdefault("updated_at", None)
        record.setdefault("version", 1)
        return record

    def get_all_with_metadata(self) -> List[Dict[str, Any]]:
        """Returns list of all registered system settings with metadata and typed values."""
        results: List[Dict[str, Any]] = []
        for key in SETTING_DEFINITIONS:
            item = self.get_setting_with_metadata(key)
            if item:
                results.append(item)
        return results

    # -------------------------------------------------------------------------
    # MUTATION WITH ATOMICITY & AUDIT TRAIL
    # -------------------------------------------------------------------------

    def update_setting(
        self,
        key: str,
        value: Any,
        updated_by: str = "SYSTEM",
        reason: str = "",
        audit_service: Optional[Any] = None,
        ip_address: Optional[str] = None,
        user_agent: Optional[str] = None,
    ) -> Tuple[bool, Optional[str], Optional[Dict[str, Any]]]:
        """
        Validates, persists, updates runtime cache, and logs an institutional audit event.
        Returns: (success, error_message, updated_setting_record)
        """
        is_valid, err, norm_val = self.validate_setting(key, value)
        if not is_valid or norm_val is None:
            return False, err, None

        clean_key = str(key).strip()
        prev_val = self.get(clean_key, "")

        # Retrieve current version to increment
        current_version = 0
        if self.firestore_repo is not None and hasattr(self.firestore_repo, "get_setting_record"):
            try:
                rec = self.firestore_repo.get_setting_record(clean_key)
                if rec and "version" in rec:
                    current_version = int(rec["version"])
            except Exception:
                pass
        new_version = current_version + 1

        # Persist setting
        self.set(
            clean_key,
            norm_val,
            updated_by=updated_by,
            version=new_version,
            reason=reason,
        )

        # Institutional Audit Logging
        if audit_service is not None:
            try:
                from app.common.audit_events import AuditEventType, AuditEventCategory
                actor_tid = None
                try:
                    if str(updated_by).isdigit():
                        actor_tid = int(updated_by)
                    elif str(updated_by).startswith("telegram:"):
                        actor_tid = int(updated_by.split(":", 1)[1])
                except (ValueError, TypeError):
                    pass

                audit_service.log(
                    actor_telegram_id=actor_tid,
                    actor_id=str(updated_by),
                    action=AuditEventType.SETTINGS_UPDATED,
                    category=AuditEventCategory.SYSTEM_AND_CONFIGURATION,
                    entity_type="setting",
                    entity_id=clean_key,
                    details={
                        "setting_key": clean_key,
                        "previous_value": prev_val,
                        "new_value": norm_val,
                        "version": new_version,
                        "reason": str(reason).strip() if reason else "Live settings update",
                    },
                    ip_address=ip_address,
                    user_agent=user_agent,
                    status="SUCCESS",
                )
            except Exception as audit_exc:
                logger.warning("Failed to record settings audit log: %s", audit_exc)

        updated_record = self.get_setting_with_metadata(clean_key)
        return True, None, updated_record

    def update_many(
        self,
        settings_map: Dict[str, Any],
        updated_by: str = "SYSTEM",
        reason: str = "",
        audit_service: Optional[Any] = None,
        ip_address: Optional[str] = None,
        user_agent: Optional[str] = None,
    ) -> Tuple[bool, Optional[str], List[Dict[str, Any]]]:
        """
        Atomically validates all settings before applying any mutations.
        If validation fails on any single setting, zero updates are applied.
        """
        if not settings_map or not isinstance(settings_map, dict):
            return False, "Settings payload must be a non-empty dictionary.", []

        # 1. Pre-validation phase (Zero mutations applied if any fails)
        validated_pairs: List[Tuple[str, str]] = []
        for k, v in settings_map.items():
            is_valid, err, norm_val = self.validate_setting(k, v)
            if not is_valid or norm_val is None:
                return False, f"Validation failed for '{k}': {err}", []
            validated_pairs.append((k, norm_val))

        # 2. Execution phase
        updated_list: List[Dict[str, Any]] = []
        for k, norm_val in validated_pairs:
            ok, err, record = self.update_setting(
                key=k,
                value=norm_val,
                updated_by=updated_by,
                reason=reason,
                audit_service=audit_service,
                ip_address=ip_address,
                user_agent=user_agent,
            )
            if ok and record:
                updated_list.append(record)

        return True, None, updated_list


# Re-export Authoritative AuditService for 100% backward compatibility
from app.services.audit_service import AuditService
