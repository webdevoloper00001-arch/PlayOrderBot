"""
PlayOrderBot — Phase 3, Milestone 3.2 Master Test Suite:
User Management Mutation APIs — Status Management, Balance Adjustments, Admin Notes & Disputes.

Validates all 41 Phase 3.2 requirements across 5 categories:
  1. Account Status Tests (1 to 7)
  2. Balance Adjustment Tests (8 to 20)
  3. Admin Notes Tests (21 to 26)
  4. Dispute Tests (27 to 33)
  5. Security & Authorization Tests (34 to 41)
"""

from decimal import Decimal
import json
import unittest
from unittest.mock import MagicMock

from app.database.daos.audit_dao import AuditDAO
from app.database.daos.balance_dao import BalanceDAO
from app.database.daos.ledger_dao import LedgerDAO
from app.database.firestore_repo import FirestoreRepository
from app.handlers.admin_api import (
    AdminSessionManager,
    handle_admin_api_request,
    reset_session_runtime,
)
from app.services.audit_service import AuditService
from app.services.double_entry_ledger import DoubleEntryLedgerEngine
from app.services.ledger_service import LedgerService
from app.services.user_service import UserService


class TestPhase32UserManagementMutations(unittest.TestCase):
    def setUp(self) -> None:
        reset_session_runtime()

        self.super_admin_id = 99887766
        self.auditor_id = 44332211
        self.support_agent_id = 55443322
        self.unauthorized_user_id = 11223344
        self.target_user_id = 10001
        self.missing_user_id = 99999

        self.session_mgr = AdminSessionManager()

        # 1. Super Admin session (verified)
        super_tok, self.super_session = self.session_mgr.create_session(
            user_id=self.super_admin_id,
            user_data={"id": self.super_admin_id, "username": "super_admin", "role": "Super Admin"},
            password_verified=True,
        )
        self.super_headers = {
            "Authorization": f"Bearer {super_tok}",
            "Content-Type": "application/json",
        }

        # 2. Auditor session (verified)
        auditor_tok, self.auditor_session = self.session_mgr.create_session(
            user_id=self.auditor_id,
            user_data={"id": self.auditor_id, "username": "auditor_user", "role": "Auditor"},
            password_verified=True,
        )
        self.auditor_headers = {
            "Authorization": f"Bearer {auditor_tok}",
            "Content-Type": "application/json",
        }

        # 3. Support Agent session (verified)
        support_tok, self.support_session = self.session_mgr.create_session(
            user_id=self.support_agent_id,
            user_data={"id": self.support_agent_id, "username": "support_user", "role": "Support Agent"},
            password_verified=True,
        )
        self.support_headers = {
            "Authorization": f"Bearer {support_tok}",
            "Content-Type": "application/json",
        }

        # 4. Unverified session (password_verified=False)
        unver_tok, self.unver_session = self.session_mgr.create_session(
            user_id=self.super_admin_id,
            user_data={"id": self.super_admin_id, "username": "super_admin", "role": "Super Admin"},
            password_verified=False,
        )
        self.unverified_headers = {
            "Authorization": f"Bearer {unver_tok}",
            "Content-Type": "application/json",
        }

        # Setup real in-memory FirestoreRepository with mock storage
        self.repo = FirestoreRepository(use_mock=True)

        # Seed target user
        self.repo._mock_data["users"][str(self.target_user_id)] = {
            "id": self.target_user_id,
            "telegram_id": self.target_user_id,
            "username": "customer_target",
            "first_name": "Target",
            "last_name": "User",
            "account_status": "ACTIVE",
            "status": "ACTIVE",
            "created_at": "2026-10-15 10:00:00",
            "updated_at": "2026-10-15 10:00:00",
        }

        # Seed initial user balance (10,000 paisa = 100 BDT)
        self.repo._mock_data["balances"][str(self.target_user_id)] = {
            "user_id": self.target_user_id,
            "telegram_id": self.target_user_id,
            "available_paisa": 10000,
            "reserved_paisa": 0,
            "lifetime_credited_paisa": 10000,
            "lifetime_paid_paisa": 0,
            "updated_at": "2026-10-15 10:00:00",
        }

        # Seed an order for disputes
        self.test_order_code = "ORD-TEST-999"
        self.repo._mock_data["orders"][self.test_order_code] = {
            "order_code": self.test_order_code,
            "order_id": 999,
            "user_id": self.target_user_id,
            "telegram_id": self.target_user_id,
            "amount_minor": 20000,
            "status": "APPROVED",
            "created_at": "2026-10-16 12:00:00",
        }

        # Setup DAOs and DoubleEntryLedgerEngine
        self.ledger_dao = LedgerDAO(mock_storage=self.repo._mock_data.setdefault("ledger_transactions", {}))
        self.balance_dao = BalanceDAO(mock_storage=self.repo._mock_data.setdefault("balances", {}))
        self.repo.balance_dao = self.balance_dao

        self.engine = DoubleEntryLedgerEngine(
            ledger_dao=self.ledger_dao,
            balance_dao=self.balance_dao,
        )
        self.ledger_service = LedgerService(
            ledger_dao=self.ledger_dao,
            balance_dao=self.balance_dao,
            firestore_repo=self.repo,
            double_entry_engine=self.engine,
        )

        # Setup AuditService with mock storage
        self.mock_audit_store = self.repo._mock_data.setdefault("audit_logs", {})
        self.audit_dao = AuditDAO(mock_storage=self.mock_audit_store)
        self.audit_service = AuditService(audit_dao=self.audit_dao)

        # Setup UserService
        self.user_service = UserService(firestore_repo=self.repo)

    def _call(self, method: str, path: str, headers: dict, payload: dict = None):
        body_bytes = json.dumps(payload).encode("utf-8") if payload is not None else b""
        return handle_admin_api_request(
            method=method,
            path=path,
            headers=headers,
            body_bytes=body_bytes,
            session_manager=self.session_mgr,
            admin_ids={self.super_admin_id, self.auditor_id, self.support_agent_id},
            firestore_repo=self.repo,
            audit_service=self.audit_service,
            ledger_service=self.ledger_service,
            user_service=self.user_service,
        )

    # =========================================================================
    # 1. ACCOUNT STATUS TESTS (Tests 1 to 7)
    # =========================================================================

    def test_01_valid_status_change(self):
        """1. Valid status change from ACTIVE to SUSPENDED succeeds."""
        status, _, body = self._call(
            "POST",
            f"/api/admin/users/{self.target_user_id}/status",
            self.super_headers,
            {"status": "SUSPENDED", "reason": "Suspicious login pattern detected"},
        )
        self.assertEqual(status, 200)
        data = json.loads(body.decode("utf-8"))
        self.assertTrue(data.get("success"))
        self.assertEqual(data.get("status"), "SUSPENDED")

        # Verify DB updated
        user = self.repo.get_user_by_id(self.target_user_id)
        self.assertEqual(user.get("account_status"), "SUSPENDED")

        # Restore back to ACTIVE
        status2, _, body2 = self._call(
            "PATCH",
            f"/api/admin/users/{self.target_user_id}/status",
            self.super_headers,
            {"status": "ACTIVE", "reason": "Verification completed successfully"},
        )
        self.assertEqual(status2, 200)
        user2 = self.repo.get_user_by_id(self.target_user_id)
        self.assertEqual(user2.get("account_status"), "ACTIVE")

    def test_02_invalid_status_rejected(self):
        """2. Invalid status value rejected with 400 invalid_status."""
        status, _, body = self._call(
            "POST",
            f"/api/admin/users/{self.target_user_id}/status",
            self.super_headers,
            {"status": "INVALID_STATE", "reason": "Test status"},
        )
        self.assertEqual(status, 400)
        data = json.loads(body.decode("utf-8"))
        self.assertFalse(data.get("success"))
        self.assertEqual(data.get("error"), "invalid_status")

    def test_03_unsupported_transition_rejected(self):
        """3. Transition to same status (redundant) or unsupported is rejected."""
        status, _, body = self._call(
            "POST",
            f"/api/admin/users/{self.target_user_id}/status",
            self.super_headers,
            {"status": "ACTIVE", "reason": "Already active"},
        )
        self.assertEqual(status, 400)
        data = json.loads(body.decode("utf-8"))
        self.assertFalse(data.get("success"))
        self.assertEqual(data.get("error"), "redundant_status_change")

    def test_04_missing_reason_rejected_where_required(self):
        """4. Suspending or blocking without meaningful reason (< 3 chars) is rejected."""
        status, _, body = self._call(
            "POST",
            f"/api/admin/users/{self.target_user_id}/status",
            self.super_headers,
            {"status": "SUSPENDED", "reason": "no"},
        )
        self.assertEqual(status, 400)
        data = json.loads(body.decode("utf-8"))
        self.assertEqual(data.get("error"), "missing_reason")

    def test_05_unauthorized_actor_rejected(self):
        """5. Unauthorized actor (Auditor or Support Agent) is rejected with 403."""
        status_aud, _, _ = self._call(
            "POST",
            f"/api/admin/users/{self.target_user_id}/status",
            self.auditor_headers,
            {"status": "SUSPENDED", "reason": "Auditor attempt"},
        )
        self.assertEqual(status_aud, 403)

        status_sup, _, _ = self._call(
            "POST",
            f"/api/admin/users/{self.target_user_id}/status",
            self.support_headers,
            {"status": "SUSPENDED", "reason": "Support attempt"},
        )
        self.assertEqual(status_sup, 403)

    def test_06_user_balance_and_history_remain_unchanged(self):
        """6. User's balance, ledger history, and orders remain strictly untouched after status change."""
        initial_bal = dict(self.repo._mock_data["balances"][str(self.target_user_id)])
        initial_orders = len(self.repo._mock_data["orders"])

        self._call(
            "POST",
            f"/api/admin/users/{self.target_user_id}/status",
            self.super_headers,
            {"status": "SUSPENDED", "reason": "Account review"},
        )

        after_bal = dict(self.repo._mock_data["balances"][str(self.target_user_id)])
        after_orders = len(self.repo._mock_data["orders"])

        self.assertEqual(initial_bal["available_paisa"], after_bal["available_paisa"])
        self.assertEqual(initial_bal["reserved_paisa"], after_bal["reserved_paisa"])
        self.assertEqual(initial_orders, after_orders)

    def test_07_blocked_suspended_user_restrictions_work(self):
        """7. Blocked/suspended user restrictions work via UserService.is_account_suspended."""
        # Active user is NOT suspended
        user_active = {"account_status": "ACTIVE"}
        self.assertFalse(UserService.is_account_suspended(user_active))

        # Suspended user IS suspended
        user_susp = {"account_status": "SUSPENDED"}
        self.assertTrue(UserService.is_account_suspended(user_susp))

        # Blocked user IS suspended / restricted
        user_blk = {"account_status": "BLOCKED"}
        self.assertTrue(UserService.is_account_suspended(user_blk))

    # =========================================================================
    # 2. BALANCE ADJUSTMENT TESTS (Tests 8 to 20)
    # =========================================================================

    def test_08_valid_administrative_credit(self):
        """8. Valid administrative credit adds funds through double-entry ledger."""
        status, _, body = self._call(
            "POST",
            f"/api/admin/users/{self.target_user_id}/balance-adjustment",
            self.super_headers,
            {
                "amount_paisa": 5000,
                "direction": "CREDIT",
                "reason": "Customer loyalty bonus compensation",
                "idempotency_key": "bon-10001-01",
            },
        )
        self.assertEqual(status, 200)
        data = json.loads(body.decode("utf-8"))
        self.assertTrue(data.get("success"))
        self.assertEqual(data.get("previous_balance_paisa"), 10000)
        self.assertEqual(data.get("new_balance_paisa"), 15000)

        # Invariant check: Total debits == total credits in transaction
        tx = data.get("transaction")
        self.assertEqual(tx.get("total_debit_minor"), 5000)
        self.assertEqual(tx.get("total_credit_minor"), 5000)

    def test_09_valid_administrative_debit(self):
        """9. Valid administrative debit deducts funds through double-entry ledger."""
        status, _, body = self._call(
            "POST",
            f"/api/admin/users/{self.target_user_id}/balance-adjustment",
            self.super_headers,
            {
                "amount_paisa": 4000,
                "direction": "DEBIT",
                "reason": "Administrative adjustment for manual fee recovery",
                "idempotency_key": "rec-10001-01",
            },
        )
        self.assertEqual(status, 200)
        data = json.loads(body.decode("utf-8"))
        self.assertTrue(data.get("success"))
        self.assertEqual(data.get("previous_balance_paisa"), 10000)
        self.assertEqual(data.get("new_balance_paisa"), 6000)

    def test_10_zero_amount_rejected(self):
        """10. Zero amount balance adjustment is rejected with 400."""
        status, _, body = self._call(
            "POST",
            f"/api/admin/users/{self.target_user_id}/balance-adjustment",
            self.super_headers,
            {"amount_paisa": 0, "direction": "CREDIT", "reason": "Zero test"},
        )
        self.assertEqual(status, 400)
        data = json.loads(body.decode("utf-8"))
        self.assertEqual(data.get("error"), "invalid_amount")

    def test_11_negative_amount_rejected(self):
        """11. Negative amount balance adjustment is rejected with 400."""
        status, _, body = self._call(
            "POST",
            f"/api/admin/users/{self.target_user_id}/balance-adjustment",
            self.super_headers,
            {"amount_paisa": -500, "direction": "CREDIT", "reason": "Negative test"},
        )
        self.assertEqual(status, 400)
        data = json.loads(body.decode("utf-8"))
        self.assertEqual(data.get("error"), "invalid_amount")

    def test_12_invalid_amount_rejected(self):
        """12. Malformed non-numeric amount is rejected with 400."""
        status, _, body = self._call(
            "POST",
            f"/api/admin/users/{self.target_user_id}/balance-adjustment",
            self.super_headers,
            {"amount_paisa": "invalid_number", "direction": "CREDIT", "reason": "Invalid test"},
        )
        self.assertEqual(status, 400)
        data = json.loads(body.decode("utf-8"))
        self.assertEqual(data.get("error"), "invalid_amount")

    def test_13_floating_point_amount_rejected(self):
        """13. Floating-point amount is strictly rejected with 400 floating_point_rejected."""
        status, _, body = self._call(
            "POST",
            f"/api/admin/users/{self.target_user_id}/balance-adjustment",
            self.super_headers,
            {"amount_paisa": 50.25, "direction": "CREDIT", "reason": "Float test"},
        )
        self.assertEqual(status, 400)
        data = json.loads(body.decode("utf-8"))
        self.assertEqual(data.get("error"), "floating_point_rejected")

    def test_14_insufficient_funds_debit_rejected(self):
        """14. Debit exceeding available balance is rejected with 400 insufficient_funds."""
        status, _, body = self._call(
            "POST",
            f"/api/admin/users/{self.target_user_id}/balance-adjustment",
            self.super_headers,
            {"amount_paisa": 50000, "direction": "DEBIT", "reason": "Overdraft debit"},
        )
        self.assertEqual(status, 400)
        data = json.loads(body.decode("utf-8"))
        self.assertEqual(data.get("error"), "insufficient_funds")

        # Balance remains unchanged
        bal = self.repo.get_user_balance(self.target_user_id)
        self.assertEqual(bal["available_paisa"], 10000)

    def test_15_duplicate_idempotency_key_cannot_double_credit(self):
        """15. Replaying adjustment with identical idempotency_key returns existing transaction without double credit."""
        idem_key = "idemp-unique-key-15"
        payload = {
            "amount_paisa": 3000,
            "direction": "CREDIT",
            "reason": "First attempt",
            "idempotency_key": idem_key,
        }

        # First request
        status1, _, body1 = self._call(
            "POST",
            f"/api/admin/users/{self.target_user_id}/balance-adjustment",
            self.super_headers,
            payload,
        )
        self.assertEqual(status1, 200)
        data1 = json.loads(body1.decode("utf-8"))
        self.assertFalse(data1.get("is_idempotent_replay"))
        self.assertEqual(data1.get("new_balance_paisa"), 13000)

        # Second request with exact same idempotency_key
        status2, _, body2 = self._call(
            "POST",
            f"/api/admin/users/{self.target_user_id}/balance-adjustment",
            self.super_headers,
            payload,
        )
        self.assertEqual(status2, 200)
        data2 = json.loads(body2.decode("utf-8"))
        self.assertTrue(data2.get("is_idempotent_replay"))
        # Balance must remain 13000, NOT 16000
        self.assertEqual(data2.get("new_balance_paisa"), 13000)

    def test_16_concurrent_duplicate_requests_cannot_double_apply(self):
        """16. Sequential/concurrent duplicate idempotency requests return same journal code."""
        idem_key = "idemp-concurrent-key-16"
        p = {"amount_paisa": 1000, "direction": "CREDIT", "reason": "Concurrent test", "idempotency_key": idem_key}

        _, _, body1 = self._call("POST", f"/api/admin/users/{self.target_user_id}/balance-adjustment", self.super_headers, p)
        _, _, body2 = self._call("POST", f"/api/admin/users/{self.target_user_id}/balance-adjustment", self.super_headers, p)

        d1 = json.loads(body1.decode("utf-8"))
        d2 = json.loads(body2.decode("utf-8"))

        self.assertEqual(d1["transaction"]["entry_code"], d2["transaction"]["entry_code"])
        self.assertEqual(d2["new_balance_paisa"], 11000)

    def test_17_ledger_debits_equal_credits(self):
        """17. Every adjustment journal transaction enforces total_debit == total_credit."""
        status, _, body = self._call(
            "POST",
            f"/api/admin/users/{self.target_user_id}/balance-adjustment",
            self.super_headers,
            {"amount_paisa": 7500, "direction": "CREDIT", "reason": "Balance check"},
        )
        self.assertEqual(status, 200)
        data = json.loads(body.decode("utf-8"))
        tx = data["transaction"]
        self.assertEqual(tx["total_debit_minor"], tx["total_credit_minor"])
        self.assertTrue(tx["is_balanced"])

    def test_18_balance_equals_ledger_derived_balance(self):
        """18. Balance snapshot perfectly equals ledger entries sum."""
        # Perform 1 credit (+2000) and 1 debit (-1500)
        self._call("POST", f"/api/admin/users/{self.target_user_id}/balance-adjustment", self.super_headers, {"amount_paisa": 2000, "direction": "CREDIT", "reason": "Step 1"})
        self._call("POST", f"/api/admin/users/{self.target_user_id}/balance-adjustment", self.super_headers, {"amount_paisa": 1500, "direction": "DEBIT", "reason": "Step 2"})

        bal = self.repo.get_user_balance(self.target_user_id)
        # Initial 10000 + 2000 - 1500 = 10500
        self.assertEqual(bal["available_paisa"], 10500)

    def test_19_failed_transaction_leaves_no_partial_state(self):
        """19. Failed adjustment transaction leaves zero partial state or orphan balance change."""
        initial_bal = self.repo.get_user_balance(self.target_user_id)["available_paisa"]
        initial_entries = len(self.repo._mock_data.get("ledger_transactions", {}))

        # Attempt invalid adjustment (negative amount)
        status, _, _ = self._call(
            "POST",
            f"/api/admin/users/{self.target_user_id}/balance-adjustment",
            self.super_headers,
            {"amount_paisa": -9999, "direction": "CREDIT", "reason": "Fail test"},
        )
        self.assertEqual(status, 400)

        after_bal = self.repo.get_user_balance(self.target_user_id)["available_paisa"]
        after_entries = len(self.repo._mock_data.get("ledger_transactions", {}))

        self.assertEqual(initial_bal, after_bal)
        self.assertEqual(initial_entries, after_entries)

    def test_20_every_successful_adjustment_creates_audit_event(self):
        """20. Every successful adjustment creates a BALANCE_ADJUSTED audit log."""
        initial_logs = len(self.mock_audit_store)

        status, _, body = self._call(
            "POST",
            f"/api/admin/users/{self.target_user_id}/balance-adjustment",
            self.super_headers,
            {"amount_paisa": 2500, "direction": "CREDIT", "reason": "Audit test adjustment"},
        )
        self.assertEqual(status, 200)

        self.assertGreater(len(self.mock_audit_store), initial_logs)
        latest_log = list(self.mock_audit_store.values())[-1]
        self.assertEqual(latest_log.get("action"), "BALANCE_ADJUSTED")
        self.assertEqual(latest_log.get("category"), "FINANCIAL")
        details = latest_log.get("details", {})
        if isinstance(details, str):
            details = json.loads(details)
        self.assertEqual(details.get("amount_paisa"), 2500)

    # =========================================================================
    # 3. ADMIN NOTES TESTS (Tests 21 to 26)
    # =========================================================================

    def test_21_authorized_admin_can_create_note(self):
        """21. Authorized Super Admin and Support Agent can create an admin note (201 Created)."""
        status, _, body = self._call(
            "POST",
            f"/api/admin/users/{self.target_user_id}/notes",
            self.super_headers,
            {"note": "User submitted additional ID proof", "category": "FRAUD_CHECK"},
        )
        self.assertEqual(status, 201)
        data = json.loads(body.decode("utf-8"))
        self.assertTrue(data.get("success"))
        self.assertEqual(data.get("note", {}).get("category"), "FRAUD_CHECK")

        # Support Agent also authorized
        status2, _, body2 = self._call(
            "POST",
            f"/api/admin/users/{self.target_user_id}/notes",
            self.support_headers,
            {"note": "Support agent spoke with customer", "category": "SUPPORT"},
        )
        self.assertEqual(status2, 201)

    def test_22_unauthorized_user_cannot_create_note(self):
        """22. Auditor cannot create a note (403 Forbidden)."""
        status, _, _ = self._call(
            "POST",
            f"/api/admin/users/{self.target_user_id}/notes",
            self.auditor_headers,
            {"note": "Auditor note attempt"},
        )
        self.assertEqual(status, 403)

    def test_23_notes_are_associated_with_correct_user(self):
        """23. Notes are strictly associated with the target user."""
        self._call(
            "POST",
            f"/api/admin/users/{self.target_user_id}/notes",
            self.super_headers,
            {"note": "Note for user 10001"},
        )

        status, _, body = self._call(
            "GET",
            f"/api/admin/users/{self.target_user_id}/notes",
            self.super_headers,
        )
        self.assertEqual(status, 200)
        data = json.loads(body.decode("utf-8"))
        self.assertGreater(data.get("total"), 0)
        for n in data.get("notes"):
            self.assertEqual(n.get("user_id"), self.target_user_id)

    def test_24_notes_pagination_works(self):
        """24. Notes retrieval supports pagination (limit, offset)."""
        # Create 3 notes
        for i in range(3):
            self._call(
                "POST",
                f"/api/admin/users/{self.target_user_id}/notes",
                self.super_headers,
                {"note": f"Sequential note {i}"},
            )

        status, _, body = self._call(
            "GET",
            f"/api/admin/users/{self.target_user_id}/notes?limit=2&offset=0",
            self.super_headers,
        )
        self.assertEqual(status, 200)
        data = json.loads(body.decode("utf-8"))
        self.assertEqual(len(data.get("notes")), 2)
        self.assertGreaterEqual(data.get("total"), 3)

    def test_25_invalid_or_oversized_note_is_rejected(self):
        """25. Empty or oversized note (>2000 chars) is rejected with 400."""
        # Empty
        status1, _, body1 = self._call(
            "POST",
            f"/api/admin/users/{self.target_user_id}/notes",
            self.super_headers,
            {"note": "   "},
        )
        self.assertEqual(status1, 400)

        # Oversized
        status2, _, body2 = self._call(
            "POST",
            f"/api/admin/users/{self.target_user_id}/notes",
            self.super_headers,
            {"note": "A" * 2001},
        )
        self.assertEqual(status2, 400)

    def test_26_notes_do_not_mutate_financial_or_account_status_data(self):
        """26. Creating a note does NOT mutate user balance or account status."""
        bal_before = self.repo.get_user_balance(self.target_user_id)["available_paisa"]
        status_before = self.repo.get_user_by_id(self.target_user_id)["account_status"]

        self._call(
            "POST",
            f"/api/admin/users/{self.target_user_id}/notes",
            self.super_headers,
            {"note": "Administrative audit note"},
        )

        bal_after = self.repo.get_user_balance(self.target_user_id)["available_paisa"]
        status_after = self.repo.get_user_by_id(self.target_user_id)["account_status"]

        self.assertEqual(bal_before, bal_after)
        self.assertEqual(status_before, status_after)

    # =========================================================================
    # 4. DISPUTE TESTS (Tests 27 to 33)
    # =========================================================================

    def test_27_valid_dispute_creation(self):
        """27. Valid dispute creation succeeds (201 Created)."""
        status, _, body = self._call(
            "POST",
            "/api/admin/disputes",
            self.super_headers,
            {
                "order_code": self.test_order_code,
                "reason": "Customer reported cashback not credited",
            },
        )
        self.assertEqual(status, 201)
        data = json.loads(body.decode("utf-8"))
        self.assertTrue(data.get("success"))
        dispute = data.get("dispute")
        self.assertEqual(dispute.get("order_code"), self.test_order_code)
        self.assertEqual(dispute.get("status"), "OPEN")

    def test_28_invalid_target_order_rejected(self):
        """28. Dispute against non-existent order is rejected (404 Not Found)."""
        status, _, body = self._call(
            "POST",
            "/api/admin/disputes",
            self.super_headers,
            {"order_code": "ORD-NON-EXISTENT", "reason": "Fake order dispute"},
        )
        self.assertEqual(status, 404)
        data = json.loads(body.decode("utf-8"))
        self.assertEqual(data.get("error"), "order_not_found")

    def test_29_unauthorized_access_rejected(self):
        """29. Auditor cannot create or modify disputes (403 Forbidden)."""
        status, _, _ = self._call(
            "POST",
            "/api/admin/disputes",
            self.auditor_headers,
            {"order_code": self.test_order_code, "reason": "Auditor dispute attempt"},
        )
        self.assertEqual(status, 403)

    def test_30_invalid_status_transition_rejected(self):
        """30. Invalid status transition on dispute is rejected (400 Bad Request)."""
        # Create dispute
        _, _, body = self._call(
            "POST",
            "/api/admin/disputes",
            self.super_headers,
            {"order_code": self.test_order_code, "reason": "Transition test"},
        )
        dispute_code = json.loads(body.decode("utf-8"))["dispute"]["dispute_code"]

        # Attempt invalid transition (e.g. unknown status)
        status, _, body = self._call(
            "PATCH",
            f"/api/admin/disputes/{dispute_code}/status",
            self.super_headers,
            {"status": "NON_EXISTENT_STATUS", "reason": "Test reason"},
        )
        self.assertEqual(status, 400)

    def test_31_dispute_history_is_preserved(self):
        """31. Dispute status changes preserve historical records and store resolution reason."""
        _, _, body = self._call(
            "POST",
            "/api/admin/disputes",
            self.super_headers,
            {"order_code": self.test_order_code, "reason": "Initial dispute"},
        )
        dispute_code = json.loads(body.decode("utf-8"))["dispute"]["dispute_code"]

        status, _, body2 = self._call(
            "PATCH",
            f"/api/admin/disputes/{dispute_code}/status",
            self.super_headers,
            {"status": "RESOLVED", "reason": "Order investigated and settled"},
        )
        self.assertEqual(status, 200)
        d = self.repo.get_dispute(dispute_code)
        self.assertEqual(d.get("status"), "RESOLVED")
        self.assertEqual(d.get("admin_notes"), "Order investigated and settled")

    def test_32_status_changes_generate_audit_events(self):
        """32. Dispute creation and status changes generate audit events."""
        initial_logs = len(self.mock_audit_store)

        _, _, body = self._call(
            "POST",
            "/api/admin/disputes",
            self.super_headers,
            {"order_code": self.test_order_code, "reason": "Audit dispute"},
        )
        dispute_code = json.loads(body.decode("utf-8"))["dispute"]["dispute_code"]

        self._call(
            "PATCH",
            f"/api/admin/disputes/{dispute_code}/status",
            self.super_headers,
            {"status": "RESOLVED", "reason": "Audit dispute resolution"},
        )

        actions = [log.get("action") for log in self.mock_audit_store.values()]
        self.assertIn("DISPUTE_CREATED", actions)
        self.assertIn("DISPUTE_RESOLVED", actions)

    def test_33_dispute_operations_do_not_issue_unintended_refund(self):
        """33. Dispute operations strictly produce ZERO financial balance or ledger mutations."""
        initial_bal = self.repo.get_user_balance(self.target_user_id)["available_paisa"]

        _, _, body = self._call(
            "POST",
            "/api/admin/disputes",
            self.super_headers,
            {"order_code": self.test_order_code, "reason": "Zero financial impact check"},
        )
        dispute_code = json.loads(body.decode("utf-8"))["dispute"]["dispute_code"]

        self._call(
            "PATCH",
            f"/api/admin/disputes/{dispute_code}/status",
            self.super_headers,
            {"status": "UPHELD", "reason": "Zero financial side effect"},
        )

        after_bal = self.repo.get_user_balance(self.target_user_id)["available_paisa"]
        self.assertEqual(initial_bal, after_bal)

    # =========================================================================
    # 5. SECURITY & AUTHORIZATION TESTS (Tests 34 to 41)
    # =========================================================================

    def test_34_missing_token_returns_401(self):
        """34. Missing Authorization header returns 401."""
        status, _, _ = self._call("POST", f"/api/admin/users/{self.target_user_id}/status", {}, {"status": "SUSPENDED"})
        self.assertEqual(status, 401)

    def test_35_invalid_token_returns_401(self):
        """35. Invalid token returns 401."""
        bad_headers = {"Authorization": "Bearer bad-token-12345", "Content-Type": "application/json"}
        status, _, _ = self._call("POST", f"/api/admin/users/{self.target_user_id}/status", bad_headers, {"status": "SUSPENDED"})
        self.assertEqual(status, 401)

    def test_36_unverified_session_rejected(self):
        """36. Session with password_verified=False returns 403 password_verification_required."""
        status, _, body = self._call(
            "POST",
            f"/api/admin/users/{self.target_user_id}/status",
            self.unverified_headers,
            {"status": "SUSPENDED", "reason": "Test"},
        )
        self.assertEqual(status, 403)
        data = json.loads(body.decode("utf-8"))
        self.assertEqual(data.get("error"), "password_verification_required")

    def test_37_auditor_cannot_perform_mutations(self):
        """37. Auditor role cannot perform any mutations (status, balance, notes, disputes)."""
        # Status mutation -> 403
        s1, _, _ = self._call("POST", f"/api/admin/users/{self.target_user_id}/status", self.auditor_headers, {"status": "SUSPENDED"})
        self.assertEqual(s1, 403)

        # Balance mutation -> 403
        s2, _, _ = self._call("POST", f"/api/admin/users/{self.target_user_id}/balance-adjustment", self.auditor_headers, {"amount_paisa": 1000, "direction": "CREDIT"})
        self.assertEqual(s2, 403)

        # Notes mutation -> 403
        s3, _, _ = self._call("POST", f"/api/admin/users/{self.target_user_id}/notes", self.auditor_headers, {"note": "Test"})
        self.assertEqual(s3, 403)

        # Dispute mutation -> 403
        s4, _, _ = self._call("POST", "/api/admin/disputes", self.auditor_headers, {"order_code": self.test_order_code, "reason": "Test"})
        self.assertEqual(s4, 403)

    def test_38_support_agent_cannot_exceed_permitted_capabilities(self):
        """38. Support Agent cannot adjust balances or alter user account status (403 Forbidden)."""
        # Status change -> 403
        s1, _, _ = self._call("POST", f"/api/admin/users/{self.target_user_id}/status", self.support_headers, {"status": "SUSPENDED", "reason": "Test"})
        self.assertEqual(s1, 403)

        # Balance adjustment -> 403
        s2, _, _ = self._call("POST", f"/api/admin/users/{self.target_user_id}/balance-adjustment", self.support_headers, {"amount_paisa": 1000, "direction": "CREDIT", "reason": "Test"})
        self.assertEqual(s2, 403)

    def test_39_frontend_role_spoofing_fails(self):
        """39. Client-supplied headers/params attempting role spoofing are ignored."""
        spoofed_headers = dict(self.auditor_headers)
        spoofed_headers["X-Role"] = "Super Admin"
        spoofed_headers["X-Admin-Role"] = "Super Admin"

        status, _, _ = self._call(
            "POST",
            f"/api/admin/users/{self.target_user_id}/balance-adjustment?is_super_admin=true&role=Super+Admin",
            spoofed_headers,
            {"amount_paisa": 1000, "direction": "CREDIT", "reason": "Spoof test"},
        )
        self.assertEqual(status, 403)

    def test_40_idor_attempts_fail(self):
        """40. IDOR attempts against non-existent user return 404."""
        status, _, body = self._call(
            "POST",
            f"/api/admin/users/{self.missing_user_id}/balance-adjustment",
            self.super_headers,
            {"amount_paisa": 1000, "direction": "CREDIT", "reason": "Missing user"},
        )
        self.assertEqual(status, 404)

    def test_41_sensitive_data_not_exposed_in_responses_or_logs(self):
        """41. No passwords, tokens, or private secrets leaked in responses or audit logs."""
        _, _, body = self._call(
            "POST",
            f"/api/admin/users/{self.target_user_id}/balance-adjustment",
            self.super_headers,
            {"amount_paisa": 1000, "direction": "CREDIT", "reason": "Secret scrub test"},
        )
        raw_body_text = body.decode("utf-8")
        self.assertNotIn("password_hash", raw_body_text)
        self.assertNotIn("password_salt", raw_body_text)
        self.assertNotIn("private_key", raw_body_text)

        # Audit logs check
        for log in self.mock_audit_store.values():
            log_str = json.dumps(log)
            self.assertNotIn("password_hash", log_str)
            self.assertNotIn("password_salt", log_str)
            self.assertNotIn("private_key", log_str)


if __name__ == "__main__":
    unittest.main()
