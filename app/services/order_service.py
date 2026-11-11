"""
Order submission, duplicate validation, and administrative review service.
Enforces strict separation of submission, verification, and financial statuses.
"""

import json
import logging
import re
from datetime import datetime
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
    _runtime_orders: Dict[str, Dict[str, Any]] = {}

    def __init__(
        self,
        db: Optional[Database] = None,
        ledger_service: Optional[LedgerService] = None,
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
        """Checks if a normalized order ID has already been submitted and is active/approved. Includes claimant details."""
        if not normalized_id:
            return None
        if self.db is not None:
            try:
                with self.db.get_connection() as conn:
                    cursor = conn.execute(
                        """
                        SELECT o.*, u.username, u.telegram_id, u.first_name
                        FROM orders o
                        JOIN users u ON o.user_id = u.id
                        WHERE o.order_id_normalized = ?
                        AND o.submission_status IN ('APPROVED', 'PENDING_REVIEW', 'UNDER_INVESTIGATION');
                        """,
                        (normalized_id,),
                    )
                    row = cursor.fetchone()
                    if row:
                        return dict(row)
                    return None
            except Exception:
                pass

        for o in self._runtime_orders.values():
            if o.get("order_id_normalized") == normalized_id and o.get("submission_status") in ('APPROVED', 'PENDING_REVIEW', 'UNDER_INVESTIGATION'):
                return dict(o)
        return None

    def check_token_duplicate(self, token_hash: str) -> Optional[Dict[str, Any]]:
        """Checks if a purchase token hash has already been used across any active/approved order."""
        if not token_hash:
            return None
        if self.db is not None:
            try:
                with self.db.get_connection() as conn:
                    cursor = conn.execute(
                        """
                        SELECT o.*, u.username, u.telegram_id, u.first_name
                        FROM orders o
                        JOIN users u ON o.user_id = u.id
                        WHERE o.purchase_token_hash = ?
                        AND o.submission_status IN ('APPROVED', 'PENDING_REVIEW', 'UNDER_INVESTIGATION');
                        """,
                        (token_hash,),
                    )
                    row = cursor.fetchone()
                    if row:
                        return dict(row)
                    return None
            except Exception:
                pass

        for o in self._runtime_orders.values():
            if o.get("purchase_token_hash") == token_hash and o.get("submission_status") in ('APPROVED', 'PENDING_REVIEW', 'UNDER_INVESTIGATION'):
                return dict(o)
        return None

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

        order_dict = {
            "id": len(self._runtime_orders) + 1,
            "order_code": order_code,
            "user_id": user_id,
            "application_package": pkg,
            "developer_reference": developer_reference.strip(),
            "order_id_normalized": normalized_id,
            "product_id": sku if sku else None,
            "purchase_token_hash": tok_hash,
            "product_description": product_description.strip(),
            "purchase_date": purchase_date.strip(),
            "evidence_file_id": evidence_file_id,
            "submission_status": "PENDING_REVIEW",
            "verification_status": "NOT_CHECKED",
            "financial_status": "NOT_ELIGIBLE",
            "reward_amount_minor": 0,
            "reviewed_by": None,
            "reviewed_at": None,
            "review_note": None,
            "verification_data": None,
            "verified_at": None,
            "created_at": datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S"),
            "updated_at": datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S"),
        }
        self._runtime_orders[order_code] = order_dict
        order_db_id = order_dict["id"]
        order_data = dict(order_dict)

        if self.db is not None:
            try:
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
                    order_dict["id"] = order_db_id
                    row = conn.execute("SELECT * FROM orders WHERE id = ?;", (order_db_id,)).fetchone()
                    order_data = dict(row)
            except Exception as exc:
                logger.warning("DB insert order fallback to in-memory: %s", exc)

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
            v_data = json.dumps(verify_res.sanitized_details) if verify_res.sanitized_details else None
            order_dict["submission_status"] = "APPROVED"
            order_dict["verification_status"] = "GOOGLE_API_CONFIRMED"
            order_dict["financial_status"] = "CREDITED"
            order_dict["reward_amount_minor"] = reward_amount_paisa
            order_dict["reviewed_by"] = 0
            order_dict["reviewed_at"] = datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S")
            order_dict["review_note"] = "Auto-verified by Google Play Developer API"
            order_dict["verification_data"] = v_data
            order_dict["verified_at"] = datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S")
            order_dict["updated_at"] = datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S")

            if self.db is not None:
                try:
                    with self.db.transaction() as conn:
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

                        idempotency_key = f"order_credit_{order_db_id}"
                        if self.ledger_service:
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
                except Exception as exc:
                    logger.warning("DB order verify fallback to in-memory: %s", exc)

            if self.ledger_service:
                self.ledger_service.append_entry(
                    user_id=user_id,
                    entry_type="ORDER_CREDIT",
                    amount_minor=reward_amount_paisa,
                    created_by="SYSTEM_GOOGLE_PLAY_API",
                    related_order_id=order_db_id,
                    reason=f"Auto-verified order {order_code}",
                    idempotency_key=f"order_credit_{order_db_id}",
                )
            return True, "VERIFIED", dict(order_dict)

        elif verify_res.status in (VerificationStatus.INVALID_PURCHASE, VerificationStatus.PURCHASE_CANCELED):
            v_data = json.dumps(verify_res.sanitized_details) if verify_res.sanitized_details else None
            order_dict["submission_status"] = "REJECTED"
            order_dict["verification_status"] = "GOOGLE_API_FAILED"
            order_dict["financial_status"] = "NOT_ELIGIBLE"
            order_dict["review_note"] = f"Auto-verification failed: {verify_res.message}"
            order_dict["verification_data"] = v_data
            order_dict["verified_at"] = datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S")
            order_dict["updated_at"] = datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S")

            if self.db is not None:
                try:
                    with self.db.transaction() as conn:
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
                except Exception as exc:
                    logger.warning("DB reject order fallback to in-memory: %s", exc)
            return True, "REJECTED_BY_API", dict(order_dict)

        elif verify_res.status == VerificationStatus.PURCHASE_PENDING:
            v_data = json.dumps(verify_res.sanitized_details) if verify_res.sanitized_details else None
            order_dict["submission_status"] = "PENDING_REVIEW"
            order_dict["verification_status"] = "PURCHASE_PENDING"
            order_dict["financial_status"] = "NOT_ELIGIBLE"
            order_dict["review_note"] = f"Purchase pending on Google Play: {verify_res.message}"
            order_dict["verification_data"] = v_data
            order_dict["verified_at"] = datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S")
            order_dict["updated_at"] = datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S")

            if self.db is not None:
                try:
                    with self.db.transaction() as conn:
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
                except Exception as exc:
                    logger.warning("DB pending order fallback to in-memory: %s", exc)
            return True, "PURCHASE_PENDING", dict(order_dict)

        else:
            # Temporary errors, configuration issues, or timeouts: retain in PENDING_REVIEW for manual inspection
            order_dict["review_note"] = f"API auto-verification inconclusive: {verify_res.message}"
            order_dict["updated_at"] = datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S")

            if self.db is not None:
                try:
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
                except Exception as exc:
                    logger.warning("DB inconclusive order fallback to in-memory: %s", exc)
            return True, "MANUAL_REVIEW_QUEUED", dict(order_dict)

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
            claimant = f"@{dup['username']}" if dup.get("username") else (f"user (ID: {dup.get('telegram_id')})" if dup.get("telegram_id") else f"order {dup['order_code']}")
            return (
                False,
                f"DUPLICATE_FOUND: This order ID was already submitted by {claimant}. Each order can only be claimed once.",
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
            order_dict = {
                "id": len(self._runtime_orders) + 1,
                "order_code": order_code,
                "user_id": user_id,
                "developer_reference": "GooglePlay",
                "order_id_normalized": normalized_id,
                "product_description": "Order submitted for manual review",
                "purchase_date": datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S"),
                "submission_status": "PENDING_REVIEW",
                "verification_status": "NOT_CHECKED",
                "financial_status": "NOT_ELIGIBLE",
                "review_note": "Auto-verification disabled or service unconfigured",
                "created_at": datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S"),
                "updated_at": datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S"),
            }
            self._runtime_orders[order_code] = order_dict

            if self.db is not None:
                try:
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
                        order_dict["id"] = order_db_id
                        row = conn.execute("SELECT * FROM orders WHERE id = ?;", (order_db_id,)).fetchone()
                        logger.info("Order %s (%s) queued for manual review (auto-verify off).", order_code, normalized_id)
                        return True, "MANUAL_REVIEW_QUEUED", dict(row)
                except Exception as exc:
                    logger.warning("DB auto-verify disabled order fallback to in-memory: %s", exc)

            logger.info("Order %s (%s) queued for manual review (auto-verify off, in-memory).", order_code, normalized_id)
            return True, "MANUAL_REVIEW_QUEUED", dict(order_dict)

        # 3. Authoritative Google Play Lookup via orders.get
        logger.info("Invoking Google Play orders.get for orderId=%s (order_code=%s)", normalized_id, order_code)
        verify_res: VerificationResult = self.google_play_service.verify_order_by_id(normalized_id)

        # 4. Check for Purchase Token replay if API returned a purchase token
        tok_hash = None
        if verify_res.purchase_token:
            tok_hash = hash_token(verify_res.purchase_token)
            dup_token = self.check_token_duplicate(tok_hash)
            if dup_token:
                claimant_tok = f"@{dup_token['username']}" if dup_token.get("username") else (f"user (ID: {dup_token.get('telegram_id')})" if dup_token.get("telegram_id") else f"order {dup_token['order_code']}")
                logger.warning(
                    "Replay token detected for order %s via token %s. Matched order: %s",
                    normalized_id, mask_token(verify_res.purchase_token), dup_token["order_code"],
                )
                return (
                    False,
                    f"DUPLICATE_TOKEN_FOUND: The purchase token for {normalized_id} was already redeemed by {claimant_tok}.",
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
                else:
                    # Unclassifiable prices: safely route to manual review queue
                    order_dict = {
                        "id": len(self._runtime_orders) + 1,
                        "order_code": order_code,
                        "user_id": user_id,
                        "application_package": verify_res.package_name,
                        "developer_reference": "GooglePlay",
                        "order_id_normalized": normalized_id,
                        "product_id": verify_res.product_id,
                        "purchase_token_hash": tok_hash,
                        "product_description": f"Product: {verify_res.product_id or 'Unknown'}",
                        "purchase_date": datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S"),
                        "submission_status": "PENDING_REVIEW",
                        "verification_status": "NOT_CHECKED",
                        "financial_status": "NOT_ELIGIBLE",
                        "review_note": "Order prices unclassifiable; queued for manual classification",
                        "verification_data": v_data,
                        "verified_at": datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S"),
                        "created_at": datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S"),
                        "updated_at": datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S"),
                    }
                    self._runtime_orders[order_code] = order_dict

                    if self.db is not None:
                        try:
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
                                        'Order prices unclassifiable; queued for manual classification',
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
                                order_dict["id"] = order_db_id
                                row = conn.execute("SELECT * FROM orders WHERE id = ?;", (order_db_id,)).fetchone()
                                logger.info("Order %s (%s) held in PENDING_REVIEW: prices unclassifiable.", order_code, normalized_id)
                                return True, "MANUAL_REVIEW_QUEUED", dict(row)
                        except Exception as exc:
                            logger.warning("DB unclassifiable order fallback to in-memory: %s", exc)

                    logger.info("Order %s (%s) held in PENDING_REVIEW: prices unclassifiable (in-memory).", order_code, normalized_id)
                    return True, "MANUAL_REVIEW_QUEUED", dict(order_dict)

            elif require_price_info:
                # Safe failure handling when price info is missing and strictly required
                order_dict = {
                    "id": len(self._runtime_orders) + 1,
                    "order_code": order_code,
                    "user_id": user_id,
                    "application_package": verify_res.package_name,
                    "developer_reference": "GooglePlay",
                    "order_id_normalized": normalized_id,
                    "product_id": verify_res.product_id,
                    "purchase_token_hash": tok_hash,
                    "product_description": f"Product: {verify_res.product_id or 'Unknown'}",
                    "purchase_date": datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S"),
                    "submission_status": "PENDING_REVIEW",
                    "verification_status": "NOT_CHECKED",
                    "financial_status": "NOT_ELIGIBLE",
                    "review_note": "Google Play order missing price details; queued for manual classification",
                    "verification_data": v_data,
                    "verified_at": datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S"),
                    "created_at": datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S"),
                    "updated_at": datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S"),
                }
                self._runtime_orders[order_code] = order_dict

                if self.db is not None:
                    try:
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
                            order_dict["id"] = order_db_id
                            row = conn.execute("SELECT * FROM orders WHERE id = ?;", (order_db_id,)).fetchone()
                            logger.info("Order %s (%s) verified but missing price details; queued for manual review.", order_code, normalized_id)
                            return True, "MANUAL_REVIEW_QUEUED", dict(row)
                    except Exception as exc:
                        logger.warning("DB missing price order fallback to in-memory: %s", exc)

                logger.info("Order %s (%s) verified but missing price details (in-memory).", order_code, normalized_id)
                return True, "MANUAL_REVIEW_QUEUED", dict(order_dict)

            item_type = detected_category or "GPC"

            order_dict = {
                "id": len(self._runtime_orders) + 1,
                "order_code": order_code,
                "user_id": user_id,
                "application_package": verify_res.package_name,
                "developer_reference": "GooglePlay",
                "order_id_normalized": normalized_id,
                "product_id": verify_res.product_id,
                "purchase_token_hash": tok_hash,
                "product_description": f"In-App Product: {verify_res.product_id or 'Auto-Detected'}",
                "purchase_date": datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S"),
                "item_type": item_type,
                "list_price": float(list_price) if list_price is not None else None,
                "total_price": float(total_price) if total_price is not None else None,
                "rounded_amount": float(rounded_amount) if rounded_amount is not None else None,
                "category_rate": float(category_rate) if category_rate is not None else None,
                "submission_status": "APPROVED",
                "verification_status": "GOOGLE_API_CONFIRMED",
                "financial_status": "CREDITED",
                "reward_amount_minor": paisa_to_credit,
                "reviewed_by": 0,
                "reviewed_at": datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S"),
                "review_note": "Auto-verified by Google Play Developer API orders.get",
                "verification_data": v_data,
                "verified_at": datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S"),
                "created_at": datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S"),
                "updated_at": datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S"),
            }
            self._runtime_orders[order_code] = order_dict
            order_db_id = order_dict["id"]

            if self.db is not None:
                try:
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
                        order_dict["id"] = order_db_id

                        # Append credit to immutable ledger with strict idempotency key
                        idempotency_key = f"order_credit_{order_db_id}"
                        if self.ledger_service:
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
                except Exception as exc:
                    logger.warning("DB verified order insert fallback to in-memory: %s", exc)

            if self.ledger_service:
                self.ledger_service.append_entry(
                    user_id=user_id,
                    entry_type="ORDER_CREDIT",
                    amount_minor=paisa_to_credit,
                    created_by="SYSTEM_GOOGLE_PLAY_API",
                    related_order_id=order_db_id,
                    reason=f"Auto-verified {item_type} order {order_code} ({normalized_id})",
                    idempotency_key=f"order_credit_{order_db_id}",
                )
            logger.info("Order %s (%s) verified as %s and credited with %s paisa (in-memory).", order_code, normalized_id, item_type, paisa_to_credit)
            return True, "VERIFIED", dict(order_dict)

        elif verify_res.status in (VerificationStatus.INVALID_PURCHASE, VerificationStatus.PURCHASE_CANCELED):
            order_dict = {
                "id": len(self._runtime_orders) + 1,
                "order_code": order_code,
                "user_id": user_id,
                "application_package": verify_res.package_name,
                "developer_reference": "GooglePlay",
                "order_id_normalized": normalized_id,
                "product_id": verify_res.product_id,
                "purchase_token_hash": tok_hash,
                "product_description": f"Product: {verify_res.product_id or 'Unknown'}",
                "purchase_date": datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S"),
                "submission_status": "REJECTED",
                "verification_status": "GOOGLE_API_FAILED",
                "financial_status": "NOT_ELIGIBLE",
                "review_note": f"Rejected by Google Play: {verify_res.message}",
                "verification_data": v_data,
                "verified_at": datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S"),
                "created_at": datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S"),
                "updated_at": datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S"),
            }
            self._runtime_orders[order_code] = order_dict

            if self.db is not None:
                try:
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
                        order_dict["id"] = order_db_id
                        row = conn.execute("SELECT * FROM orders WHERE id = ?;", (order_db_id,)).fetchone()
                        logger.warning("Order %s (%s) rejected by Google Play API: %s", order_code, normalized_id, verify_res.message)
                        return True, "REJECTED_BY_API", dict(row)
                except Exception as exc:
                    logger.warning("DB rejected order fallback to in-memory: %s", exc)

            logger.warning("Order %s (%s) rejected by Google Play API (in-memory): %s", order_code, normalized_id, verify_res.message)
            return True, "REJECTED_BY_API", dict(order_dict)

        elif verify_res.status == VerificationStatus.PURCHASE_PENDING:
            order_dict = {
                "id": len(self._runtime_orders) + 1,
                "order_code": order_code,
                "user_id": user_id,
                "application_package": verify_res.package_name,
                "developer_reference": "GooglePlay",
                "order_id_normalized": normalized_id,
                "product_id": verify_res.product_id,
                "purchase_token_hash": tok_hash,
                "product_description": f"Product: {verify_res.product_id or 'Unknown'}",
                "purchase_date": datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S"),
                "submission_status": "PENDING_REVIEW",
                "verification_status": "PURCHASE_PENDING",
                "financial_status": "NOT_ELIGIBLE",
                "review_note": f"Payment pending on Google Play: {verify_res.message}",
                "verification_data": v_data,
                "verified_at": datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S"),
                "created_at": datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S"),
                "updated_at": datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S"),
            }
            self._runtime_orders[order_code] = order_dict

            if self.db is not None:
                try:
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
                        order_dict["id"] = order_db_id
                        row = conn.execute("SELECT * FROM orders WHERE id = ?;", (order_db_id,)).fetchone()
                        logger.info("Order %s (%s) payment pending on Google Play.", order_code, normalized_id)
                        return True, "PURCHASE_PENDING", dict(row)
                except Exception as exc:
                    logger.warning("DB pending order fallback to in-memory: %s", exc)

            logger.info("Order %s (%s) payment pending on Google Play (in-memory).", order_code, normalized_id)
            return True, "PURCHASE_PENDING", dict(order_dict)

        else:
            # Temporary errors, configuration issues, timeouts, or unowned app: retain in PENDING_REVIEW for manual inspection
            order_dict = {
                "id": len(self._runtime_orders) + 1,
                "order_code": order_code,
                "user_id": user_id,
                "application_package": verify_res.package_name,
                "developer_reference": "GooglePlay",
                "order_id_normalized": normalized_id,
                "product_id": verify_res.product_id,
                "purchase_token_hash": tok_hash,
                "product_description": f"Product: {verify_res.product_id or 'Unknown'}",
                "purchase_date": datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S"),
                "submission_status": "PENDING_REVIEW",
                "verification_status": "NOT_CHECKED",
                "financial_status": "NOT_ELIGIBLE",
                "review_note": f"API auto-verification inconclusive: {verify_res.message}",
                "verification_data": v_data,
                "verified_at": datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S"),
                "created_at": datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S"),
                "updated_at": datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S"),
            }
            self._runtime_orders[order_code] = order_dict

            if self.db is not None:
                try:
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
                        order_dict["id"] = order_db_id
                        row = conn.execute("SELECT * FROM orders WHERE id = ?;", (order_db_id,)).fetchone()
                        logger.info("Order %s (%s) retained in PENDING_REVIEW: %s", order_code, normalized_id, verify_res.message)
                        return True, "MANUAL_REVIEW_QUEUED", dict(row)
                except Exception as exc:
                    logger.warning("DB inconclusive order fallback to in-memory: %s", exc)

            logger.info("Order %s (%s) retained in PENDING_REVIEW (in-memory): %s", order_code, normalized_id, verify_res.message)
            return True, "MANUAL_REVIEW_QUEUED", dict(order_dict)

    def list_user_orders(
        self, user_id: int, limit: int = 10, offset: int = 0
    ) -> List[Dict[str, Any]]:
        if self.db is not None:
            try:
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
            except Exception:
                pass
        orders = [dict(o) for o in self._runtime_orders.values() if o.get("user_id") == user_id]
        orders.sort(key=lambda x: x.get("created_at") or "", reverse=True)
        return orders[offset:offset + limit]

    def count_user_orders(self, user_id: int) -> int:
        if self.db is not None:
            try:
                with self.db.get_connection() as conn:
                    cursor = conn.execute(
                        "SELECT COUNT(*) as cnt FROM orders WHERE user_id = ?;",
                        (user_id,),
                    )
                    row = cursor.fetchone()
                    return int(row["cnt"]) if row else 0
            except Exception:
                pass
        return sum(1 for o in self._runtime_orders.values() if o.get("user_id") == user_id)

    def get_order_by_code(self, order_code: str) -> Optional[Dict[str, Any]]:
        if self.db is not None:
            try:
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
                    if row:
                        return dict(row)
                    return None
            except Exception:
                pass
        o = self._runtime_orders.get(order_code)
        if not o:
            return None
        res = dict(o)
        from app.services.user_service import UserService
        u = UserService._runtime_users_by_id.get(res.get("user_id"))
        if u:
            res.setdefault("telegram_id", u.get("telegram_id"))
            res.setdefault("username", u.get("username"))
            res.setdefault("first_name", u.get("first_name"))
        return res

    def get_pending_orders(self, limit: int = 20) -> List[Dict[str, Any]]:
        if self.db is not None:
            try:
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
            except Exception:
                pass
        pending = [dict(o) for o in self._runtime_orders.values() if o.get("submission_status") == "PENDING_REVIEW"]
        pending.sort(key=lambda x: x.get("created_at") or "")
        from app.services.user_service import UserService
        for p in pending:
            u = UserService._runtime_users_by_id.get(p.get("user_id"))
            if u:
                p.setdefault("telegram_id", u.get("telegram_id"))
                p.setdefault("username", u.get("username"))
        return pending[:limit]

    def count_pending_orders(self) -> int:
        if self.db is not None:
            try:
                with self.db.get_connection() as conn:
                    cursor = conn.execute(
                        "SELECT COUNT(*) as cnt FROM orders WHERE submission_status = 'PENDING_REVIEW';"
                    )
                    row = cursor.fetchone()
                    return int(row["cnt"]) if row else 0
            except Exception:
                pass
        return sum(1 for o in self._runtime_orders.values() if o.get("submission_status") == "PENDING_REVIEW")

    def search_order(self, query: str) -> Optional[Dict[str, Any]]:
        """Looks up an order by normalized order ID or internal order code, including claimant details."""
        q = (query or "").strip()
        norm_id = self.normalize_order_id(q)
        if self.db is not None:
            try:
                with self.db.get_connection() as conn:
                    cursor = conn.execute(
                        """
                        SELECT o.*, u.telegram_id, u.username, u.first_name
                        FROM orders o
                        JOIN users u ON o.user_id = u.id
                        WHERE o.order_id_normalized = ? OR o.order_code = ? OR o.order_id_normalized = ?;
                        """,
                        (norm_id, q, q),
                    )
                    row = cursor.fetchone()
                    if row:
                        return dict(row)
                    return None
            except Exception:
                pass
        for o in self._runtime_orders.values():
            if o.get("order_id_normalized") == norm_id or o.get("order_code") == q or o.get("order_id_normalized") == q:
                res = dict(o)
                from app.services.user_service import UserService
                u = UserService._runtime_users_by_id.get(res.get("user_id"))
                if u:
                    res.setdefault("telegram_id", u.get("telegram_id"))
                    res.setdefault("username", u.get("username"))
                    res.setdefault("first_name", u.get("first_name"))
                return res
        return None

    def get_all_submitted_orders(self, user_id: int) -> List[Dict[str, Any]]:
        """Retrieves all submitted orders for a user ordered newest first."""
        if self.db is not None:
            try:
                with self.db.get_connection() as conn:
                    cursor = conn.execute(
                        """
                        SELECT * FROM orders
                        WHERE user_id = ?
                        ORDER BY created_at DESC;
                        """,
                        (user_id,),
                    )
                    return [dict(r) for r in cursor.fetchall()]
            except Exception:
                pass
        user_orders = [dict(o) for o in self._runtime_orders.values() if o.get("user_id") == user_id]
        user_orders.sort(key=lambda x: x.get("created_at") or "", reverse=True)
        return user_orders

    def get_refunded_orders(self, user_id: int) -> List[Dict[str, Any]]:
        """Retrieves all refunded/reversed orders for a user."""
        if self.db is not None:
            try:
                with self.db.get_connection() as conn:
                    cursor = conn.execute(
                        """
                        SELECT * FROM orders
                        WHERE user_id = ? AND (submission_status = 'REFUNDED' OR financial_status = 'REVERSED')
                        ORDER BY updated_at DESC;
                        """,
                        (user_id,),
                    )
                    return [dict(r) for r in cursor.fetchall()]
            except Exception:
                pass
        refunded = [dict(o) for o in self._runtime_orders.values() if o.get("user_id") == user_id and (o.get("submission_status") == "REFUNDED" or o.get("financial_status") in ("REVERSED", "REFUNDED"))]
        refunded.sort(key=lambda x: x.get("updated_at") or x.get("created_at") or "", reverse=True)
        return refunded

    def get_rejected_orders(self, user_id: int) -> List[Dict[str, Any]]:
        """Retrieves all rejected orders for a user."""
        if self.db is not None:
            try:
                with self.db.get_connection() as conn:
                    cursor = conn.execute(
                        """
                        SELECT * FROM orders
                        WHERE user_id = ? AND (submission_status = 'REJECTED' OR verification_status IN ('GOOGLE_API_FAILED', 'UNVERIFIABLE'))
                        ORDER BY created_at DESC;
                        """,
                        (user_id,),
                    )
                    return [dict(r) for r in cursor.fetchall()]
            except Exception:
                pass
        rejected = [dict(o) for o in self._runtime_orders.values() if o.get("user_id") == user_id and (o.get("submission_status") == "REJECTED" or o.get("verification_status") in ("GOOGLE_API_FAILED", "UNVERIFIABLE"))]
        rejected.sort(key=lambda x: x.get("created_at") or "", reverse=True)
        return rejected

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
        if self.db is not None:
            try:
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
                        stored_paisa = int(order["reward_amount_minor"] or 0) if "reward_amount_minor" in order.keys() else 0
                        final_paisa = stored_paisa if stored_paisa > 0 else reward_amount_paisa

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

                        idempotency_key = f"order_credit_{order_id}"
                        if self.ledger_service:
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
                        if order_code in self._runtime_orders:
                            self._runtime_orders[order_code]["submission_status"] = "APPROVED"
                            self._runtime_orders[order_code]["verification_status"] = "MANUAL_REVIEW"
                            self._runtime_orders[order_code]["financial_status"] = "CREDITED"
                            self._runtime_orders[order_code]["reward_amount_minor"] = final_paisa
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
                        if order_code in self._runtime_orders:
                            self._runtime_orders[order_code]["submission_status"] = "REJECTED"
                            self._runtime_orders[order_code]["verification_status"] = "INSUFFICIENT_EVIDENCE"
                            self._runtime_orders[order_code]["financial_status"] = "NOT_ELIGIBLE"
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
                        if order_code in self._runtime_orders:
                            self._runtime_orders[order_code]["submission_status"] = "NEEDS_INFORMATION"
                        return True, "NEEDS_INFORMATION"

                    return False, f"UNKNOWN_DECISION: {decision}"
            except Exception as exc:
                logger.warning("DB admin_review_order fallback to in-memory: %s", exc)

        # In-Memory fallback execution
        mem_order = self._runtime_orders.get(order_code)
        if not mem_order:
            return False, "ORDER_NOT_FOUND"

        if mem_order.get("submission_status") != "PENDING_REVIEW":
            return False, f"ALREADY_REVIEWED: Current status is {mem_order.get('submission_status')}"

        order_id = int(mem_order.get("id") or 1)
        user_id = int(mem_order.get("user_id") or 1)

        if decision == "REFUND":
            refund_ok, refund_msg, _ = self.process_order_refund(order_code, admin_telegram_id, review_note)
            return refund_ok, refund_msg

        if decision == "APPROVE":
            stored_paisa = int(mem_order.get("reward_amount_minor") or 0)
            final_paisa = stored_paisa if stored_paisa > 0 else reward_amount_paisa

            mem_order["submission_status"] = "APPROVED"
            mem_order["verification_status"] = "MANUAL_REVIEW"
            mem_order["financial_status"] = "CREDITED"
            mem_order["reward_amount_minor"] = final_paisa
            mem_order["reviewed_by"] = admin_telegram_id
            mem_order["reviewed_at"] = datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S")
            mem_order["review_note"] = review_note
            mem_order["updated_at"] = datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S")

            if self.ledger_service:
                self.ledger_service.append_entry(
                    user_id=user_id,
                    entry_type="ORDER_CREDIT",
                    amount_minor=final_paisa,
                    created_by=str(admin_telegram_id),
                    related_order_id=order_id,
                    reason=f"Approved order {order_code}",
                    idempotency_key=f"order_credit_{order_id}",
                )
            return True, "APPROVED"

        elif decision == "REJECT":
            mem_order["submission_status"] = "REJECTED"
            mem_order["verification_status"] = "INSUFFICIENT_EVIDENCE"
            mem_order["financial_status"] = "NOT_ELIGIBLE"
            mem_order["reviewed_by"] = admin_telegram_id
            mem_order["reviewed_at"] = datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S")
            mem_order["review_note"] = review_note
            mem_order["updated_at"] = datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S")
            return True, "REJECTED"

        elif decision == "NEEDS_INFO":
            mem_order["submission_status"] = "NEEDS_INFORMATION"
            mem_order["reviewed_by"] = admin_telegram_id
            mem_order["reviewed_at"] = datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S")
            mem_order["review_note"] = review_note
            mem_order["updated_at"] = datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S")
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
        mem_order = self._runtime_orders.get(order_code)
        if self.db is not None:
            try:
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
                    if prev_financial_status == "CREDITED" and reward_minor > 0 and self.ledger_service:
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
                    res = dict(updated_row)
                    if mem_order:
                        mem_order.update(res)
                    else:
                        self._runtime_orders[order_code] = res
                    logger.info("Order %s successfully refunded. Reversal of %s paisa recorded.", order_code, reward_minor)
                    return True, "REFUNDED", res
            except Exception as exc:
                logger.warning("DB process_order_refund fallback to in-memory: %s", exc)

        # In-Memory fallback execution
        if not mem_order:
            return False, "ORDER_NOT_FOUND", None

        if mem_order.get("submission_status") == "REFUNDED" or mem_order.get("financial_status") in ("REVERSED", "REFUNDED"):
            return False, "ALREADY_REFUNDED", dict(mem_order)

        order_id = int(mem_order.get("id") or 1)
        user_id = int(mem_order.get("user_id") or 1)
        prev_financial_status = mem_order.get("financial_status")
        reward_minor = int(mem_order.get("reward_amount_minor") or 0)

        mem_order["submission_status"] = "REFUNDED"
        mem_order["financial_status"] = "REVERSED"
        mem_order["reviewed_by"] = admin_telegram_id
        mem_order["reviewed_at"] = datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S")
        mem_order["review_note"] = reason
        mem_order["updated_at"] = datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S")

        if prev_financial_status == "CREDITED" and reward_minor > 0 and self.ledger_service:
            idempotency_key = f"order_refund_reversal_{order_id}"
            self.ledger_service.append_entry(
                user_id=user_id,
                entry_type="REVERSAL",
                amount_minor=-abs(reward_minor),
                created_by=str(admin_telegram_id or "SYSTEM_REFUND"),
                related_order_id=order_id,
                reason=f"Refund reversal for order {order_code}: {reason}",
                idempotency_key=idempotency_key,
            )

        logger.info("Order %s successfully refunded (in-memory). Reversal of %s paisa recorded.", order_code, reward_minor)
        return True, "REFUNDED", dict(mem_order)

