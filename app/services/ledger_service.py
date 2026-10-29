"""
Immutable transaction ledger service for PlayOrderBot.
Calculates balances strictly from append-only ledger entries using integer minor units.
"""

import logging
import sqlite3
from typing import Any, Dict, List, Optional
import uuid
from app.database.connection import Database

logger = logging.getLogger("PlayOrderBot.Services.Ledger")


class LedgerService:
    def __init__(self, db: Database) -> None:
        self.db = db

    def append_entry(
        self,
        user_id: int,
        entry_type: str,
        amount_minor: int,
        created_by: str,
        related_order_id: Optional[int] = None,
        related_payout_id: Optional[int] = None,
        reason: Optional[str] = None,
        idempotency_key: Optional[str] = None,
        conn: Optional[sqlite3.Connection] = None,
    ) -> Dict[str, Any]:
        """Appends an immutable ledger entry. Supports sharing an existing transaction connection."""
        entry_code = f"TX-{uuid.uuid4().hex[:8].upper()}"

        sql = """
        INSERT INTO ledger_entries (
            entry_code, user_id, entry_type, amount_minor,
            related_order_id, related_payout_id, idempotency_key,
            created_by, reason
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?);
        """
        params = (
            entry_code,
            user_id,
            entry_type,
            amount_minor,
            related_order_id,
            related_payout_id,
            idempotency_key,
            str(created_by),
            reason,
        )

        if conn is not None:
            cursor = conn.execute(sql, params)
            new_id = cursor.lastrowid
            row = conn.execute("SELECT * FROM ledger_entries WHERE id = ?;", (new_id,)).fetchone()
            return dict(row)

        with self.db.transaction() as db_conn:
            cursor = db_conn.execute(sql, params)
            new_id = cursor.lastrowid
            row = db_conn.execute("SELECT * FROM ledger_entries WHERE id = ?;", (new_id,)).fetchone()
            return dict(row)

    def get_user_balance(self, user_id: int) -> Dict[str, int]:
        """
        Calculates user balances mathematically from the ledger:
        - available_paisa: Sum of all ledger amounts (credits +, reservations -)
        - reserved_paisa: Active reserved amounts waiting in review
        - lifetime_credited_paisa: Total earned from approved orders & adjustments
        - lifetime_paid_paisa: Total successfully disbursed
        """
        with self.db.get_connection() as conn:
            cursor = conn.execute(
                "SELECT entry_type, amount_minor FROM ledger_entries WHERE user_id = ?;",
                (user_id,),
            )
            rows = cursor.fetchall()

        available = 0
        lifetime_credited = 0
        lifetime_paid = 0

        for r in rows:
            amount = int(r["amount_minor"])
            etype = str(r["entry_type"])
            available += amount

            if etype in ("ORDER_CREDIT", "ADMIN_ADJUSTMENT", "REFERRAL_REWARD") and amount > 0:
                lifetime_credited += amount
            elif etype == "PAYOUT_COMPLETED":
                lifetime_paid += abs(amount)

        # Check pending payouts to calculate current active reservation
        with self.db.get_connection() as conn:
            cursor = conn.execute(
                """
                SELECT SUM(amount_minor) as total_reserved
                FROM payout_requests
                WHERE user_id = ? AND status IN ('REQUESTED', 'UNDER_REVIEW', 'APPROVED', 'PROCESSING');
                """,
                (user_id,),
            )
            res_row = cursor.fetchone()
            reserved = int(res_row["total_reserved"]) if (res_row and res_row["total_reserved"]) else 0

        return {
            "available_paisa": max(0, available),
            "reserved_paisa": reserved,
            "lifetime_credited_paisa": lifetime_credited,
            "lifetime_paid_paisa": lifetime_paid,
        }

    def list_user_transactions(self, user_id: int, limit: int = 10) -> List[Dict[str, Any]]:
        with self.db.get_connection() as conn:
            cursor = conn.execute(
                """
                SELECT * FROM ledger_entries
                WHERE user_id = ?
                ORDER BY created_at DESC
                LIMIT ?;
                """,
                (user_id, limit),
            )
            return [dict(r) for r in cursor.fetchall()]

    def list_all_transactions(self, limit: int = 25) -> List[Dict[str, Any]]:
        with self.db.get_connection() as conn:
            cursor = conn.execute(
                """
                SELECT l.*, u.username, u.telegram_id
                FROM ledger_entries l
                JOIN users u ON l.user_id = u.id
                ORDER BY l.created_at DESC
                LIMIT ?;
                """,
                (limit,),
            )
            return [dict(r) for r in cursor.fetchall()]

