"""
Order submission, duplicate validation, and administrative review service.
Enforces strict separation of submission, verification, and financial statuses.
"""

import logging
import re
from typing import Any, Dict, List, Optional, Tuple
import uuid
from app.database.connection import Database
from app.services.ledger_service import LedgerService

logger = logging.getLogger("PlayOrderBot.Services.Order")


class OrderService:
    def __init__(self, db: Database, ledger_service: LedgerService) -> None:
        self.db = db
        self.ledger_service = ledger_service

    @staticmethod
    def normalize_order_id(raw_id: str) -> str:
        """Standardizes order ID format (e.g. GPA.1234-5678-9012-34567)."""
        if not raw_id:
            return ""
        return raw_id.strip().upper()

    def check_duplicate(self, normalized_id: str) -> Optional[Dict[str, Any]]:
        """Checks if a normalized order ID has already been submitted and is active/approved."""
        if not normalized_id:
            return None
        with self.db.get_connection() as conn:
            cursor = conn.execute(
                """
                SELECT * FROM orders
                WHERE order_id_normalized = ?
                AND submission_status IN ('APPROVED', 'PENDING_REVIEW', 'UNDER_INVESTIGATION');
                """,
                (normalized_id,),
            )
            row = cursor.fetchone()
            return dict(row) if row else None

    def submit_order(
        self,
        user_id: int,
        application_package: str,
        developer_reference: str,
        raw_order_id: str,
        product_description: str,
        purchase_date: str,
        evidence_file_id: Optional[str] = None,
    ) -> Tuple[bool, str, Optional[Dict[str, Any]]]:
        """
        Validates and records a new order submission.
        Returns: (success: bool, message: str, order_data: dict | None)
        """
        normalized_id = self.normalize_order_id(raw_order_id)

        # Duplicate detection check
        if normalized_id:
            dup = self.check_duplicate(normalized_id)
            if dup:
                return (
                    False,
                    f"DUPLICATE_FOUND: Order {normalized_id} was already submitted under {dup['order_code']}.",
                    None,
                )

        order_code = f"ORD-{uuid.uuid4().hex[:8].upper()}"

        with self.db.transaction() as conn:
            cursor = conn.execute(
                """
                INSERT INTO orders (
                    order_code, user_id, application_package, developer_reference,
                    order_id_normalized, product_description, purchase_date,
                    evidence_file_id, submission_status, verification_status,
                    financial_status
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'PENDING_REVIEW', 'NOT_CHECKED', 'NOT_ELIGIBLE');
                """,
                (
                    order_code,
                    user_id,
                    application_package.strip(),
                    developer_reference.strip(),
                    normalized_id,
                    product_description.strip(),
                    purchase_date.strip(),
                    evidence_file_id,
                ),
            )
            new_id = cursor.lastrowid
            row = conn.execute("SELECT * FROM orders WHERE id = ?;", (new_id,)).fetchone()
            return True, "SUCCESS", dict(row)

    def list_user_orders(
        self, user_id: int, limit: int = 10, offset: int = 0
    ) -> List[Dict[str, Any]]:
        with self.db.get_connection() as conn:
            cursor = conn.execute(
                """
                SELECT * FROM orders
                WHERE user_id = ?
                ORDER BY created_at DESC
                LIMIT ? OFFSET ?;
                """,
                (user_id, limit, offset),
            )
            return [dict(r) for r in cursor.fetchall()]

    def count_user_orders(self, user_id: int) -> int:
        with self.db.get_connection() as conn:
            cursor = conn.execute(
                "SELECT COUNT(*) as cnt FROM orders WHERE user_id = ?;",
                (user_id,),
            )
            row = cursor.fetchone()
            return int(row["cnt"]) if row else 0

    def get_order_by_code(self, order_code: str) -> Optional[Dict[str, Any]]:
        with self.db.get_connection() as conn:
            cursor = conn.execute(
                """
                SELECT o.*, u.telegram_id, u.username, u.first_name
                FROM orders o
                JOIN users u ON o.user_id = u.id
                WHERE o.order_code = ?;
                """,
                (order_code,),
            )
            row = cursor.fetchone()
            return dict(row) if row else None

    def get_pending_orders(self, limit: int = 20) -> List[Dict[str, Any]]:
        with self.db.get_connection() as conn:
            cursor = conn.execute(
                """
                SELECT o.*, u.telegram_id, u.username
                FROM orders o
                JOIN users u ON o.user_id = u.id
                WHERE o.submission_status = 'PENDING_REVIEW'
                ORDER BY o.created_at ASC
                LIMIT ?;
                """,
                (limit,),
            )
            return [dict(r) for r in cursor.fetchall()]

    def count_pending_orders(self) -> int:
        with self.db.get_connection() as conn:
            cursor = conn.execute(
                "SELECT COUNT(*) as cnt FROM orders WHERE submission_status = 'PENDING_REVIEW';"
            )
            row = cursor.fetchone()
            return int(row["cnt"]) if row else 0

    def admin_review_order(
        self,
        order_code: str,
        admin_telegram_id: int,
        decision: str,
        review_note: str = "",
        reward_amount_paisa: int = 6000,
    ) -> Tuple[bool, str]:
        """
        Processes an administrative review decision safely within a transaction.
        Applies ORDER_CREDIT to the ledger upon APPROVED.
        """
        with self.db.transaction() as conn:
            cursor = conn.execute(
                "SELECT * FROM orders WHERE order_code = ?;",
                (order_code,),
            )
            order = cursor.fetchone()
            if not order:
                return False, "ORDER_NOT_FOUND"

            if order["submission_status"] != "PENDING_REVIEW":
                return False, f"ALREADY_REVIEWED: Current status is {order['submission_status']}"

            order_id = int(order["id"])
            user_id = int(order["user_id"])

            if decision == "APPROVE":
                # Mark as APPROVED, MANUAL_REVIEW (never falsely claim Google confirmed), and CREDITED
                conn.execute(
                    """
                    UPDATE orders
                    SET submission_status = 'APPROVED',
                        verification_status = 'MANUAL_REVIEW',
                        financial_status = 'CREDITED',
                        reward_amount_minor = ?,
                        reviewed_by = ?,
                        reviewed_at = CURRENT_TIMESTAMP,
                        review_note = ?,
                        updated_at = CURRENT_TIMESTAMP
                    WHERE id = ?;
                    """,
                    (reward_amount_paisa, admin_telegram_id, review_note, order_id),
                )

                # Append credit to immutable ledger
                idempotency_key = f"order_credit_{order_id}"
                self.ledger_service.append_entry(
                    user_id=user_id,
                    entry_type="ORDER_CREDIT",
                    amount_minor=reward_amount_paisa,
                    created_by=str(admin_telegram_id),
                    related_order_id=order_id,
                    reason=f"Approved order {order_code}",
                    idempotency_key=idempotency_key,
                    conn=conn,
                )
                return True, "APPROVED"

            elif decision == "REJECT":
                conn.execute(
                    """
                    UPDATE orders
                    SET submission_status = 'REJECTED',
                        verification_status = 'INSUFFICIENT_EVIDENCE',
                        financial_status = 'NOT_ELIGIBLE',
                        reviewed_by = ?,
                        reviewed_at = CURRENT_TIMESTAMP,
                        review_note = ?,
                        updated_at = CURRENT_TIMESTAMP
                    WHERE id = ?;
                    """,
                    (admin_telegram_id, review_note, order_id),
                )
                return True, "REJECTED"

            elif decision == "NEEDS_INFO":
                conn.execute(
                    """
                    UPDATE orders
                    SET submission_status = 'NEEDS_INFORMATION',
                        reviewed_by = ?,
                        reviewed_at = CURRENT_TIMESTAMP,
                        review_note = ?,
                        updated_at = CURRENT_TIMESTAMP
                    WHERE id = ?;
                    """,
                    (admin_telegram_id, review_note, order_id),
                )
                return True, "NEEDS_INFORMATION"

            return False, f"UNKNOWN_DECISION: {decision}"

