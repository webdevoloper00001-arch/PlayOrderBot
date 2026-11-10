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
        tid = int(telegram_id)
        uname = str(username).strip() if (username is not None and isinstance(username, str)) else None
        fname = str(first_name).strip() if (first_name is not None and isinstance(first_name, str)) else None
        with self.db.transaction() as conn:
            cursor = conn.execute(
                "SELECT * FROM users WHERE telegram_id = ?;",
                (tid,),
            )
            row = cursor.fetchone()
            if row:
                # Update username or first_name if changed
                conn.execute(
                    """
                    UPDATE users
                    SET username = COALESCE(?, username), first_name = COALESCE(?, first_name), updated_at = CURRENT_TIMESTAMP
                    WHERE telegram_id = ?;
                    """,
                    (uname, fname, tid),
                )
                res = dict(row)
                res["is_new"] = False
                return res

            # Prevent self-referral
            valid_ref = int(referrer_id) if (referrer_id and isinstance(referrer_id, int) and referrer_id != tid) else None

            cursor = conn.execute(
                """
                INSERT INTO users (telegram_id, username, first_name, referred_by, language_selected)
                VALUES (?, ?, ?, ?, 0);
                """,
                (tid, uname, fname, valid_ref),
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

    def update_binance_details(
        self,
        telegram_id: int,
        binance_uid: Optional[str] = None,
        binance_username: Optional[str] = None,
    ) -> None:
        """Saves or updates the user's authentic Binance payment details."""
        with self.db.transaction() as conn:
            updates = []
            params = []
            if binance_uid is not None:
                updates.append("binance_uid = ?")
                params.append(binance_uid.strip() if binance_uid else None)
            if binance_username is not None:
                updates.append("binance_username = ?")
                params.append(binance_username.strip().lstrip("@") if binance_username else None)
            if not updates:
                return
            updates.append("updated_at = CURRENT_TIMESTAMP")
            params.append(telegram_id)
            sql = f"UPDATE users SET {', '.join(updates)} WHERE telegram_id = ?;"
            conn.execute(sql, tuple(params))

    def update_product_balances(
        self,
        telegram_id: int,
        gpc_balance: Optional[int] = None,
        coupon_balance: Optional[int] = None,
        refunded_gpc: Optional[int] = None,
        refunded_coupon: Optional[int] = None,
    ) -> None:
        """Updates user-specific GPC and Coupon product balances."""
        with self.db.transaction() as conn:
            updates = []
            params = []
            if gpc_balance is not None:
                updates.append("gpc_balance = ?")
                params.append(max(0, int(gpc_balance)))
            if coupon_balance is not None:
                updates.append("coupon_balance = ?")
                params.append(max(0, int(coupon_balance)))
            if refunded_gpc is not None:
                updates.append("refunded_gpc = ?")
                params.append(max(0, int(refunded_gpc)))
            if refunded_coupon is not None:
                updates.append("refunded_coupon = ?")
                params.append(max(0, int(refunded_coupon)))
            if not updates:
                return
            updates.append("updated_at = CURRENT_TIMESTAMP")
            params.append(telegram_id)
            sql = f"UPDATE users SET {', '.join(updates)} WHERE telegram_id = ?;"
            conn.execute(sql, tuple(params))

    def get_user_product_balances(self, user_id: int) -> Dict[str, Any]:
        """
        Calculates user-specific available and refunded product quantities (GPC and Coupon).
        Combines direct balance records and verified order counts.
        """
        with self.db.get_connection() as conn:
            cursor = conn.execute(
                """
                SELECT gpc_balance, coupon_balance, refunded_gpc, refunded_coupon
                FROM users WHERE id = ?;
                """,
                (user_id,),
            )
            row = cursor.fetchone()
            gpc_base = row["gpc_balance"] if (row and "gpc_balance" in row.keys() and row["gpc_balance"] is not None) else 0
            coupon_base = row["coupon_balance"] if (row and "coupon_balance" in row.keys() and row["coupon_balance"] is not None) else 0
            ref_gpc_base = row["refunded_gpc"] if (row and "refunded_gpc" in row.keys() and row["refunded_gpc"] is not None) else 0
            ref_coupon_base = row["refunded_coupon"] if (row and "refunded_coupon" in row.keys() and row["refunded_coupon"] is not None) else 0

            # Aggregate any orders with designated item_type or product_id
            cursor = conn.execute(
                """
                SELECT * FROM orders WHERE user_id = ?;
                """,
                (user_id,),
            )
            order_rows = cursor.fetchall()

            has_order_floats = False
            order_gpc = 0.0
            order_coupon = 0.0
            order_ref_gpc = 0.0
            order_ref_coupon = 0.0

            for r in order_rows:
                itype = (r["item_type"] or "").strip().upper() if "item_type" in r.keys() and r["item_type"] else ""
                pid = (r["product_id"] or "").strip().lower() if "product_id" in r.keys() and r["product_id"] else ""
                if "rounded_amount" in r.keys() and r["rounded_amount"] is not None:
                    qty = float(r["rounded_amount"])
                    has_order_floats = True
                else:
                    qty = float(r["quantity"] if ("quantity" in r.keys() and r["quantity"] is not None) else 1)

                f_status = (r["financial_status"] or "").strip().upper() if "financial_status" in r.keys() and r["financial_status"] else ""
                s_status = (r["submission_status"] or "").strip().upper() if "submission_status" in r.keys() and r["submission_status"] else ""

                is_coupon = (itype == "COUPON") or ("coupon" in pid)
                is_gpc = (itype == "GPC") or ("gpc" in pid)

                if f_status == "CREDITED" and s_status == "APPROVED":
                    if is_coupon:
                        order_coupon += qty
                    elif is_gpc:
                        order_gpc += qty
                elif f_status == "REVERSED" or s_status in ("REFUNDED", "REVERSED"):
                    if is_coupon:
                        order_ref_coupon += qty
                    elif is_gpc:
                        order_ref_gpc += qty

            tot_gpc = float(gpc_base) + order_gpc
            tot_coupon = float(coupon_base) + order_coupon
            tot_ref_gpc = float(ref_gpc_base) + order_ref_gpc
            tot_ref_coupon = float(ref_coupon_base) + order_ref_coupon

            # If base values were ints and no float orders existed, preserve int type
            if not has_order_floats and isinstance(gpc_base, int) and isinstance(coupon_base, int):
                return {
                    "available_gpc": max(0, int(tot_gpc)),
                    "available_coupon": max(0, int(tot_coupon)),
                    "refunded_gpc": max(0, int(tot_ref_gpc)),
                    "refunded_coupon": max(0, int(tot_ref_coupon)),
                }

            return {
                "available_gpc": max(0.0, tot_gpc),
                "available_coupon": max(0.0, tot_coupon),
                "refunded_gpc": max(0.0, tot_ref_gpc),
                "refunded_coupon": max(0.0, tot_ref_coupon),
            }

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

