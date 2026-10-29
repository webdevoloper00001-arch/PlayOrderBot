"""
Payout and withdrawal management service for bKash and Nagad.
Enforces transactional balance reservation, double-spend prevention, and auditable releases.
"""

import logging
import re
from typing import Any, Dict, List, Optional, Tuple
import uuid
from app.database.connection import Database
from app.services.ledger_service import LedgerService

logger = logging.getLogger("PlayOrderBot.Services.Payout")


class PayoutService:
    def __init__(self, db: Database, ledger_service: LedgerService) -> None:
        self.db = db
        self.ledger_service = ledger_service

    @staticmethod
    def validate_wallet_number(wallet: str) -> bool:
        """Validates standard 11-digit Bangladeshi mobile wallet numbers (e.g. 017xxxxxxxx)."""
        cleaned = re.sub(r"[\s\-]", "", wallet.strip())
        return bool(re.match(r"^01[3-9]\d{8}$", cleaned))

    def request_payout(
        self,
        user_id: int,
        amount_paisa: int,
        payment_method: str,
        recipient_wallet: str,
        min_payout_paisa: int = 30000,
    ) -> Tuple[bool, str, Optional[Dict[str, Any]]]:
        """
        Creates a payout request and reserves the amount transactionally in the ledger.
        """
        if amount_paisa < min_payout_paisa:
            return (
                False,
                f"MIN_PAYOUT_ERROR: Minimum payout is {min_payout_paisa / 100:.2f} BDT.",
                None,
            )

        if not self.validate_wallet_number(recipient_wallet):
            return (
                False,
                "INVALID_WALLET: Please provide a valid 11-digit Bangladeshi mobile number.",
                None,
            )

        payout_code = f"PAY-{uuid.uuid4().hex[:8].upper()}"

        with self.db.transaction() as conn:
            # Check available balance under active transaction lock
            balance = self.ledger_service.get_user_balance(user_id)
            if balance["available_paisa"] < amount_paisa:
                return (
                    False,
                    f"INSUFFICIENT_BALANCE: Available balance is {balance['available_paisa'] / 100:.2f} BDT.",
                    None,
                )

            # Insert payout request
            cursor = conn.execute(
                """
                INSERT INTO payout_requests (
                    payout_code, user_id, amount_minor, payment_method,
                    recipient_wallet, status
                ) VALUES (?, ?, ?, ?, ?, 'REQUESTED');
                """,
                (payout_code, user_id, amount_paisa, payment_method, recipient_wallet.strip()),
            )
            payout_id = cursor.lastrowid

            # Immediately reserve balance in ledger (negative amount locks funds)
            idempotency_key = f"payout_reservation_{payout_id}"
            self.ledger_service.append_entry(
                user_id=user_id,
                entry_type="PAYOUT_RESERVATION",
                amount_minor=-amount_paisa,
                created_by="SYSTEM",
                related_payout_id=payout_id,
                reason=f"Reservation for withdrawal {payout_code}",
                idempotency_key=idempotency_key,
                conn=conn,
            )

            row = conn.execute("SELECT * FROM payout_requests WHERE id = ?;", (payout_id,)).fetchone()
            return True, "SUCCESS", dict(row)

    def list_user_payouts(self, user_id: int, limit: int = 10) -> List[Dict[str, Any]]:
        with self.db.get_connection() as conn:
            cursor = conn.execute(
                """
                SELECT * FROM payout_requests
                WHERE user_id = ?
                ORDER BY created_at DESC
                LIMIT ?;
                """,
                (user_id, limit),
            )
            return [dict(r) for r in cursor.fetchall()]

    def get_payout_by_code(self, payout_code: str) -> Optional[Dict[str, Any]]:
        with self.db.get_connection() as conn:
            cursor = conn.execute(
                """
                SELECT p.*, u.telegram_id, u.username, u.first_name
                FROM payout_requests p
                JOIN users u ON p.user_id = u.id
                WHERE p.payout_code = ?;
                """,
                (payout_code,),
            )
            row = cursor.fetchone()
            return dict(row) if row else None

    def get_pending_payouts(self, limit: int = 20) -> List[Dict[str, Any]]:
        with self.db.get_connection() as conn:
            cursor = conn.execute(
                """
                SELECT p.*, u.telegram_id, u.username
                FROM payout_requests p
                JOIN users u ON p.user_id = u.id
                WHERE p.status IN ('REQUESTED', 'UNDER_REVIEW')
                ORDER BY p.created_at ASC
                LIMIT ?;
                """,
                (limit,),
            )
            return [dict(r) for r in cursor.fetchall()]

    def count_pending_payouts(self) -> int:
        with self.db.get_connection() as conn:
            cursor = conn.execute(
                "SELECT COUNT(*) as cnt FROM payout_requests WHERE status IN ('REQUESTED', 'UNDER_REVIEW');"
            )
            row = cursor.fetchone()
            return int(row["cnt"]) if row else 0

    def admin_process_payout(
        self,
        payout_code: str,
        admin_telegram_id: int,
        decision: str,
        payment_reference: str = "",
        review_note: str = "",
    ) -> Tuple[bool, str]:
        """
        Processes administrative payout decision.
        If PAID: records completion reference.
        If REJECTED: releases reserved funds back to user ledger via PAYOUT_RELEASE.
        """
        with self.db.transaction() as conn:
            cursor = conn.execute(
                "SELECT * FROM payout_requests WHERE payout_code = ?;",
                (payout_code,),
            )
            payout = cursor.fetchone()
            if not payout:
                return False, "PAYOUT_NOT_FOUND"

            if payout["status"] not in ("REQUESTED", "UNDER_REVIEW"):
                return False, f"ALREADY_PROCESSED: Current status is {payout['status']}"

            payout_id = int(payout["id"])
            user_id = int(payout["user_id"])
            amount_paisa = int(payout["amount_minor"])

            if decision == "PAID":
                if not payment_reference or not payment_reference.strip():
                    return False, "TRANSACTION_REFERENCE_REQUIRED"

                conn.execute(
                    """
                    UPDATE payout_requests
                    SET status = 'PAID',
                        payment_reference = ?,
                        reviewed_by = ?,
                        reviewed_at = CURRENT_TIMESTAMP,
                        review_note = ?,
                        updated_at = CURRENT_TIMESTAMP
                    WHERE id = ?;
                    """,
                    (payment_reference.strip(), admin_telegram_id, review_note, payout_id),
                )

                # Record completion in ledger
                self.ledger_service.append_entry(
                    user_id=user_id,
                    entry_type="PAYOUT_COMPLETED",
                    amount_minor=0,
                    created_by=str(admin_telegram_id),
                    related_payout_id=payout_id,
                    reason=f"Disbursed via {payout['payment_method']} TrxID: {payment_reference.strip()}",
                    idempotency_key=f"payout_completed_{payout_id}",
                    conn=conn,
                )
                return True, "PAID"

            elif decision == "REJECT":
                conn.execute(
                    """
                    UPDATE payout_requests
                    SET status = 'REJECTED',
                        reviewed_by = ?,
                        reviewed_at = CURRENT_TIMESTAMP,
                        review_note = ?,
                        updated_at = CURRENT_TIMESTAMP
                    WHERE id = ?;
                    """,
                    (admin_telegram_id, review_note, payout_id),
                )

                # Release the reserved funds back to user
                self.ledger_service.append_entry(
                    user_id=user_id,
                    entry_type="PAYOUT_RELEASE",
                    amount_minor=amount_paisa,  # Positive value restores available balance
                    created_by=str(admin_telegram_id),
                    related_payout_id=payout_id,
                    reason=f"Refunded reservation for rejected payout {payout_code}",
                    idempotency_key=f"payout_release_{payout_id}",
                    conn=conn,
                )
                return True, "REJECTED"

            return False, f"UNKNOWN_DECISION: {decision}"

