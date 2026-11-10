"""
Order submission, duplicate validation, and administrative review service.
Enforces strict separation of submission, verification, and financial statuses.
"""

import json
import logging
import re
from decimal import Decimal
from typing import Any, Dict, List, Optional, Tuple
import uuid
from app.database.connection import Database
from app.services.ledger_service import LedgerService
from app.services.gpc_coupon_service import GpcCouponService
from app.services.google_play_service import (
    GooglePlayService,
    VerificationResult,
    VerificationStatus,
    hash_token,
    mask_token,
)

logger = logging.getLogger("PlayOrderBot.Services.Order")


class OrderService:
    def __init__(
        self,
        db: Database,
        ledger_service: LedgerService,
        google_play_service: Optional[GooglePlayService] = None,
        gpc_coupon_service: Optional[GpcCouponService] = None,
    ) -> None:
        self.db = db
        self.ledger_service = ledger_service
        self.google_play_service = google_play_service
        self.gpc_coupon_service = gpc_coupon_service if gpc_coupon_service is not None else GpcCouponService()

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

    def check_token_duplicate(self, token_hash: str) -> Optional[Dict[str, Any]]:
        """Checks if a purchase token hash has already been used across any active/approved order."""
        if not token_hash:
            return None
        with self.db.get_connection() as conn:
            cursor = conn.execute(
                """
                SELECT * FROM orders
                WHERE purchase_token_hash = ?
                AND submission_status IN ('APPROVED', 'PENDING_REVIEW', 'UNDER_INVESTIGATION');
                """,
                (token_hash,),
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
        product_id: Optional[str] = None,
        purchase_token: Optional[str] = None,
        auto_verify: bool = True,
        reward_amount_paisa: int = 6000,
    ) -> Tuple[bool, str, Optional[Dict[str, Any]]]:
        """
        Validates and records a new order submission.
        If auto_verify is True and purchase_token is provided for an owned package,
        authoritatively verifies with Google Play and atomically credits the user reward upon success.
        Returns: (success: bool, message: str, order_data: dict | None)
        """
        normalized_id = self.normalize_order_id(raw_order_id)
        pkg = application_package.strip()
        sku = (product_id or "").strip()
        tok = (purchase_token or "").strip()
        tok_hash = hash_token(tok) if tok else None

        # 1. Purchase Token Replay Detection
        if tok_hash:
            dup_token = self.check_token_duplicate(tok_hash)
            if dup_token:
                logger.warning("Duplicate purchase token submitted. Matched order code: %s", dup_token["order_code"])
                return (
                    False,
                    f"DUPLICATE_TOKEN_FOUND: This purchase token was already submitted under order {dup_token['order_code']}.",
                    None,
                )

        # 2. Order ID Duplicate Detection Check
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
                    order_id_normalized, product_id, purchase_token_hash,
                    product_description, purchase_date, evidence_file_id,
                    submission_status, verification_status, financial_status
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'PENDING_REVIEW', 'NOT_CHECKED', 'NOT_ELIGIBLE');
                """,
                (
                    order_code,
                    user_id,
                    pkg,
                    developer_reference.strip(),
                    normalized_id,
                    sku if sku else None,
                    tok_hash,
                    product_description.strip(),
                    purchase_date.strip(),
                    evidence_file_id,
                ),
            )
            order_db_id = cursor.lastrowid
            row = conn.execute("SELECT * FROM orders WHERE id = ?;", (order_db_id,)).fetchone()
            order_data = dict(row)

        # 3. Google Play Authoritative Purchase Verification
        can_auto_verify = (
            auto_verify
            and tok
            and self.google_play_service is not None
            and self.google_play_service.is_owned_package(pkg)
        )

        if not can_auto_verify:
            # Fallback cleanly to manual review queue without attempting invalid API calls
            logger.info("Order %s queued for manual review (auto-verify not applicable).", order_code)
            return True, "MANUAL_REVIEW_QUEUED", order_data

        # Invoke Google Play API service
        logger.info("Invoking Google Play verification for order %s (package=%s, sku=%s)", order_code, pkg, sku)
        verify_res: VerificationResult = self.google_play_service.verify_product_purchase(
            package_name=pkg,
            product_id=sku,
            purchase_token=tok,
            expected_order_id=normalized_id if normalized_id else None,
        )

        # 4. Process Verification Outcomes
        if verify_res.status == VerificationStatus.VERIFIED:
            # Atomically approve order and credit ledger in the same transaction
            with self.db.transaction() as conn:
                v_data = json.dumps(verify_res.sanitized_details) if verify_res.sanitized_details else None
                conn.execute(
                    """
                    UPDATE orders
                    SET submission_status = 'APPROVED',
                        verification_status = 'GOOGLE_API_CONFIRMED',
                        financial_status = 'CREDITED',
                        reward_amount_minor = ?,
                        reviewed_by = 0,
                        reviewed_at = CURRENT_TIMESTAMP,
                        review_note = 'Auto-verified by Google Play Developer API',
                        verification_data = ?,
                        verified_at = CURRENT_TIMESTAMP,
                        updated_at = CURRENT_TIMESTAMP
                    WHERE id = ?;
                    """,
                    (reward_amount_paisa, v_data, order_db_id),
                )

                # Append credit to immutable ledger with strict idempotency key
                idempotency_key = f"order_credit_{order_db_id}"
                self.ledger_service.append_entry(
                    user_id=user_id,
                    entry_type="ORDER_CREDIT",
                    amount_minor=reward_amount_paisa,
                    created_by="SYSTEM_GOOGLE_PLAY_API",
                    related_order_id=order_db_id,
                    reason=f"Auto-verified order {order_code}",
                    idempotency_key=idempotency_key,
                    conn=conn,
                )
                updated_row = conn.execute("SELECT * FROM orders WHERE id = ?;", (order_db_id,)).fetchone()
                logger.info("Order %s successfully verified and credited with %s paisa.", order_code, reward_amount_paisa)
                return True, "VERIFIED", dict(updated_row)

        elif verify_res.status in (VerificationStatus.INVALID_PURCHASE, VerificationStatus.PURCHASE_CANCELED):
            with self.db.transaction() as conn:
                v_data = json.dumps(verify_res.sanitized_details) if verify_res.sanitized_details else None
                conn.execute(
                    """
                    UPDATE orders
                    SET submission_status = 'REJECTED',
                        verification_status = 'GOOGLE_API_FAILED',
                        financial_status = 'NOT_ELIGIBLE',
                        review_note = ?,
                        verification_data = ?,
                        verified_at = CURRENT_TIMESTAMP,
                        updated_at = CURRENT_TIMESTAMP
                    WHERE id = ?;
                    """,
                    (f"Auto-verification failed: {verify_res.message}", v_data, order_db_id),
                )
                updated_row = conn.execute("SELECT * FROM orders WHERE id = ?;", (order_db_id,)).fetchone()
                return True, "REJECTED_BY_API", dict(updated_row)

        elif verify_res.status == VerificationStatus.PURCHASE_PENDING:
            with self.db.transaction() as conn:
                v_data = json.dumps(verify_res.sanitized_details) if verify_res.sanitized_details else None
                conn.execute(
                    """
                    UPDATE orders
                    SET submission_status = 'PENDING_REVIEW',
                        verification_status = 'PURCHASE_PENDING',
                        financial_status = 'NOT_ELIGIBLE',
                        review_note = ?,
                        verification_data = ?,
                        verified_at = CURRENT_TIMESTAMP,
                        updated_at = CURRENT_TIMESTAMP
                    WHERE id = ?;
                    """,
                    (f"Purchase pending on Google Play: {verify_res.message}", v_data, order_db_id),
                )
                updated_row = conn.execute("SELECT * FROM orders WHERE id = ?;", (order_db_id,)).fetchone()
                return True, "PURCHASE_PENDING", dict(updated_row)

        else:
            # Temporary errors, configuration issues, or timeouts: retain in PENDING_REVIEW for manual inspection
            with self.db.transaction() as conn:
                conn.execute(
                    """
                    UPDATE orders
                    SET review_note = ?,
                        updated_at = CURRENT_TIMESTAMP
                    WHERE id = ?;
                    """,
                    (f"API auto-verification inconclusive: {verify_res.message}", order_db_id),
                )
                updated_row = conn.execute("SELECT * FROM orders WHERE id = ?;", (order_db_id,)).fetchone()
                return True, "MANUAL_REVIEW_QUEUED", dict(updated_row)

    def submit_order_by_id(
        self,
        user_id: int,
        raw_order_id: str,
        reward_amount_paisa: int = 6000,
        auto_verify: bool = True,
        require_price_info: bool = False,
    ) -> Tuple[bool, str, Optional[Dict[str, Any]]]:
        """
        Validates and records an order submission using solely the Google Play Order ID.
        Uses GooglePlayService.verify_order_by_id (orders.get) to look up the order across owned packages.
        If verified and eligible, automatically determines GPC vs Coupon, rounds List Price,
        calculates category reward BDT, and atomically approves and credits user ledger.
        If invalid/canceled/refunded, rejects with 0 credit.
        If pending, saves as PENDING_REVIEW (PURCHASE_PENDING) with 0 credit.
        If price info missing and require_price_info is True, saves as PENDING_REVIEW for manual classification.
        Returns: (success: bool, status_tag: str, order_data: dict | None)
        """
        normalized_id = self.normalize_order_id(raw_order_id)
        if not normalized_id:
            return False, "INVALID_ORDER_ID", None

        # 1. Order ID Duplicate Detection Check
        dup = self.check_duplicate(normalized_id)
        if dup:
            return (
                False,
                f"DUPLICATE_FOUND: Order {normalized_id} was already submitted under {dup['order_code']}.",
                None,
            )

        order_code = f"ORD-{uuid.uuid4().hex[:8].upper()}"

        # 2. Determine if Auto-Verification is possible
        can_auto_verify = (
            auto_verify
            and self.google_play_service is not None
            and self.google_play_service.has_credentials()
        )

        if not can_auto_verify:
            # Fallback cleanly to manual review queue without attempting API calls
            with self.db.transaction() as conn:
                cursor = conn.execute(
                    """
                    INSERT INTO orders (
                        order_code, user_id, developer_reference,
                        order_id_normalized, product_description, purchase_date,
                        submission_status, verification_status, financial_status,
                        review_note
                    ) VALUES (
                        ?, ?, 'GooglePlay',
                        ?, 'Order submitted for manual review', CURRENT_TIMESTAMP,
                        'PENDING_REVIEW', 'NOT_CHECKED', 'NOT_ELIGIBLE',
                        'Auto-verification disabled or service unconfigured'
                    );
                    """,
                    (order_code, user_id, normalized_id),
                )
                order_db_id = cursor.lastrowid
                row = conn.execute("SELECT * FROM orders WHERE id = ?;", (order_db_id,)).fetchone()
                logger.info("Order %s (%s) queued for manual review (auto-verify off).", order_code, normalized_id)
                return True, "MANUAL_REVIEW_QUEUED", dict(row)

        # 3. Authoritative Google Play Lookup via orders.get
        logger.info("Invoking Google Play orders.get for orderId=%s (order_code=%s)", normalized_id, order_code)
        verify_res: VerificationResult = self.google_play_service.verify_order_by_id(normalized_id)

        # 4. Check for Purchase Token replay if API returned a purchase token
        tok_hash = None
        if verify_res.purchase_token:
            tok_hash = hash_token(verify_res.purchase_token)
            dup_token = self.check_token_duplicate(tok_hash)
            if dup_token:
                logger.warning(
                    "Replay token detected for order %s via token %s. Matched order: %s",
                    normalized_id, mask_token(verify_res.purchase_token), dup_token["order_code"],
                )
                return (
                    False,
                    f"DUPLICATE_TOKEN_FOUND: The purchase token for {normalized_id} was already redeemed under order {dup_token['order_code']}.",
                    None,
                )

        # 5. Process Verification Outcomes
        v_data = json.dumps(verify_res.sanitized_details) if verify_res.sanitized_details else None

        if verify_res.status == VerificationStatus.VERIFIED:
            list_price = verify_res.list_price
            total_price = verify_res.total_price
            detected_category = None
            rounded_amount = None
            category_rate = None
            paisa_to_credit = reward_amount_paisa

            if list_price is not None and total_price is not None:
                detected_category, diff = self.gpc_coupon_service.detect_order_category(list_price, total_price)
                if detected_category:
                    rounded_amount = self.gpc_coupon_service.round_reward_amount(list_price)
                    category_rate = self.gpc_coupon_service.get_category_rate(detected_category)
                    reward_bdt = self.gpc_coupon_service.calculate_reward_bdt(rounded_amount, detected_category, category_rate)
                    paisa_to_credit = int(reward_bdt * Decimal("100"))
            elif require_price_info:
                # Safe failure handling when price info is missing and strictly required
                with self.db.transaction() as conn:
                    cursor = conn.execute(
                        """
                        INSERT INTO orders (
                            order_code, user_id, application_package, developer_reference,
                            order_id_normalized, product_id, purchase_token_hash,
                            product_description, purchase_date,
                            submission_status, verification_status, financial_status,
                            review_note, verification_data, verified_at
                        ) VALUES (
                            ?, ?, ?, 'GooglePlay',
                            ?, ?, ?,
                            ?, CURRENT_TIMESTAMP,
                            'PENDING_REVIEW', 'NOT_CHECKED', 'NOT_ELIGIBLE',
                            'Google Play order missing price details; queued for manual classification',
                            ?, CURRENT_TIMESTAMP
                        );
                        """,
                        (
                            order_code,
                            user_id,
                            verify_res.package_name,
                            normalized_id,
                            verify_res.product_id,
                            tok_hash,
                            f"Product: {verify_res.product_id or 'Unknown'}",
                            v_data,
                        ),
                    )
                    order_db_id = cursor.lastrowid
                    row = conn.execute("SELECT * FROM orders WHERE id = ?;", (order_db_id,)).fetchone()
                    logger.info("Order %s (%s) verified but missing price details; queued for manual review.", order_code, normalized_id)
                    return True, "MANUAL_REVIEW_QUEUED", dict(row)

            item_type = detected_category or "GPC"

            # Atomically insert, approve, and credit ledger in the same transaction
            with self.db.transaction() as conn:
                cursor = conn.execute(
                    """
                    INSERT INTO orders (
                        order_code, user_id, application_package, developer_reference,
                        order_id_normalized, product_id, purchase_token_hash,
                        product_description, purchase_date, item_type,
                        list_price, total_price, rounded_amount, category_rate,
                        submission_status, verification_status, financial_status,
                        reward_amount_minor, reviewed_by, reviewed_at, review_note,
                        verification_data, verified_at
                    ) VALUES (
                        ?, ?, ?, 'GooglePlay',
                        ?, ?, ?,
                        ?, CURRENT_TIMESTAMP, ?,
                        ?, ?, ?, ?,
                        'APPROVED', 'GOOGLE_API_CONFIRMED', 'CREDITED',
                        ?, 0, CURRENT_TIMESTAMP, 'Auto-verified by Google Play Developer API orders.get',
                        ?, CURRENT_TIMESTAMP
                    );
                    """,
                    (
                        order_code,
                        user_id,
                        verify_res.package_name,
                        normalized_id,
                        verify_res.product_id,
                        tok_hash,
                        f"In-App Product: {verify_res.product_id or 'Auto-Detected'}",
                        item_type,
                        float(list_price) if list_price is not None else None,
                        float(total_price) if total_price is not None else None,
                        float(rounded_amount) if rounded_amount is not None else None,
                        float(category_rate) if category_rate is not None else None,
                        paisa_to_credit,
                        v_data,
                    ),
                )
                order_db_id = cursor.lastrowid

                # Append credit to immutable ledger with strict idempotency key
                idempotency_key = f"order_credit_{order_db_id}"
                self.ledger_service.append_entry(
                    user_id=user_id,
                    entry_type="ORDER_CREDIT",
                    amount_minor=paisa_to_credit,
                    created_by="SYSTEM_GOOGLE_PLAY_API",
                    related_order_id=order_db_id,
                    reason=f"Auto-verified {item_type} order {order_code} ({normalized_id})",
                    idempotency_key=idempotency_key,
                    conn=conn,
                )
                row = conn.execute("SELECT * FROM orders WHERE id = ?;", (order_db_id,)).fetchone()
                logger.info("Order %s (%s) verified as %s and credited with %s paisa.", order_code, normalized_id, item_type, paisa_to_credit)
                return True, "VERIFIED", dict(row)

        elif verify_res.status in (VerificationStatus.INVALID_PURCHASE, VerificationStatus.PURCHASE_CANCELED):
            with self.db.transaction() as conn:
                cursor = conn.execute(
                    """
                    INSERT INTO orders (
                        order_code, user_id, application_package, developer_reference,
                        order_id_normalized, product_id, purchase_token_hash,
                        product_description, purchase_date,
                        submission_status, verification_status, financial_status,
                        review_note, verification_data, verified_at
                    ) VALUES (
                        ?, ?, ?, 'GooglePlay',
                        ?, ?, ?,
                        ?, CURRENT_TIMESTAMP,
                        'REJECTED', 'GOOGLE_API_FAILED', 'NOT_ELIGIBLE',
                        ?, ?, CURRENT_TIMESTAMP
                    );
                    """,
                    (
                        order_code,
                        user_id,
                        verify_res.package_name,
                        normalized_id,
                        verify_res.product_id,
                        tok_hash,
                        f"Product: {verify_res.product_id or 'Unknown'}",
                        f"Rejected by Google Play: {verify_res.message}",
                        v_data,
                    ),
                )
                order_db_id = cursor.lastrowid
                row = conn.execute("SELECT * FROM orders WHERE id = ?;", (order_db_id,)).fetchone()
                logger.warning("Order %s (%s) rejected by Google Play API: %s", order_code, normalized_id, verify_res.message)
                return True, "REJECTED_BY_API", dict(row)

        elif verify_res.status == VerificationStatus.PURCHASE_PENDING:
            with self.db.transaction() as conn:
                cursor = conn.execute(
                    """
                    INSERT INTO orders (
                        order_code, user_id, application_package, developer_reference,
                        order_id_normalized, product_id, purchase_token_hash,
                        product_description, purchase_date,
                        submission_status, verification_status, financial_status,
                        review_note, verification_data, verified_at
                    ) VALUES (
                        ?, ?, ?, 'GooglePlay',
                        ?, ?, ?,
                        ?, CURRENT_TIMESTAMP,
                        'PENDING_REVIEW', 'PURCHASE_PENDING', 'NOT_ELIGIBLE',
                        ?, ?, CURRENT_TIMESTAMP
                    );
                    """,
                    (
                        order_code,
                        user_id,
                        verify_res.package_name,
                        normalized_id,
                        verify_res.product_id,
                        tok_hash,
                        f"Product: {verify_res.product_id or 'Unknown'}",
                        f"Payment pending on Google Play: {verify_res.message}",
                        v_data,
                    ),
                )
                order_db_id = cursor.lastrowid
                row = conn.execute("SELECT * FROM orders WHERE id = ?;", (order_db_id,)).fetchone()
                logger.info("Order %s (%s) payment pending on Google Play.", order_code, normalized_id)
                return True, "PURCHASE_PENDING", dict(row)

        else:
            # Temporary errors, configuration issues, timeouts, or unowned app: retain in PENDING_REVIEW for manual inspection
            with self.db.transaction() as conn:
                cursor = conn.execute(
                    """
                    INSERT INTO orders (
                        order_code, user_id, application_package, developer_reference,
                        order_id_normalized, product_id, purchase_token_hash,
                        product_description, purchase_date,
                        submission_status, verification_status, financial_status,
                        review_note, verification_data, verified_at
                    ) VALUES (
                        ?, ?, ?, 'GooglePlay',
                        ?, ?, ?,
                        ?, CURRENT_TIMESTAMP,
                        'PENDING_REVIEW', 'NOT_CHECKED', 'NOT_ELIGIBLE',
                        ?, ?, CURRENT_TIMESTAMP
                    );
                    """,
                    (
                        order_code,
                        user_id,
                        verify_res.package_name,
                        normalized_id,
                        verify_res.product_id,
                        tok_hash,
                        f"Product: {verify_res.product_id or 'Unknown'}",
                        f"API auto-verification inconclusive: {verify_res.message}",
                        v_data,
                    ),
                )
                order_db_id = cursor.lastrowid
                row = conn.execute("SELECT * FROM orders WHERE id = ?;", (order_db_id,)).fetchone()
                logger.info("Order %s (%s) retained in PENDING_REVIEW: %s", order_code, normalized_id, verify_res.message)
                return True, "MANUAL_REVIEW_QUEUED", dict(row)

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

            if decision == "REFUND":
                refund_ok, refund_msg, _ = self.process_order_refund(order_code, admin_telegram_id, review_note)
                return refund_ok, refund_msg

            if decision == "APPROVE":
                # Use stored calculated reward if present, otherwise fallback to supplied reward_amount_paisa
                stored_paisa = int(order["reward_amount_minor"] or 0) if "reward_amount_minor" in order.keys() else 0
                final_paisa = stored_paisa if stored_paisa > 0 else reward_amount_paisa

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
                    (final_paisa, admin_telegram_id, review_note, order_id),
                )

                # Append credit to immutable ledger
                idempotency_key = f"order_credit_{order_id}"
                self.ledger_service.append_entry(
                    user_id=user_id,
                    entry_type="ORDER_CREDIT",
                    amount_minor=final_paisa,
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

    def process_order_refund(
        self,
        order_code: str,
        admin_telegram_id: int = 0,
        reason: str = "Order refunded by Google Play or admin reversal",
    ) -> Tuple[bool, str, Optional[Dict[str, Any]]]:
        """
        Processes an authoritative refund for an order.
        1. Validates order existence and ensures it has not already been refunded.
        2. Atomically transitions submission_status to 'REFUNDED' and financial_status to 'REVERSED'.
        3. Appends an immutable REVERSAL entry to the ledger to deduct previously credited funds.
        4. Balances (Available vs Refunded) for GPC or Coupon automatically update proportionately.
        """
        with self.db.transaction() as conn:
            cursor = conn.execute(
                "SELECT * FROM orders WHERE order_code = ?;",
                (order_code,),
            )
            order = cursor.fetchone()
            if not order:
                return False, "ORDER_NOT_FOUND", None

            order_dict = dict(order)
            if order_dict.get("submission_status") == "REFUNDED" or order_dict.get("financial_status") in ("REVERSED", "REFUNDED"):
                return False, "ALREADY_REFUNDED", order_dict

            order_id = int(order_dict["id"])
            user_id = int(order_dict["user_id"])
            prev_financial_status = order_dict.get("financial_status")
            reward_minor = int(order_dict.get("reward_amount_minor") or 0)

            conn.execute(
                """
                UPDATE orders
                SET submission_status = 'REFUNDED',
                    financial_status = 'REVERSED',
                    reviewed_by = ?,
                    reviewed_at = CURRENT_TIMESTAMP,
                    review_note = ?,
                    updated_at = CURRENT_TIMESTAMP
                WHERE id = ?;
                """,
                (admin_telegram_id, reason, order_id),
            )

            # If the order was credited, append a REVERSAL entry to the ledger
            if prev_financial_status == "CREDITED" and reward_minor > 0:
                idempotency_key = f"order_refund_reversal_{order_id}"
                self.ledger_service.append_entry(
                    user_id=user_id,
                    entry_type="REVERSAL",
                    amount_minor=-abs(reward_minor),
                    created_by=str(admin_telegram_id or "SYSTEM_REFUND"),
                    related_order_id=order_id,
                    reason=f"Refund reversal for order {order_code}: {reason}",
                    idempotency_key=idempotency_key,
                    conn=conn,
                )

            updated_row = conn.execute("SELECT * FROM orders WHERE id = ?;", (order_id,)).fetchone()
            logger.info("Order %s successfully refunded. Reversal of %s paisa recorded.", order_code, reward_minor)
            return True, "REFUNDED", dict(updated_row)

