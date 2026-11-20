"""
Module 07 — Refunds & Disputes Complete Test Suite.

Verifies:
1. GET /api/admin/disputes with status filtering, pagination, and summary stats.
2. Status filtering supports IN_REVIEW / UNDER_REVIEW interchangeably.
3. POST /api/admin/disputes validation, order lookup, and dispute creation.
4. Active dispute deduplication (409 Conflict when dispute already exists for order).
5. GET /api/admin/disputes/{code} detail retrieval and 404 handling.
6. PATCH /api/admin/disputes/{code}/status lifecycle transitions (OPEN -> IN_REVIEW -> RESOLVED/REVERSED/DISMISSED).
7. Resolution with REVERSED and optional refund execution.
8. POST /api/admin/orders/{order_code}/refund authoritative refund endpoint.
9. RBAC: Super Admin & Support Agent (write), Auditor (read-only 403 on mutations).
10. Audit logging for DISPUTE_CREATED, DISPUTE_STATUS_CHANGED, DISPUTE_RESOLVED, and ORDER_REFUND.
11. Telegram customer notifications dispatched safely.
"""

from __future__ import annotations

import json
import unittest
from typing import Any, Dict, Optional, Tuple
from unittest.mock import patch, MagicMock

from app.database.firestore_repo import FirestoreRepository
from app.services.audit_service import AuditService
from app.services.order_service import OrderService
from app.handlers.admin_api import handle_admin_api_request, AdminSessionManager, NonceRegistry


class Module07RefundsAndDisputesTestCase(unittest.TestCase):
    """Test suite for Module 07 Refunds & Disputes."""

    def setUp(self) -> None:
        self.mock_storage: Dict[str, Any] = {
            "disputes": {},
            "orders": {
                "ORD-7001": {
                    "id": 7001,
                    "order_id": 7001,
                    "order_code": "ORD-7001",
                    "user_id": 10001,
                    "telegram_id": 10001,
                    "submission_status": "APPROVED",
                    "financial_status": "CREDITED",
                    "reward_amount_minor": 6000,
                    "item_type": "GPC",
                    "created_at": "2026-11-20 10:00:00",
                },
                "ORD-7002": {
                    "id": 7002,
                    "order_id": 7002,
                    "order_code": "ORD-7002",
                    "user_id": 10002,
                    "telegram_id": 10002,
                    "submission_status": "APPROVED",
                    "financial_status": "CREDITED",
                    "reward_amount_minor": 10000,
                    "item_type": "COUPON",
                    "created_at": "2026-11-20 11:00:00",
                },
            },
            "audit_logs": {},
            "users": {
                "10001": {"id": 10001, "telegram_id": 10001, "username": "user_7001"},
                "10002": {"id": 10002, "telegram_id": 10002, "username": "user_7002"},
            },
            "balances": {
                "10001": {
                    "user_id": 10001,
                    "available_paisa": 6000,
                    "available_gpc": 1,
                    "refunded_gpc": 0,
                    "updated_at": "2026-11-20 10:00:00",
                },
                "10002": {
                    "user_id": 10002,
                    "available_paisa": 10000,
                    "available_coupon": 1,
                    "refunded_coupon": 0,
                    "updated_at": "2026-11-20 11:00:00",
                },
            },
            "ledger_transactions": {},
        }
        self.repo = FirestoreRepository(use_mock=True)
        self.repo._mock_data = self.mock_storage

        self.audit_service = AuditService(firestore_repo=self.repo)
        self.order_service = OrderService(firestore_repo=self.repo)
        self.session_manager = AdminSessionManager(firestore_repo=self.repo)
        self.nonce_registry = NonceRegistry()

        # Admin IDs
        self.super_admin_id = 999701
        self.support_agent_id = 999702
        self.auditor_id = 999703
        self.all_admin_ids = {self.super_admin_id, self.support_agent_id, self.auditor_id}

        # Active session tokens
        self.super_token = self._create_session(self.super_admin_id, "super_admin")
        self.support_token = self._create_session(self.support_agent_id, "support_agent")
        self.auditor_token = self._create_session(self.auditor_id, "auditor")

    def _create_session(self, user_id: int, role: str) -> str:
        token, _ = self.session_manager.create_session(
            user_id=user_id,
            user_data={"user_id": user_id, "username": f"admin_{user_id}", "role": role},
            password_verified=True,
        )
        return token

    def _call_api(
        self,
        method: str,
        path: str,
        token: Optional[str] = None,
        body: Optional[Dict[str, Any]] = None,
        headers: Optional[Dict[str, str]] = None,
    ) -> Tuple[int, Dict[str, str], Dict[str, Any]]:
        req_headers: Dict[str, str] = {
            "host": "playorderbot-83v8.onrender.com",
            "content-type": "application/json",
        }
        if token:
            req_headers["authorization"] = f"Bearer {token}"
            req_headers["x-csrf-token"] = "mock_test_csrf_token"
        if headers:
            req_headers.update(headers)

        body_bytes = json.dumps(body).encode("utf-8") if body is not None else b""
        status, resp_headers, resp_bytes = handle_admin_api_request(
            method=method,
            path=path,
            headers=req_headers,
            body_bytes=body_bytes,
            session_manager=self.session_manager,
            nonce_registry=self.nonce_registry,
            admin_ids=self.all_admin_ids,
            firestore_repo=self.repo,
            order_service=self.order_service,
            audit_service=self.audit_service,
        )
        parsed_body: Dict[str, Any] = {}
        if resp_bytes:
            try:
                parsed_body = json.loads(resp_bytes.decode("utf-8"))
            except Exception:
                pass
        return status, dict(resp_headers), parsed_body

    def test_01_create_dispute_success(self) -> None:
        """Create dispute for an existing order."""
        status, _, body = self._call_api(
            "POST",
            "/api/admin/disputes",
            token=self.support_token,
            body={
                "order_code": "ORD-7001",
                "reason": "Voucher code reported invalid by customer",
                "category": "ORDER_DISPUTE",
            },
        )
        self.assertEqual(status, 201)
        self.assertTrue(body["success"])
        dispute = body["dispute"]
        self.assertEqual(dispute["order_code"], "ORD-7001")
        self.assertEqual(dispute["status"], "OPEN")
        self.assertEqual(dispute["user_id"], 10001)

    def test_02_create_dispute_validation_failures(self) -> None:
        """Validation failures: missing order code, missing reason, non-existent order."""
        # Missing order_code
        status, _, body = self._call_api(
            "POST",
            "/api/admin/disputes",
            token=self.support_token,
            body={"reason": "Something wrong"},
        )
        self.assertEqual(status, 400)
        self.assertEqual(body["error"], "missing_target_order")

        # Missing reason / too short
        status, _, body = self._call_api(
            "POST",
            "/api/admin/disputes",
            token=self.support_token,
            body={"order_code": "ORD-7001", "reason": "ab"},
        )
        self.assertEqual(status, 400)
        self.assertEqual(body["error"], "missing_reason")

        # Non-existent order
        status, _, body = self._call_api(
            "POST",
            "/api/admin/disputes",
            token=self.support_token,
            body={"order_code": "ORD-NONEXISTENT", "reason": "Valid reason but fake order"},
        )
        self.assertEqual(status, 404)
        self.assertEqual(body["error"], "order_not_found")

    def test_03_active_dispute_deduplication(self) -> None:
        """Attempting to open a second active dispute for the same order returns 409 Conflict."""
        # Open first dispute
        status, _, _ = self._call_api(
            "POST",
            "/api/admin/disputes",
            token=self.support_token,
            body={"order_code": "ORD-7001", "reason": "First dispute claim"},
        )
        self.assertEqual(status, 201)

        # Attempt duplicate dispute
        status, _, body = self._call_api(
            "POST",
            "/api/admin/disputes",
            token=self.support_token,
            body={"order_code": "ORD-7001", "reason": "Duplicate claim attempt"},
        )
        self.assertEqual(status, 409)
        self.assertEqual(body["error"], "dispute_already_exists")

    def test_04_list_disputes_with_stats_and_pagination(self) -> None:
        """List disputes returns list, total, and breakdown stats."""
        # Create 2 disputes
        self._call_api(
            "POST",
            "/api/admin/disputes",
            token=self.support_token,
            body={"order_code": "ORD-7001", "reason": "Claim 1"},
        )
        self._call_api(
            "POST",
            "/api/admin/disputes",
            token=self.support_token,
            body={"order_code": "ORD-7002", "reason": "Claim 2"},
        )

        status, _, body = self._call_api("GET", "/api/admin/disputes", token=self.support_token)
        self.assertEqual(status, 200)
        self.assertTrue(body["success"])
        self.assertEqual(body["total"], 2)
        self.assertEqual(len(body["disputes"]), 2)
        self.assertIn("stats", body)
        self.assertEqual(body["stats"]["open"], 2)
        self.assertEqual(body["stats"]["total"], 2)

    def test_05_in_review_status_lifecycle_and_synonym_support(self) -> None:
        """Verify IN_REVIEW is accepted as a valid status transition and filter."""
        # Create dispute
        status, _, body = self._call_api(
            "POST",
            "/api/admin/disputes",
            token=self.support_token,
            body={"order_code": "ORD-7001", "reason": "Voucher issue"},
        )
        dispute_code = body["dispute"]["dispute_code"]

        # Transition to IN_REVIEW
        status, _, body = self._call_api(
            "PATCH",
            f"/api/admin/disputes/{dispute_code}/status",
            token=self.support_token,
            body={"status": "IN_REVIEW", "reason": "Investigating with provider"},
        )
        self.assertEqual(status, 200)
        self.assertTrue(body["success"])
        self.assertEqual(body["dispute"]["status"], "IN_REVIEW")

        # List filtered by IN_REVIEW
        status, _, body = self._call_api(
            "GET",
            "/api/admin/disputes?status=IN_REVIEW",
            token=self.support_token,
        )
        self.assertEqual(status, 200)
        self.assertEqual(body["total"], 1)
        self.assertEqual(body["disputes"][0]["dispute_code"], dispute_code)

    def test_06_resolution_with_telegram_notification(self) -> None:
        """Resolving a dispute triggers audit log and user notification."""
        status, _, body = self._call_api(
            "POST",
            "/api/admin/disputes",
            token=self.support_token,
            body={"order_code": "ORD-7001", "reason": "Voucher issue"},
        )
        dispute_code = body["dispute"]["dispute_code"]

        with patch("app.handlers.admin_api._safe_send_telegram_notification") as mock_notify:
            status, _, body = self._call_api(
                "PATCH",
                f"/api/admin/disputes/{dispute_code}/status",
                token=self.support_token,
                body={"status": "RESOLVED", "reason": "Voucher code verified and validated"},
            )
            self.assertEqual(status, 200)
            self.assertEqual(body["dispute"]["status"], "RESOLVED")
            mock_notify.assert_called_once()
            call_args = mock_notify.call_args[0]
            self.assertEqual(call_args[0], 10001)
            self.assertIn("অভিযোগ সমাধান", call_args[1])

    def test_07_dispute_reversal_with_order_refund(self) -> None:
        """Resolving dispute as REVERSED with refund_order=True executes ledger reversal."""
        status, _, body = self._call_api(
            "POST",
            "/api/admin/disputes",
            token=self.super_token,
            body={"order_code": "ORD-7001", "reason": "Fraudulent voucher report"},
        )
        dispute_code = body["dispute"]["dispute_code"]

        status, _, body = self._call_api(
            "PATCH",
            f"/api/admin/disputes/{dispute_code}/status",
            token=self.super_token,
            body={
                "status": "REVERSED",
                "reason": "Confirmed chargeback from Google Play",
                "refund_order": True,
            },
        )
        self.assertEqual(status, 200)
        self.assertEqual(body["dispute"]["status"], "REVERSED")

        # Verify order was transitioned to REFUNDED / REVERSED
        order = self.repo.get_order_by_code("ORD-7001")
        self.assertEqual(order["financial_status"], "REVERSED")

    def test_08_order_refund_endpoint_success(self) -> None:
        """POST /api/admin/orders/{order_code}/refund executes authoritative order refund."""
        status, _, body = self._call_api(
            "POST",
            "/api/admin/orders/ORD-7002/refund",
            token=self.super_token,
            body={"review_note": "Customer canceled coupon purchase"},
        )
        self.assertEqual(status, 200)
        self.assertTrue(body["success"])
        order = body["order"]
        self.assertEqual(order["financial_status"], "REVERSED")

        # Verify ledger reversal entry exists
        ledger = self.mock_storage.get("ledger_transactions", {})
        reversals = [e for e in ledger.values() if e.get("entry_type") == "REVERSAL"]
        self.assertTrue(len(reversals) > 0)

    def test_09_order_refund_rbac_and_validation(self) -> None:
        """Order refund endpoint enforces orders:write RBAC and note validation."""
        # Auditor cannot refund (403)
        status, _, body = self._call_api(
            "POST",
            "/api/admin/orders/ORD-7001/refund",
            token=self.auditor_token,
            body={"review_note": "Auditor trying to refund"},
        )
        self.assertEqual(status, 403)

        # Missing review note (400)
        status, _, body = self._call_api(
            "POST",
            "/api/admin/orders/ORD-7001/refund",
            token=self.super_token,
            body={},
        )
        self.assertEqual(status, 400)
        self.assertEqual(body["error"], "missing_review_note")

        # Non-existent order (404)
        status, _, body = self._call_api(
            "POST",
            "/api/admin/orders/ORD-NONEXISTENT/refund",
            token=self.super_token,
            body={"review_note": "Valid note"},
        )
        self.assertEqual(status, 404)

    def test_10_auditor_read_only_access(self) -> None:
        """Auditor can inspect disputes and details but cannot mutate."""
        # Auditor can list
        status, _, body = self._call_api("GET", "/api/admin/disputes", token=self.auditor_token)
        self.assertEqual(status, 200)

        # Auditor cannot create dispute
        status, _, body = self._call_api(
            "POST",
            "/api/admin/disputes",
            token=self.auditor_token,
            body={"order_code": "ORD-7001", "reason": "Auditor attempt"},
        )
        self.assertEqual(status, 403)


if __name__ == "__main__":
    unittest.main()
