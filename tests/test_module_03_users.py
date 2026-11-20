"""
Module 03: Users Functional Audit & Regression Test Suite
Validates all 25 business, security, financial, and integration rules for Users.
"""

import json
import unittest
from datetime import datetime, timezone
from decimal import Decimal
from unittest.mock import patch

from app.database.firestore_repo import FirestoreRepository
from app.handlers.admin_api import (
    handle_admin_api_request,
    AdminSessionManager,
    NonceRegistry,
    reset_session_runtime,
)
from app.services.user_service import UserService
from app.services.audit_service import AuditService
from app.services.ledger_service import LedgerService


class TestModule03UsersComprehensive(unittest.TestCase):
    """Authoritative regression test suite for Module 03 - Users."""

    def setUp(self):
        reset_session_runtime()
        self.session_mgr = AdminSessionManager()
        self.nonce_reg = NonceRegistry()

        self.admin_id = 99887766
        self.auditor_id = 22334455
        self.support_id = 33445566
        self.restricted_id = 44556677

        # Session for super admin (Full permissions)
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

        # Session for auditor (Read-only view, masked PII)
        raw_auditor_token, self.auditor_session = self.session_mgr.create_session(
            self.auditor_id,
            user_data={"id": self.auditor_id, "role": "auditor", "first_name": "Auditor"},
            password_verified=True,
        )
        self.auditor_headers = {
            "authorization": f"Bearer {raw_auditor_token}",
            "x-requested-with": "XMLHttpRequest",
            "content-type": "application/json",
        }

        # Session for support agent (Masked PII, notes:write, lacks status mutations)
        raw_support_token, self.support_session = self.session_mgr.create_session(
            self.support_id,
            user_data={"id": self.support_id, "role": "support_agent", "first_name": "Support Agent"},
            password_verified=True,
        )
        self.support_headers = {
            "authorization": f"Bearer {raw_support_token}",
            "x-requested-with": "XMLHttpRequest",
            "content-type": "application/json",
        }

        # Session for restricted role (Lacks users:read)
        raw_restricted_token, self.restricted_session = self.session_mgr.create_session(
            self.restricted_id,
            user_data={"id": self.restricted_id, "role": "guest", "first_name": "Restricted Guest"},
            password_verified=True,
        )
        self.restricted_headers = {
            "authorization": f"Bearer {raw_restricted_token}",
            "x-requested-with": "XMLHttpRequest",
            "content-type": "application/json",
        }

        # Repository in mock mode for completely isolated testing
        self.repo = FirestoreRepository()
        self.repo.use_mock = True
        self.repo.client = None
        self.repo.balance_dao = None
        self.repo.ledger_dao = None
        self.repo.audit_dao = None

        from app.database.daos.balance_dao import BalanceDAO
        from app.database.daos.ledger_dao import LedgerDAO
        from app.services.double_entry_ledger import DoubleEntryLedgerEngine

        # Clear mock collections
        self.repo._mock_data["users"] = {}
        self.repo._mock_data["balances"] = {}
        self.repo._mock_data["orders"] = {}
        self.repo._mock_data["withdrawals"] = {}
        self.repo._mock_data["audit_logs"] = {}
        self.repo._mock_data["admin_notes"] = {}
        self.repo._mock_data["ledger_transactions"] = {}

        self.balance_dao = BalanceDAO(client=None, mock_storage=self.repo._mock_data["balances"])
        self.ledger_dao = LedgerDAO(client=None, mock_storage=self.repo._mock_data["ledger_transactions"])
        self.double_entry_engine = DoubleEntryLedgerEngine(ledger_dao=self.ledger_dao, balance_dao=self.balance_dao)

        self.user_service = UserService(firestore_repo=self.repo)
        self.audit_service = AuditService(firestore_repo=self.repo)
        self.ledger_service = LedgerService(
            firestore_repo=self.repo,
            ledger_dao=self.ledger_dao,
            balance_dao=self.balance_dao,
            double_entry_engine=self.double_entry_engine,
        )

        # Seed realistic users
        # User 1: Active, high balance, multiple orders
        self.repo._mock_data["users"]["1001"] = {
            "id": 1001,
            "user_id": 1001,
            "telegram_id": 1001,
            "username": "alice_crypto",
            "first_name": "Alice",
            "last_name": "Trader",
            "display_name": "Alice Trader",
            "account_status": "ACTIVE",
            "status": "ACTIVE",
            "created_at": "2026-11-01 10:00:00",
            "language": "en",
            "is_blocked": False,
            "bkash_number": "01711223344",
            "binance_uid": "12345678",
        }
        self.repo._mock_data["balances"]["1001"] = {
            "user_id": 1001,
            "telegram_id": 1001,
            "available_paisa": 50000,  # 500.00 BDT
            "balance_minor": 50000,
            "reserved_paisa": 10000,   # 100.00 BDT
            "pending_minor": 10000,
            "lifetime_paid_paisa": 25000,
            "lifetime_earned_paisa": 85000,
        }

        # User 2: Suspended, moderate balance
        self.repo._mock_data["users"]["1002"] = {
            "id": 1002,
            "user_id": 1002,
            "telegram_id": 1002,
            "username": "bob_merchant",
            "first_name": "Bob",
            "last_name": "Merchant",
            "display_name": "Bob Merchant",
            "account_status": "SUSPENDED",
            "status": "SUSPENDED",
            "created_at": "2026-11-05 12:00:00",
            "language": "bn",
            "is_blocked": True,
            "nagad_number": "01811223344",
        }
        self.repo._mock_data["balances"]["1002"] = {
            "user_id": 1002,
            "telegram_id": 1002,
            "available_paisa": 15000,  # 150.00 BDT
            "balance_minor": 15000,
            "reserved_paisa": 0,
            "pending_minor": 0,
            "lifetime_paid_paisa": 0,
            "lifetime_earned_paisa": 15000,
        }

        # User 3: Blocked, zero balance
        self.repo._mock_data["users"]["1003"] = {
            "id": 1003,
            "user_id": 1003,
            "telegram_id": 1003,
            "username": "charlie_fraud",
            "first_name": "Charlie",
            "last_name": "Fraudster",
            "display_name": "Charlie Fraud",
            "account_status": "BLOCKED",
            "status": "BLOCKED",
            "created_at": "2026-11-10 14:00:00",
            "language": "en",
            "is_blocked": True,
        }
        self.repo._mock_data["balances"]["1003"] = {
            "user_id": 1003,
            "telegram_id": 1003,
            "available_paisa": 0,
            "balance_minor": 0,
            "reserved_paisa": 0,
            "pending_minor": 0,
            "lifetime_paid_paisa": 0,
            "lifetime_earned_paisa": 0,
        }

        # Seed sample orders for User 1001
        self.repo._mock_data["orders"]["ORD-101"] = {
            "order_id": "ORD-101",
            "id": "ORD-101",
            "user_id": 1001,
            "submission_status": "APPROVED",
            "status": "APPROVED",
            "amount_minor": 10000,
            "reward_minor": 8500,
            "created_at": "2026-11-02 11:00:00",
        }
        self.repo._mock_data["orders"]["ORD-102"] = {
            "order_id": "ORD-102",
            "id": "ORD-102",
            "user_id": 1001,
            "submission_status": "PENDING_REVIEW",
            "status": "PENDING_REVIEW",
            "amount_minor": 5000,
            "reward_minor": 4250,
            "created_at": "2026-11-03 15:00:00",
        }

    def dispatch(self, method: str, path: str, headers: dict = None, body: dict = None):
        """Helper to invoke handle_admin_api_request with isolated mock services."""
        hdrs = dict(self.admin_headers if headers is None else headers)
        body_bytes = json.dumps(body).encode("utf-8") if body is not None else b""
        authorized_ids = {self.admin_id, self.auditor_id, self.support_id, self.restricted_id}
        with patch("app.handlers.admin_api._SESSION_MANAGER", self.session_mgr), \
             patch("app.handlers.admin_api._NONCE_REGISTRY", self.nonce_reg), \
             patch("app.handlers.admin_api.is_authorized_admin", side_effect=lambda uid, **k: uid in authorized_ids):
            return handle_admin_api_request(
                method=method,
                path=path,
                headers=hdrs,
                body_bytes=body_bytes,
                admin_ids=authorized_ids,
                session_manager=self.session_mgr,
                firestore_repo=self.repo,
                user_service=self.user_service,
                audit_service=self.audit_service,
                ledger_service=self.ledger_service,
            )

    # -------------------------------------------------------------------------
    # TEST CASES 1–5: PAGINATION & STATUS FILTERING
    # -------------------------------------------------------------------------

    def test_01_user_list_default_pagination(self):
        """1. Verify default user list returns 200 with total and pagination metadata."""
        status_code, _, body = self.dispatch("GET", "/api/admin/users")
        self.assertEqual(status_code, 200)
        data = json.loads(body.decode("utf-8"))
        self.assertTrue(data["success"])
        self.assertEqual(data["total"], 3)
        self.assertEqual(len(data["users"]), 3)
        self.assertEqual(data["limit"], 20)
        self.assertEqual(data["offset"], 0)

    def test_02_user_list_status_filter_all(self):
        """2. Verify status filter 'ALL' returns all registered users."""
        status_code, _, body = self.dispatch("GET", "/api/admin/users?status=ALL")
        self.assertEqual(status_code, 200)
        data = json.loads(body.decode("utf-8"))
        self.assertEqual(data["total"], 3)

    def test_03_user_list_status_filter_active(self):
        """3. Verify status filter 'ACTIVE' returns strictly active accounts."""
        status_code, _, body = self.dispatch("GET", "/api/admin/users?status=ACTIVE")
        self.assertEqual(status_code, 200)
        data = json.loads(body.decode("utf-8"))
        self.assertEqual(data["total"], 1)
        self.assertEqual(data["users"][0]["user_id"], 1001)

    def test_04_user_list_status_filter_suspended(self):
        """4. Verify status filter 'SUSPENDED' returns only suspended accounts."""
        status_code, _, body = self.dispatch("GET", "/api/admin/users?status=SUSPENDED")
        self.assertEqual(status_code, 200)
        data = json.loads(body.decode("utf-8"))
        self.assertEqual(data["total"], 1)
        self.assertEqual(data["users"][0]["user_id"], 1002)

    def test_05_user_list_status_filter_blocked(self):
        """5. Verify status filter 'BLOCKED' returns only blocked accounts."""
        status_code, _, body = self.dispatch("GET", "/api/admin/users?status=BLOCKED")
        self.assertEqual(status_code, 200)
        data = json.loads(body.decode("utf-8"))
        self.assertEqual(data["total"], 1)
        self.assertEqual(data["users"][0]["user_id"], 1003)

    # -------------------------------------------------------------------------
    # TEST CASES 6–8: SEARCH FILTERING
    # -------------------------------------------------------------------------

    def test_06_user_list_search_by_user_id(self):
        """6. Verify search by exact or partial Telegram/user ID."""
        status_code, _, body = self.dispatch("GET", "/api/admin/users?search=1001")
        self.assertEqual(status_code, 200)
        data = json.loads(body.decode("utf-8"))
        self.assertEqual(data["total"], 1)
        self.assertEqual(data["users"][0]["user_id"], 1001)

    def test_07_user_list_search_by_username(self):
        """7. Verify search by Telegram handle/username."""
        status_code, _, body = self.dispatch("GET", "/api/admin/users?search=merchant")
        self.assertEqual(status_code, 200)
        data = json.loads(body.decode("utf-8"))
        self.assertEqual(data["total"], 1)
        self.assertEqual(data["users"][0]["username"], "bob_merchant")

    def test_08_user_list_search_by_first_name(self):
        """8. Verify search by user first or display name."""
        status_code, _, body = self.dispatch("GET", "/api/admin/users?search=Alice")
        self.assertEqual(status_code, 200)
        data = json.loads(body.decode("utf-8"))
        self.assertEqual(data["total"], 1)
        self.assertEqual(data["users"][0]["first_name"], "Alice")

    # -------------------------------------------------------------------------
    # TEST CASES 9–11: SORTING
    # -------------------------------------------------------------------------

    def test_09_user_list_sort_by_created_at_asc_desc(self):
        """9. Verify sorting by created_at in ascending and descending order."""
        # Descending (newest first: 1003, 1002, 1001)
        _, _, body_desc = self.dispatch("GET", "/api/admin/users?sort_by=created_at&sort_dir=desc")
        data_desc = json.loads(body_desc.decode("utf-8"))
        self.assertEqual(data_desc["users"][0]["user_id"], 1003)
        self.assertEqual(data_desc["users"][-1]["user_id"], 1001)

        # Ascending (oldest first: 1001, 1002, 1003)
        _, _, body_asc = self.dispatch("GET", "/api/admin/users?sort_by=created_at&sort_dir=asc")
        data_asc = json.loads(body_asc.decode("utf-8"))
        self.assertEqual(data_asc["users"][0]["user_id"], 1001)
        self.assertEqual(data_asc["users"][-1]["user_id"], 1003)

    def test_10_user_list_sort_by_balance_minor(self):
        """10. Verify sorting by balance_minor in descending order."""
        _, _, body = self.dispatch("GET", "/api/admin/users?sort_by=balance_minor&sort_dir=desc")
        data = json.loads(body.decode("utf-8"))
        self.assertEqual(data["users"][0]["user_id"], 1001)  # 500.00 BDT
        self.assertEqual(data["users"][1]["user_id"], 1002)  # 150.00 BDT
        self.assertEqual(data["users"][2]["user_id"], 1003)  # 0.00 BDT

    def test_11_user_list_sort_by_user_id(self):
        """11. Verify sorting by numeric user_id."""
        _, _, body = self.dispatch("GET", "/api/admin/users?sort_by=user_id&sort_dir=asc")
        data = json.loads(body.decode("utf-8"))
        self.assertEqual(data["users"][0]["user_id"], 1001)
        self.assertEqual(data["users"][1]["user_id"], 1002)
        self.assertEqual(data["users"][2]["user_id"], 1003)

    # -------------------------------------------------------------------------
    # TEST CASES 12–13: AUGMENTATIONS
    # -------------------------------------------------------------------------

    def test_12_user_list_balance_augmentation(self):
        """12. Verify user items are augmented with integer paisa and BDT floats."""
        _, _, body = self.dispatch("GET", "/api/admin/users?search=1001")
        data = json.loads(body.decode("utf-8"))
        u = data["users"][0]
        self.assertEqual(u["balance_minor"], 50000)
        self.assertEqual(u["pending_minor"], 10000)
        self.assertAlmostEqual(u["available_bdt"], 500.00)
        self.assertAlmostEqual(u["reserved_bdt"], 100.00)

    def test_13_user_list_total_orders_augmentation(self):
        """13. Verify user items are augmented with total orders count."""
        _, _, body = self.dispatch("GET", "/api/admin/users?search=1001")
        data = json.loads(body.decode("utf-8"))
        u = data["users"][0]
        self.assertEqual(u["total_orders"], 2)

    # -------------------------------------------------------------------------
    # TEST CASES 14–15: RBAC PROTECTION
    # -------------------------------------------------------------------------

    def test_14_rbac_missing_session_returns_401(self):
        """14. Unauthenticated request without session returns HTTP 401."""
        status_code, _, body = self.dispatch("GET", "/api/admin/users", headers={})
        self.assertEqual(status_code, 401)
        data = json.loads(body.decode("utf-8"))
        self.assertFalse(data["success"])

    def test_15_rbac_role_without_users_read_returns_403(self):
        """15. Authenticated session lacking 'users:read' permission receives HTTP 403."""
        status_code, _, body = self.dispatch("GET", "/api/admin/users", headers=self.restricted_headers)
        self.assertEqual(status_code, 403)
        data = json.loads(body.decode("utf-8"))
        self.assertFalse(data["success"])
        self.assertEqual(data["error"], "permission_denied")

    # -------------------------------------------------------------------------
    # TEST CASES 16–17: USER PROFILE RETRIEVAL
    # -------------------------------------------------------------------------

    def test_16_get_user_by_id_404_not_found(self):
        """16. Request for nonexistent user ID returns HTTP 404."""
        status_code, _, body = self.dispatch("GET", "/api/admin/users/99999999")
        self.assertEqual(status_code, 404)
        data = json.loads(body.decode("utf-8"))
        self.assertFalse(data["success"])
        self.assertEqual(data["error"], "user_not_found")

    def test_17_get_user_by_id_200_with_balances_and_masked_wallets(self):
        """17. GET /api/admin/users/{user_id} returns 200 with balances and masked wallet credentials."""
        status_code, _, body = self.dispatch("GET", "/api/admin/users/1001")
        self.assertEqual(status_code, 200)
        data = json.loads(body.decode("utf-8"))
        self.assertTrue(data["success"])
        u = data["user"]
        self.assertEqual(u["user_id"], 1001)
        self.assertEqual(u["balance_minor"], 50000)
        self.assertEqual(u["total_orders"], 2)
        self.assertIn("payment_methods_masked", u)

    # -------------------------------------------------------------------------
    # TEST CASES 18–20: FULL PROFILE & PRIVACY MASKING
    # -------------------------------------------------------------------------

    def test_18_get_full_profile_super_admin_unmasked(self):
        """18. Super Admin inspects full profile and receives unmasked payment credentials."""
        status_code, _, body = self.dispatch("GET", "/api/admin/users/1001/full-profile")
        self.assertEqual(status_code, 200)
        data = json.loads(body.decode("utf-8"))
        self.assertTrue(data["success"])
        self.assertEqual(data["privacy_mode"], "unmasked")
        self.assertEqual(data["profile"]["user_id"], 1001)

    def test_19_get_full_profile_auditor_support_masked(self):
        """19. Auditor or Support Agent inspects full profile and receives masked payment credentials."""
        status_code, _, body = self.dispatch("GET", "/api/admin/users/1001/full-profile", headers=self.auditor_headers)
        self.assertEqual(status_code, 200)
        data = json.loads(body.decode("utf-8"))
        self.assertTrue(data["success"])
        self.assertEqual(data["privacy_mode"], "masked")

    def test_20_get_full_profile_logs_audit_event(self):
        """20. Inspecting full profile records a USER_PROFILE_INSPECTED event in audit log."""
        status_code, _, _ = self.dispatch("GET", "/api/admin/users/1001/full-profile")
        self.assertEqual(status_code, 200)
        logs = self.audit_service.list_logs(limit=10)
        inspected_logs = [l for l in logs if l.get("action") == "USER_PROFILE_INSPECTED"]
        self.assertTrue(len(inspected_logs) > 0)
        self.assertEqual(inspected_logs[0]["entity_id"], "1001")

    # -------------------------------------------------------------------------
    # TEST CASES 21–22: USER SUB-RESOURCES & STATUS RETRIEVAL
    # -------------------------------------------------------------------------

    def test_21_get_user_orders_withdrawals_transactions(self):
        """21. GET sub-resource endpoints (orders, withdrawals, transactions) return correct lists."""
        st_orders, _, b_orders = self.dispatch("GET", "/api/admin/users/1001/orders")
        self.assertEqual(st_orders, 200)
        d_orders = json.loads(b_orders.decode("utf-8"))
        self.assertEqual(d_orders["total"], 2)

        st_with, _, b_with = self.dispatch("GET", "/api/admin/users/1001/withdrawals")
        self.assertEqual(st_with, 200)
        d_with = json.loads(b_with.decode("utf-8"))
        self.assertIsInstance(d_with["withdrawals"], list)

        st_tx, _, b_tx = self.dispatch("GET", "/api/admin/users/1001/transactions")
        self.assertEqual(st_tx, 200)
        d_tx = json.loads(b_tx.decode("utf-8"))
        self.assertIsInstance(d_tx["transactions"], list)

    def test_22_get_user_status_endpoint(self):
        """22. GET /api/admin/users/{user_id}/status returns account_status and is_blocked flag."""
        status_code, _, body = self.dispatch("GET", "/api/admin/users/1001/status")
        self.assertEqual(status_code, 200)
        data = json.loads(body.decode("utf-8"))
        self.assertEqual(data["status"], "ACTIVE")
        self.assertFalse(data["is_blocked"])

    # -------------------------------------------------------------------------
    # TEST CASES 23–24: USER STATUS MUTATIONS & TRANSITIONS
    # -------------------------------------------------------------------------

    def test_23_post_user_status_super_admin_only_and_validation(self):
        """23. Modifying user status strictly requires Super Admin and validates transitions."""
        # Support agent receives 403 Forbidden
        st_403, _, _ = self.dispatch(
            "POST",
            "/api/admin/users/1001/status",
            headers=self.support_headers,
            body={"status": "SUSPENDED", "reason": "Investigation required"},
        )
        self.assertEqual(st_403, 403)

        # Super admin with invalid status receives 400 Bad Request
        st_400_invalid, _, b_invalid = self.dispatch(
            "POST",
            "/api/admin/users/1001/status",
            body={"status": "BANNED", "reason": "Invalid status"},
        )
        self.assertEqual(st_400_invalid, 400)
        d_invalid = json.loads(b_invalid.decode("utf-8"))
        self.assertEqual(d_invalid["error"], "invalid_status")

        # Missing reason for suspension receives 400 Bad Request
        st_400_no_reason, _, b_no_reason = self.dispatch(
            "POST",
            "/api/admin/users/1001/status",
            body={"status": "SUSPENDED", "reason": ""},
        )
        self.assertEqual(st_400_no_reason, 400)
        d_no_reason = json.loads(b_no_reason.decode("utf-8"))
        self.assertEqual(d_no_reason["error"], "missing_reason")

    def test_24_post_user_status_transitions_and_audit_log(self):
        """24. Valid status transition updates user state and records USER_STATUS_CHANGE audit event."""
        # Transition 1: ACTIVE -> SUSPENDED
        st_suspend, _, b_suspend = self.dispatch(
            "POST",
            "/api/admin/users/1001/status",
            body={"status": "SUSPENDED", "reason": "Suspicious dispute activity"},
        )
        self.assertEqual(st_suspend, 200)
        d_suspend = json.loads(b_suspend.decode("utf-8"))
        self.assertTrue(d_suspend["success"])
        self.assertEqual(d_suspend["status"], "SUSPENDED")
        self.assertTrue(d_suspend["is_blocked"])

        # Check repository state
        u = self.repo.get_user(1001)
        self.assertEqual(u["account_status"], "SUSPENDED")

        # Transition 2: SUSPENDED -> ACTIVE
        st_reactivate, _, b_reactivate = self.dispatch(
            "POST",
            "/api/admin/users/1001/status",
            body={"status": "ACTIVE", "reason": "Investigation cleared"},
        )
        self.assertEqual(st_reactivate, 200)
        d_reactivate = json.loads(b_reactivate.decode("utf-8"))
        self.assertEqual(d_reactivate["status"], "ACTIVE")
        self.assertFalse(d_reactivate["is_blocked"])

        # Verify audit logs
        logs = self.audit_service.list_logs(limit=10)
        status_change_logs = [l for l in logs if l.get("action") == "USER_STATUS_CHANGE"]
        self.assertEqual(len(status_change_logs), 2)

    # -------------------------------------------------------------------------
    # TEST CASE 25: ADMINISTRATIVE BALANCE ADJUSTMENT
    # -------------------------------------------------------------------------

    def test_25_post_user_balance_adjustment_double_entry_and_validation(self):
        """25. Administrative balance adjustments enforce integer paisa, credit/debit rules, and double-entry ledgering."""
        # 1. Reject float amount
        st_float, _, b_float = self.dispatch(
            "POST",
            "/api/admin/users/1001/balance-adjustment",
            body={"amount_paisa": 150.50, "direction": "CREDIT", "reason": "Bonus"},
        )
        self.assertEqual(st_float, 400)
        self.assertEqual(json.loads(b_float.decode("utf-8"))["error"], "floating_point_rejected")

        # 2. Reject debit exceeding available funds
        st_insufficient, _, b_insufficient = self.dispatch(
            "POST",
            "/api/admin/users/1001/balance-adjustment",
            body={"amount_paisa": 99999999, "direction": "DEBIT", "reason": "Excess penalty"},
        )
        self.assertEqual(st_insufficient, 400)
        self.assertEqual(json.loads(b_insufficient.decode("utf-8"))["error"], "insufficient_funds")

        # 3. Successful CREDIT: 10,000 paisa (100.00 BDT)
        initial_bal = self.repo.get_user_balance(1001)["available_paisa"]
        st_credit, _, b_credit = self.dispatch(
            "POST",
            "/api/admin/users/1001/balance-adjustment",
            body={"amount_paisa": 10000, "direction": "CREDIT", "reason": "Loyalty reward credit"},
        )
        self.assertEqual(st_credit, 200)
        d_credit = json.loads(b_credit.decode("utf-8"))
        self.assertTrue(d_credit["success"])
        self.assertEqual(d_credit["new_balance_paisa"], initial_bal + 10000)

        # 4. Successful DEBIT: 5,000 paisa (50.00 BDT)
        st_debit, _, b_debit = self.dispatch(
            "POST",
            "/api/admin/users/1001/balance-adjustment",
            body={"amount_paisa": 5000, "direction": "DEBIT", "reason": "Fee adjustment"},
        )
        self.assertEqual(st_debit, 200)
        d_debit = json.loads(b_debit.decode("utf-8"))
        self.assertTrue(d_debit["success"])
        self.assertEqual(d_debit["new_balance_paisa"], initial_bal + 10000 - 5000)

        # Verify audit log recorded BALANCE_ADJUSTED
        logs = self.audit_service.list_logs(limit=10)
        adj_logs = [l for l in logs if l.get("action") == "BALANCE_ADJUSTED"]
        self.assertEqual(len(adj_logs), 2)


if __name__ == "__main__":
    unittest.main()
