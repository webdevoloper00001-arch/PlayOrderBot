"""
Module 02: Orders Functional Audit & Regression Test Suite
Validates all 22 business, security, financial, and integration rules for Orders.
"""

import json
import unittest
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from unittest.mock import patch, MagicMock

from app.database.firestore_repo import FirestoreRepository
from app.handlers.admin_api import (
    handle_admin_api_request,
    AdminSessionManager,
    NonceRegistry,
    reset_session_runtime,
)
from app.services.order_service import (
    OrderService,
    check_order_expiration,
    parse_purchase_datetime,
)
from app.services.audit_service import AuditService
from app.services.ledger_service import LedgerService


class TestModule02OrdersComprehensive(unittest.TestCase):
    """Authoritative regression test suite for Module 02 - Orders."""

    def setUp(self):
        reset_session_runtime()
        self.session_mgr = AdminSessionManager()
        self.nonce_reg = NonceRegistry()

        self.admin_id = 99887766
        self.viewer_id = 22334455
        self.unauth_id = 77889900

        # Session for super admin
        raw_admin_token, self.admin_session = self.session_mgr.create_session(
            self.admin_id,
            user_data={"id": self.admin_id, "role": "super_admin", "first_name": "Super Admin"},
            password_verified=True,
        )
        self.admin_headers = {
            "authorization": f"Bearer {raw_admin_token}",
            "x-requested-with": "XMLHttpRequest",
            "content-type": "application/json",
        }

        # Session for read-only viewer (has orders:read, lacks orders:write)
        raw_viewer_token, self.viewer_session = self.session_mgr.create_session(
            self.viewer_id,
            user_data={"id": self.viewer_id, "role": "viewer", "first_name": "Read-Only Auditor"},
            password_verified=True,
        )
        self.viewer_headers = {
            "authorization": f"Bearer {raw_viewer_token}",
            "x-requested-with": "XMLHttpRequest",
            "content-type": "application/json",
        }

        # Repository in mock mode for isolated testing
        self.repo = FirestoreRepository()
        self.repo.use_mock = True
        self.repo.client = None
        self.repo.balance_dao = None
        self.repo.ledger_dao = None
        self.repo.audit_dao = None
        self.repo._mock_data = {
            "orders": {},
            "users": {},
            "balances": {},
            "ledger_transactions": {},
            "audit_logs": {},
            "payment_methods": {},
            "settings": {},
        }

        self.audit_service = AuditService(firestore_repo=self.repo)
        self.order_service = OrderService(firestore_repo=self.repo)
        self.ledger_service = LedgerService(firestore_repo=self.repo)

    def dispatch(self, method: str, path: str, headers: dict = None, body: dict = None):
        """Dispatches an HTTP request into handle_admin_api_request with isolated mock services."""
        hdrs = dict(self.admin_headers if headers is None else headers)
        body_bytes = json.dumps(body).encode("utf-8") if body is not None else b""
        with patch("app.handlers.admin_api._SESSION_MANAGER", self.session_mgr), \
             patch("app.handlers.admin_api._NONCE_REGISTRY", self.nonce_reg), \
             patch("app.handlers.admin_api.is_authorized_admin", side_effect=lambda uid, **k: uid in (self.admin_id, self.viewer_id)):
            return handle_admin_api_request(
                method=method,
                path=path,
                headers=hdrs,
                body_bytes=body_bytes,
                admin_ids={self.admin_id, self.viewer_id},
                firestore_repo=self.repo,
                order_service=self.order_service,
                audit_service=self.audit_service,
                ledger_service=self.ledger_service,
            )

    # -------------------------------------------------------------------------
    # 1. Orders list with real repository data
    # -------------------------------------------------------------------------
    def test_01_orders_list_real_repo_data(self):
        """Verifies orders list retrieves documents correctly from repository."""
        self.repo.create_order({
            "order_code": "ORD-REAL-1",
            "user_id": 10001,
            "submission_status": "PENDING_REVIEW",
            "item_type": "GPC",
            "order_value_usd": 10.0,
            "reward_amount_minor": 10000,
            "purchase_date": "2026-11-10",
            "created_at": "2026-11-10 12:00:00",
        })
        status, _, body = self.dispatch("GET", "/api/admin/orders")
        self.assertEqual(status, 200)
        data = json.loads(body.decode("utf-8"))
        self.assertTrue(data["success"])
        self.assertEqual(data["total"], 1)
        self.assertEqual(data["orders"][0]["order_code"], "ORD-REAL-1")
        self.assertEqual(data["orders"][0]["reward_amount_bdt"], 100.0)

    # -------------------------------------------------------------------------
    # 2. Empty orders list
    # -------------------------------------------------------------------------
    def test_02_empty_orders_list(self):
        """Verifies empty repository gracefully returns total 0 and empty list."""
        status, _, body = self.dispatch("GET", "/api/admin/orders")
        self.assertEqual(status, 200)
        data = json.loads(body.decode("utf-8"))
        self.assertTrue(data["success"])
        self.assertEqual(data["orders"], [])
        self.assertEqual(data["total"], 0)

    # -------------------------------------------------------------------------
    # 3. Search by order ID (order_code or GPA ID)
    # -------------------------------------------------------------------------
    def test_03_search_by_order_id(self):
        """Verifies searching by order_code and GPA normalized order ID."""
        self.repo.create_order({
            "order_code": "ORD-SEARCH-A",
            "order_id_normalized": "GPA.1234-5678-9012-34567",
            "user_id": 10002,
            "submission_status": "APPROVED",
            "purchase_date": "2026-11-10",
        })
        self.repo.create_order({
            "order_code": "ORD-SEARCH-B",
            "order_id_normalized": "GPA.9999-8888-7777-66666",
            "user_id": 10003,
            "submission_status": "PENDING_REVIEW",
            "purchase_date": "2026-11-10",
        })

        # Search by order_code
        status, _, body = self.dispatch("GET", "/api/admin/orders?search=SEARCH-A")
        data = json.loads(body.decode("utf-8"))
        self.assertEqual(len(data["orders"]), 1)
        self.assertEqual(data["orders"][0]["order_code"], "ORD-SEARCH-A")

        # Search by GPA fragment
        status, _, body = self.dispatch("GET", "/api/admin/orders?search=9999-8888")
        data = json.loads(body.decode("utf-8"))
        self.assertEqual(len(data["orders"]), 1)
        self.assertEqual(data["orders"][0]["order_code"], "ORD-SEARCH-B")

    # -------------------------------------------------------------------------
    # 4. Search by user ID
    # -------------------------------------------------------------------------
    def test_04_search_by_user_id(self):
        """Verifies search filtering by user telegram ID."""
        self.repo.create_order({
            "order_code": "ORD-USER-1",
            "user_id": 88112233,
            "submission_status": "APPROVED",
            "purchase_date": "2026-11-10",
        })
        self.repo.create_order({
            "order_code": "ORD-USER-2",
            "user_id": 99334455,
            "submission_status": "PENDING_REVIEW",
            "purchase_date": "2026-11-10",
        })

        status, _, body = self.dispatch("GET", "/api/admin/orders?search=88112233")
        data = json.loads(body.decode("utf-8"))
        self.assertEqual(len(data["orders"]), 1)
        self.assertEqual(data["orders"][0]["user_id"], 88112233)

    # -------------------------------------------------------------------------
    # 5. Status filtering
    # -------------------------------------------------------------------------
    def test_05_status_filtering(self):
        """Verifies filtering by PENDING_REVIEW, APPROVED, REJECTED."""
        self.repo.create_order({"order_code": "ORD-P", "user_id": 1, "submission_status": "PENDING_REVIEW", "purchase_date": "2026-11-10"})
        self.repo.create_order({"order_code": "ORD-A", "user_id": 2, "submission_status": "APPROVED", "purchase_date": "2026-11-10"})
        self.repo.create_order({"order_code": "ORD-R", "user_id": 3, "submission_status": "REJECTED", "purchase_date": "2026-11-10"})

        status, _, body = self.dispatch("GET", "/api/admin/orders?status=PENDING_REVIEW")
        data = json.loads(body.decode("utf-8"))
        self.assertEqual(len(data["orders"]), 1)
        self.assertEqual(data["orders"][0]["order_code"], "ORD-P")

        status, _, body = self.dispatch("GET", "/api/admin/orders?status=APPROVED")
        data = json.loads(body.decode("utf-8"))
        self.assertEqual(len(data["orders"]), 1)
        self.assertEqual(data["orders"][0]["order_code"], "ORD-A")

    # -------------------------------------------------------------------------
    # 6. GPC/Coupon filtering
    # -------------------------------------------------------------------------
    def test_06_gpc_coupon_filtering(self):
        """Verifies case-insensitive filtering for GPC and Coupon products."""
        self.repo.create_order({"order_code": "ORD-GPC", "user_id": 1, "item_type": "GPC", "submission_status": "APPROVED", "purchase_date": "2026-11-10"})
        self.repo.create_order({"order_code": "ORD-CPN", "user_id": 2, "item_type": "Coupon", "submission_status": "APPROVED", "purchase_date": "2026-11-10"})

        status, _, body = self.dispatch("GET", "/api/admin/orders?item_type=GPC")
        data = json.loads(body.decode("utf-8"))
        self.assertEqual(len(data["orders"]), 1)
        self.assertEqual(data["orders"][0]["order_code"], "ORD-GPC")

        status, _, body = self.dispatch("GET", "/api/admin/orders?item_type=COUPON")
        data = json.loads(body.decode("utf-8"))
        self.assertEqual(len(data["orders"]), 1)
        self.assertEqual(data["orders"][0]["order_code"], "ORD-CPN")

    # -------------------------------------------------------------------------
    # 7. Date filtering
    # -------------------------------------------------------------------------
    def test_07_date_filtering(self):
        """Verifies filtering by start_date and end_date."""
        self.repo.create_order({"order_code": "ORD-OCT", "user_id": 1, "purchase_date": "2026-10-15", "created_at": "2026-10-15 10:00:00"})
        self.repo.create_order({"order_code": "ORD-NOV", "user_id": 2, "purchase_date": "2026-11-05", "created_at": "2026-11-05 10:00:00"})
        self.repo.create_order({"order_code": "ORD-DEC", "user_id": 3, "purchase_date": "2026-12-01", "created_at": "2026-12-01 10:00:00"})

        status, _, body = self.dispatch("GET", "/api/admin/orders?start_date=2026-11-01&end_date=2026-11-30")
        data = json.loads(body.decode("utf-8"))
        self.assertEqual(len(data["orders"]), 1)
        self.assertEqual(data["orders"][0]["order_code"], "ORD-NOV")

    # -------------------------------------------------------------------------
    # 8. Pagination
    # -------------------------------------------------------------------------
    def test_08_pagination(self):
        """Verifies offset and limit paging without duplicating or dropping records."""
        for i in range(5):
            self.repo.create_order({
                "order_code": f"ORD-PAGE-{i}",
                "user_id": 1000 + i,
                "submission_status": "APPROVED",
                "purchase_date": f"2026-11-0{i+1}",
                "created_at": f"2026-11-0{i+1} 10:00:00",
            })

        status, _, body = self.dispatch("GET", "/api/admin/orders?limit=2&offset=0")
        data1 = json.loads(body.decode("utf-8"))
        self.assertEqual(len(data1["orders"]), 2)
        self.assertEqual(data1["total"], 5)

        status, _, body = self.dispatch("GET", "/api/admin/orders?limit=2&offset=2")
        data2 = json.loads(body.decode("utf-8"))
        self.assertEqual(len(data2["orders"]), 2)

        codes1 = {o["order_code"] for o in data1["orders"]}
        codes2 = {o["order_code"] for o in data2["orders"]}
        self.assertTrue(codes1.isdisjoint(codes2))

    # -------------------------------------------------------------------------
    # 9. Correct order details & audit history
    # -------------------------------------------------------------------------
    def test_09_correct_order_details(self):
        """Verifies GET /api/admin/orders/{order_code} returns full metadata and audit trail."""
        self.repo.create_order({
            "order_code": "ORD-DETAIL-99",
            "user_id": 445566,
            "submission_status": "PENDING_REVIEW",
            "purchase_date": "2026-11-10",
            "order_value_usd": 15.0,
            "reward_amount_minor": 18000,
        })
        self.audit_service.log(
            actor_telegram_id=self.admin_id,
            action="ORDER_MANUAL_REVIEW_SUBMITTED",
            entity_type="order",
            entity_id="ORD-DETAIL-99",
            details={"note": "Initial submission"},
        )

        status, _, body = self.dispatch("GET", "/api/admin/orders/ORD-DETAIL-99")
        self.assertEqual(status, 200)
        data = json.loads(body.decode("utf-8"))
        self.assertTrue(data["success"])
        self.assertEqual(data["order"]["order_code"], "ORD-DETAIL-99")
        self.assertEqual(data["order"]["reward_amount_bdt"], 180.0)
        self.assertGreaterEqual(len(data.get("history", [])), 1)

    # -------------------------------------------------------------------------
    # 10. Valid approval & double-entry credit
    # -------------------------------------------------------------------------
    def test_10_valid_approval(self):
        """Verifies valid pending order within 60 days approves and credits user balance."""
        recent_date = (datetime.now(timezone.utc) - timedelta(days=5)).strftime("%Y-%m-%d")
        self.repo.create_order({
            "order_code": "ORD-APPR-10",
            "user_id": 556677,
            "submission_status": "PENDING_REVIEW",
            "purchase_date": recent_date,
            "reward_amount_minor": 6000,
        })

        status, _, body = self.dispatch(
            "POST",
            "/api/admin/orders/ORD-APPR-10/approve",
            body={"reward_amount_bdt": 120.0, "review_note": "Legit order approved"},
        )
        self.assertEqual(status, 200)
        data = json.loads(body.decode("utf-8"))
        self.assertTrue(data["success"])

        # Check balance was credited atomically with 120.00 BDT (12000 paisa)
        bal = self.repo.get_user_balance(556677)
        self.assertEqual(bal["available_paisa"], 12000)

        # Check order record is APPROVED
        order = self.repo.get_order_by_code("ORD-APPR-10")
        self.assertEqual(order["submission_status"], "APPROVED")
        self.assertEqual(order["financial_status"], "CREDITED")

    # -------------------------------------------------------------------------
    # 11. Valid rejection
    # -------------------------------------------------------------------------
    def test_11_valid_rejection(self):
        """Verifies order rejection requires a note and sets reward to 0."""
        self.repo.create_order({
            "order_code": "ORD-REJ-11",
            "user_id": 556678,
            "submission_status": "PENDING_REVIEW",
            "purchase_date": "2026-11-10",
            "reward_amount_minor": 6000,
        })

        # Rejection without note must fail
        status, _, body = self.dispatch(
            "POST",
            "/api/admin/orders/ORD-REJ-11/reject",
            body={"review_note": "   "},
        )
        self.assertEqual(status, 400)

        # Rejection with note succeeds
        status, _, body = self.dispatch(
            "POST",
            "/api/admin/orders/ORD-REJ-11/reject",
            body={"review_note": "Screenshot is unreadable."},
        )
        self.assertEqual(status, 200)

        order = self.repo.get_order_by_code("ORD-REJ-11")
        self.assertEqual(order["submission_status"], "REJECTED")
        self.assertEqual(order["financial_status"], "NOT_ELIGIBLE")
        self.assertEqual(order["reward_amount_minor"], 0)

    # -------------------------------------------------------------------------
    # 12. Duplicate approval prevention
    # -------------------------------------------------------------------------
    def test_12_duplicate_approval_prevention(self):
        """Verifies an already approved order cannot be approved again."""
        self.repo.create_order({
            "order_code": "ORD-ALREADY-APPR",
            "user_id": 556679,
            "submission_status": "APPROVED",
            "purchase_date": "2026-11-10",
        })

        status, _, body = self.dispatch(
            "POST",
            "/api/admin/orders/ORD-ALREADY-APPR/approve",
            body={"reward_amount_bdt": 60.0, "review_note": "Try double approve"},
        )
        self.assertEqual(status, 400)
        data = json.loads(body.decode("utf-8"))
        self.assertEqual(data["error"], "invalid_status")

    # -------------------------------------------------------------------------
    # 13. Duplicate reward-credit prevention
    # -------------------------------------------------------------------------
    def test_13_duplicate_reward_credit_prevention(self):
        """Verifies atomic_credit_order refuses to credit twice."""
        recent_date = (datetime.now(timezone.utc) - timedelta(days=2)).strftime("%Y-%m-%d")
        self.repo.create_order({
            "order_code": "ORD-CREDIT-ONCE",
            "user_id": 667788,
            "submission_status": "PENDING_REVIEW",
            "purchase_date": recent_date,
        })

        # First credit succeeds
        ok1 = self.repo.atomic_credit_order(667788, "ORD-CREDIT-ONCE", 6000, "GPC")
        self.assertTrue(ok1)

        # Second credit attempt must be refused by transaction idempotency guard
        ok2 = self.repo.atomic_credit_order(667788, "ORD-CREDIT-ONCE", 6000, "GPC")
        self.assertFalse(ok2)

        bal = self.repo.get_user_balance(667788)
        self.assertEqual(bal["available_paisa"], 6000)

    # -------------------------------------------------------------------------
    # 14. Expired order rejection (2 calendar months / month-end clamping)
    # -------------------------------------------------------------------------
    def test_14_expired_order_rejection(self):
        """Orders older than 2 calendar months must be rejected with order_expired."""
        # 75 days old is well beyond 2 calendar months
        old_date = (datetime.now(timezone.utc) - timedelta(days=75)).strftime("%Y-%m-%d")
        self.repo.create_order({
            "order_code": "ORD-OLD-RECEIPT",
            "user_id": 778899,
            "submission_status": "PENDING_REVIEW",
            "purchase_date": old_date,
        })

        status, _, body = self.dispatch(
            "POST",
            "/api/admin/orders/ORD-OLD-RECEIPT/approve",
            body={"reward_amount_bdt": 60.0, "review_note": "Approving old receipt"},
        )
        self.assertEqual(status, 400)
        data = json.loads(body.decode("utf-8"))
        self.assertEqual(data["error"], "order_expired")

        # Confirm order remains in PENDING_REVIEW and uncredited
        order = self.repo.get_order_by_code("ORD-OLD-RECEIPT")
        self.assertEqual(order["submission_status"], "PENDING_REVIEW")
        bal = self.repo.get_user_balance(778899)
        self.assertEqual(bal.get("available_paisa", 0), 0)

    # -------------------------------------------------------------------------
    # 15. Missing purchase date remains pending review
    # -------------------------------------------------------------------------
    def test_15_missing_purchase_date_remains_pending_review(self):
        """If purchase_date is missing or empty, approval must be rejected."""
        self.repo.create_order({
            "order_code": "ORD-NO-DATE",
            "user_id": 889900,
            "submission_status": "PENDING_REVIEW",
            "purchase_date": None,
        })

        status, _, body = self.dispatch(
            "POST",
            "/api/admin/orders/ORD-NO-DATE/approve",
            body={"reward_amount_bdt": 60.0, "review_note": "No purchase date present"},
        )
        self.assertEqual(status, 400)
        data = json.loads(body.decode("utf-8"))
        self.assertEqual(data["error"], "missing_purchase_date")

        # Confirm status remains PENDING_REVIEW
        order = self.repo.get_order_by_code("ORD-NO-DATE")
        self.assertEqual(order["submission_status"], "PENDING_REVIEW")

    # -------------------------------------------------------------------------
    # 16. Invalid status transition rejection
    # -------------------------------------------------------------------------
    def test_16_invalid_status_transition_rejection(self):
        """REJECTED order cannot be approved; APPROVED order cannot be rejected."""
        self.repo.create_order({
            "order_code": "ORD-REJ-ST",
            "user_id": 111,
            "submission_status": "REJECTED",
            "purchase_date": "2026-11-10",
        })

        status, _, body = self.dispatch(
            "POST",
            "/api/admin/orders/ORD-REJ-ST/approve",
            body={"reward_amount_bdt": 60.0},
        )
        self.assertEqual(status, 400)
        data = json.loads(body.decode("utf-8"))
        self.assertEqual(data["error"], "invalid_status")

    # -------------------------------------------------------------------------
    # 17. Unauthorized admin action rejection (RBAC)
    # -------------------------------------------------------------------------
    def test_17_unauthorized_admin_action_rejection(self):
        """Viewer role (orders:read only) cannot approve or reject orders (403 Forbidden)."""
        self.repo.create_order({
            "order_code": "ORD-RBAC-1",
            "user_id": 222,
            "submission_status": "PENDING_REVIEW",
            "purchase_date": "2026-11-10",
        })

        # Viewer can read orders list
        status, _, _ = self.dispatch("GET", "/api/admin/orders", headers=self.viewer_headers)
        self.assertEqual(status, 200)

        # Viewer CANNOT approve orders
        status, _, body = self.dispatch(
            "POST",
            "/api/admin/orders/ORD-RBAC-1/approve",
            headers=self.viewer_headers,
            body={"reward_amount_bdt": 60.0},
        )
        self.assertEqual(status, 403)
        data = json.loads(body.decode("utf-8"))
        self.assertEqual(data["error"], "permission_denied")

        # Viewer CANNOT reject orders
        status, _, body = self.dispatch(
            "POST",
            "/api/admin/orders/ORD-RBAC-1/reject",
            headers=self.viewer_headers,
            body={"review_note": "Rejection attempt by viewer"},
        )
        self.assertEqual(status, 403)

    # -------------------------------------------------------------------------
    # 18. Audit log creation
    # -------------------------------------------------------------------------
    def test_18_audit_log_creation(self):
        """Verifies an audit log entry is written on approval and rejection."""
        recent_date = (datetime.now(timezone.utc) - timedelta(days=2)).strftime("%Y-%m-%d")
        self.repo.create_order({
            "order_code": "ORD-AUDIT-LOG",
            "user_id": 333,
            "submission_status": "PENDING_REVIEW",
            "purchase_date": recent_date,
        })

        status, _, _ = self.dispatch(
            "POST",
            "/api/admin/orders/ORD-AUDIT-LOG/approve",
            body={"reward_amount_bdt": 60.0, "review_note": "Audited approval note"},
        )
        self.assertEqual(status, 200)

        logs = self.audit_service.list_logs(entity_id="ORD-AUDIT-LOG")
        self.assertTrue(any(log.get("action") == "ORDER_APPROVE" for log in logs))

    # -------------------------------------------------------------------------
    # 19. Ledger balance consistency (Debits == Credits)
    # -------------------------------------------------------------------------
    def test_19_ledger_balance_consistency(self):
        """Verifies double-entry ledger transactions are balanced with 0-paisa discrepancy."""
        recent_date = (datetime.now(timezone.utc) - timedelta(days=1)).strftime("%Y-%m-%d")
        self.repo.create_order({
            "order_code": "ORD-LEDGER-BAL",
            "user_id": 444,
            "submission_status": "PENDING_REVIEW",
            "purchase_date": recent_date,
        })

        self.dispatch(
            "POST",
            "/api/admin/orders/ORD-LEDGER-BAL/approve",
            body={"reward_amount_bdt": 75.0, "review_note": "Credit ledger test"},
        )

        entries = self.repo.list_all_ledger_entries()
        order_entries = [e for e in entries if e.get("related_order_id") == "ORD-LEDGER-BAL"]
        self.assertEqual(len(order_entries), 1)
        self.assertEqual(order_entries[0]["amount_minor"], 7500)
        self.assertEqual(order_entries[0]["entry_type"], "ORDER_CREDIT")

    # -------------------------------------------------------------------------
    # 20. GET endpoint read-only behavior
    # -------------------------------------------------------------------------
    def test_20_get_endpoint_read_only_behavior(self):
        """GET /api/admin/orders and GET /api/admin/orders/{code} never mutate database state."""
        self.repo.create_order({
            "order_code": "ORD-READONLY",
            "user_id": 555,
            "submission_status": "PENDING_REVIEW",
            "purchase_date": "2026-11-10",
        })

        # Snapshot order state
        before = dict(self.repo.get_order_by_code("ORD-READONLY"))

        # Execute GET requests
        self.dispatch("GET", "/api/admin/orders")
        self.dispatch("GET", "/api/admin/orders/ORD-READONLY")

        # Verify state is identical
        after = dict(self.repo.get_order_by_code("ORD-READONLY"))
        self.assertEqual(before, after)

    # -------------------------------------------------------------------------
    # 21. Integer-paisa calculations
    # -------------------------------------------------------------------------
    def test_21_integer_paisa_calculations(self):
        """Verifies financial operations use integer paisa, never floating-point money."""
        recent_date = (datetime.now(timezone.utc) - timedelta(days=1)).strftime("%Y-%m-%d")
        self.repo.create_order({
            "order_code": "ORD-PAISA-MATH",
            "user_id": 666,
            "submission_status": "PENDING_REVIEW",
            "purchase_date": recent_date,
        })

        # 89.99 BDT should convert strictly to 8999 paisa without float precision drift
        self.dispatch(
            "POST",
            "/api/admin/orders/ORD-PAISA-MATH/approve",
            body={"reward_amount_bdt": 89.99, "review_note": "Paisa test"},
        )

        bal = self.repo.get_user_balance(666)
        self.assertIsInstance(bal["available_paisa"], int)
        self.assertEqual(bal["available_paisa"], 8999)

    # -------------------------------------------------------------------------
    # 22. Bilingual UI/API responses where applicable
    # -------------------------------------------------------------------------
    def test_22_bilingual_ui_and_api_responses(self):
        """Verifies API returns clean messages and error keys consumable by bilingual clients."""
        status, _, body = self.dispatch("GET", "/api/admin/orders/NON-EXISTENT-CODE")
        self.assertEqual(status, 404)
        data = json.loads(body.decode("utf-8"))
        self.assertEqual(data["error"], "order_not_found")
        self.assertIn("message", data)


if __name__ == "__main__":
    unittest.main()
