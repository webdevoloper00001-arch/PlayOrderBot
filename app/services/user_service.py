"""
User management service for PlayOrderBot.
Handles user registration, profile lookups, preferences, and account statuses.
"""

from datetime import datetime
import logging
from typing import Any, Dict, List, Optional
from app.database.connection import Database

logger = logging.getLogger("PlayOrderBot.Services.User")


class UserService:
    def __init__(self, db: Database) -> None:
        self.db = db

    def get_or_create_user(
        self,
        telegram_id: int,
        username: Optional[str] = None,
        first_name: Optional[str] = None,
        referrer_id: Optional[int] = None,
    ) -> Dict[str, Any]:
        """Registers a user automatically or returns the existing profile."""
        with self.db.transaction() as conn:
            cursor = conn.execute(
                "SELECT * FROM users WHERE telegram_id = ?;",
                (telegram_id,),
            )
            row = cursor.fetchone()
            if row:
                # Update username or first_name if changed
                conn.execute(
                    """
                    UPDATE users
                    SET username = ?, first_name = ?, updated_at = CURRENT_TIMESTAMP
                    WHERE telegram_id = ?;
                    """,
                    (username, first_name, telegram_id),
                )
                res = dict(row)
                res["is_new"] = False
                return res

            # Prevent self-referral
            valid_ref = referrer_id if (referrer_id and referrer_id != telegram_id) else None

            cursor = conn.execute(
                """
                INSERT INTO users (telegram_id, username, first_name, referred_by, language_selected)
                VALUES (?, ?, ?, ?, 0);
                """,
                (telegram_id, username, first_name, valid_ref),
            )
            new_id = cursor.lastrowid
            cursor = conn.execute("SELECT * FROM users WHERE id = ?;", (new_id,))
            res = dict(cursor.fetchone())
            res["is_new"] = True
            return res

    def get_user_by_telegram_id(self, telegram_id: int) -> Optional[Dict[str, Any]]:
        with self.db.get_connection() as conn:
            cursor = conn.execute(
                "SELECT * FROM users WHERE telegram_id = ?;",
                (telegram_id,),
            )
            row = cursor.fetchone()
            return dict(row) if row else None

    def update_language(self, telegram_id: int, language: str) -> None:
        supported = ("bn", "en", "hi", "ar", "ur", "es", "fr", "pt", "ru", "zh")
        valid_lang = "bn" if language not in supported else language
        with self.db.transaction() as conn:
            conn.execute(
                """
                UPDATE users
                SET language = ?, language_selected = 1, updated_at = CURRENT_TIMESTAMP
                WHERE telegram_id = ?;
                """,
                (valid_lang, telegram_id),
            )

    def has_saved_language(self, telegram_id: int) -> bool:
        u = self.get_user_by_telegram_id(telegram_id)
        if not u:
            return False
        return bool(u.get("language_selected"))

    def update_payment_method(
        self, telegram_id: int, method: str, wallet_number: str
    ) -> None:
        with self.db.transaction() as conn:
            conn.execute(
                """
                UPDATE users
                SET default_payment_method = ?, default_wallet_number = ?, updated_at = CURRENT_TIMESTAMP
                WHERE telegram_id = ?;
                """,
                (method, wallet_number, telegram_id),
            )

    def toggle_notifications(self, telegram_id: int) -> bool:
        with self.db.transaction() as conn:
            cursor = conn.execute(
                "SELECT notifications_enabled FROM users WHERE telegram_id = ?;",
                (telegram_id,),
            )
            row = cursor.fetchone()
            new_state = 0 if (row and row["notifications_enabled"] == 1) else 1
            conn.execute(
                "UPDATE users SET notifications_enabled = ?, updated_at = CURRENT_TIMESTAMP WHERE telegram_id = ?;",
                (new_state, telegram_id),
            )
            return bool(new_state)

    def set_account_status(self, telegram_id: int, status: str) -> bool:
        if status not in ("ACTIVE", "SUSPENDED", "TRUSTED"):
            return False
        with self.db.transaction() as conn:
            cursor = conn.execute(
                "UPDATE users SET account_status = ?, updated_at = CURRENT_TIMESTAMP WHERE telegram_id = ?;",
                (status, telegram_id),
            )
            return cursor.rowcount > 0

    def list_users(self, limit: int = 50) -> List[Dict[str, Any]]:
        with self.db.get_connection() as conn:
            cursor = conn.execute(
                "SELECT * FROM users ORDER BY created_at DESC LIMIT ?;",
                (limit,),
            )
            return [dict(r) for r in cursor.fetchall()]

    def count_referrals(self, telegram_id: int) -> int:
        with self.db.get_connection() as conn:
            cursor = conn.execute(
                "SELECT COUNT(*) as cnt FROM users WHERE referred_by = ?;",
                (telegram_id,),
            )
            row = cursor.fetchone()
            return int(row["cnt"]) if row else 0

