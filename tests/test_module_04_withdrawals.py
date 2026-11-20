"""
Unit and Integration Test Suite for Module 04 — Withdrawals.

Covers:
1. Withdrawal listing with server-side pagination, status filtering, and search.
2. Strict FIFO queue ordering for pending requests (oldest requested first).
3. Retrieval of individual withdrawal details with privacy masking.
4. Administrative approval flow and duplicate-approval prevention.
5. Administrative rejection flow, mandatory review note validation, and atomic fund release.
6. Ability to reject an already approved withdrawal and refund reserved vault funds.
7. Disbursal confirmation (mark-paid) with mandatory transaction reference and double-entry ledger.
8. Role-Based Access Control (RBAC):
   - Unauthenticated requests rejected with 401.
   - Roles without withdrawals:read rejected with 403 on GET.
   - Roles without withdrawals:write (support, auditor, viewer) rejected with 403 on mutations.
   - Account reveal strictly restricted to Super Admin.
9. Integer-paisa balance accounting and double-entry ledger invariants.
10. Resilient querying without Cloud Firestore composite index requirements.
"""

from __future__ import annotations

import json
from decimal import Decimal
import unittest
from unittest.mock import MagicMock

from app.database.daos.balance_dao import BalanceDAO
from app.database.daos.ledger_dao import LedgerDAO
from app.database.firestore_repo import FirestoreRepository
from app.handlers.admin_api import (
    AdminSessionManager,
    NonceRegistry,
    handle_admin_api_request,
    reset_session_runtime,
)
from app.services.audit_service import AuditService
from app.services.double_entry_ledger import DoubleEntryLedgerEngine
from app.services.ledger_service import LedgerService
from app.services.payout_service import PayoutService


class TestModule04Withdrawals(unittest.TestCase):
    """Test suite covering full-stack functionality for Admin Panel Module 04: Withdrawals."""

    def setUp(self) -> None:
        reset_session_runtime()

        # Super Admin
        self.super_admin_id = 99887766
        # Support Agent (has read, but lacks withdrawals:write)
        self.support_id = 55443322
        # Auditor (has read, lacks withdrawals:write)
        self.auditor_id = 44332211
        # Restricted / Guest (lacks withdrawals:read and write)
        self.restricted_id = 11223344

        self.authorized_ids = {self.super_admin_id, self.support_id, self.auditor_id, self.restricted_id}

        self.mock_storage = {
            "users": {},
            "balances": {},
            "orders": {},
            "withdrawals": {},
            "ledger_transactions": {},
            "audit_logs": {},
            "admin_accounts": {},
        }

        self.repo = FirestoreRepository(use_mock=True)
        self.repo._mock_data = self.mock_storage

        # Setup ledger DAOs and engine for double-entry consistency
        self.repo.balance_dao = BalanceDAO(client=None, mock_storage=self.mock_storage["balances"])
        self.repo.ledger_dao = LedgerDAO(client=None, mock_storage=self.mock_storage["ledger_transactions"])
        self.ledger_engine = DoubleEntryLedgerEngine(balance_dao=self.repo.balance_dao, ledger_dao=self.repo.ledger_dao)
        self.ledger_service = LedgerService(firestore_repo=self.repo)
        self.ledger_service.engine = self.ledger_engine

        from app.database.daos.audit_dao import AuditDAO
        self.repo.audit_dao = AuditDAO(client=None, mock_storage=self.mock_storage["audit_logs"])
        self.audit_service = AuditService(firestore_repo=self.repo, audit_dao=self.repo.audit_dao)
        self.payout_service = PayoutService(firestore_repo=self.repo)

        self.session_mgr = AdminSessionManager(firestore_repo=self.repo)
        self.nonce_reg = NonceRegistry()

        # Create sessions
        self.super_token, _ = self.session_mgr.create_session(
            user_id=self.super_admin_id,
            user_data={"id": self.super_admin_id, "username": "super_admin", "role": "Super Admin"},
            password_verified=True,
        )

        self.support_token, _ = self.session_mgr.create_session(
            user_id=self.support_id,
            user_data={"id": self.support_id, "username": "support_guy", "role": "support_agent"},
            password_verified=True,
        )

        self.auditor_token, _ = self.session_mgr.create_session(
            user_id=self.auditor_id,
            user_data={"id": self.auditor_id, "username": "auditor_lady", "role": "auditor"},
            password_verified=True,
        )

        self.restricted_token, _ = self.session_mgr.create_session(
            user_id=self.restricted_id,
            user_data={"id": self.restricted_id, "username": "guest_admin", "role": "guest"},
            password_verified=True,
        )

        # Seed sample users and withdrawals
        self._seed_sample_data()

    def _seed_sample_data(self) -> None:
        # Seed users
        for uid in (1001, 1002, 1003):
            self.mock_storage["users"][str(uid)] = {
                "id": uid,
                "user_id": uid,
                "telegram_id": uid,
                "username": f"user_{uid}",
                "account_status": "ACTIVE",
                "status": "ACTIVE",
            }
            # Balance: 50,000 paisa available, 10,000 paisa reserved
            self.mock_storage["balances"][str(uid)] = {
                "user_id": uid,
                "telegram_id": uid,
                "available_paisa": 50000,
                "reserved_paisa": 10000,
                "lifetime_paid_paisa": 0,
            }

        # Seed withdrawals with different statuses and creation times
        payouts = [
            {
                "payout_code": "PAY-PENDING-01",
                "user_id": 1001,
                "telegram_id": 1001,
                "payment_method": "bKash",
                "recipient_wallet": "01811223344",
                "amount_minor": 10000,
                "status": "REQUESTED",
                "created_at": "2026-11-10 10:00:00",
            },
            {
                "payout_code": "PAY-PENDING-02",
                "user_id": 1002,
                "telegram_id": 1002,
                "payment_method": "Nagad",
                "recipient_wallet": "01722334455",
                "amount_minor": 15000,
                "status": "UNDER_REVIEW",
                "created_at": "2026-11-12 11:30:00",
            },
            {
                "payout_code": "PAY-APPROVED-01",
                "user_id": 1003,
                "telegram_id": 1003,
                "payment_method": "Bank",
                "recipient_wallet": "1234567890",
                "amount_minor": 20000,
                "status": "APPROVED",
                "reviewed_by": self.super_admin_id,
                "reviewed_at": "2026-11-14 14:00:00",
                "created_at": "2026-11-13 09:00:00",
            },
            {
                "payout_code": "PAY-PAID-01",
                "user_id": 1001,
                "telegram_id": 1001,
                "payment_method": "bKash",
                "recipient_wallet": "01811223344",
                "amount_minor": 5000,
                "status": "PAID",
                "payment_reference": "TRX998877",
                "reviewed_by": self.super_admin_id,
                "reviewed_at": "2026-11-15 16:00:00",
                "created_at": "2026-11-08 08:00:00",
            },
            {
                "payout_code": "PAY-REJECTED-01",
                "user_id": 1002,
                "telegram_id": 1002,
                "payment_method": "Binance",
                "recipient_wallet": "998877665",
                "amount_minor": 8000,
                "status": "REJECTED",
                "review_note": "Invalid account credentials",
                "reviewed_by": self.super_admin_id,
                "reviewed_at": "2026-11-09 12:00:00",
                "created_at": "2026-11-07 10:00:00",
            },
        ]

        for p in payouts:
            self.mock_storage["withdrawals"][p["payout_code"]] = p

    def _dispatch(
        self,
        method: str,
        path: str,
        token: str | None = None,
        body: dict | None = None,
    ) -> tuple[int, dict, dict]:
        headers = {
            "Host": "playorderbot-83v8.onrender.com",
            "Content-Type": "application/json",
        }
        if token:
            headers["Authorization"] = f"Bearer {token}"
            headers["X-CSRF-Token"] = "test_csrf_token"

        body_bytes = json.dumps(body).encode("utf-8") if body is not None else b""
        status, resp_headers, resp_bytes = handle_admin_api_request(
            method=method,
            path=path,
            headers=headers,
            body_bytes=body_bytes,
            session_manager=self.session_mgr,
            nonce_registry=self.nonce_reg,
            admin_ids=self.authorized_ids,
            firestore_repo=self.repo,
            payout_service=self.payout_service,
            audit_service=self.audit_service,
            ledger_service=self.ledger_service,
        )
        parsed = {}
        if resp_bytes:
            try:
                parsed = json.loads(resp_bytes.decode("utf-8"))
            except Exception:
                pass
        return status, dict(resp_headers), parsed

    # -------------------------------------------------------------------------
    # 1. Listing, Pagination, Filters & Search Tests
    # -------------------------------------------------------------------------

    def test_01_withdrawal_list_all_pagination(self) -> None:
        """GET /api/admin/withdrawals returns all payouts with correct total and pagination metadata."""
        status, _, body = self._dispatch("GET", "/api/admin/withdrawals?limit=3&offset=0", token=self.super_token)
        self.assertEqual(status, 200)
        self.assertTrue(body.get("success"))
        self.assertEqual(body.get("total"), 5)
        self.assertEqual(len(body.get("withdrawals", [])), 3)

    def test_02_withdrawal_list_status_filter_pending_fifo(self) -> None:
        """GET /api/admin/withdrawals?status=REQUESTED returns only pending requests ordered FIFO (oldest first)."""
        status, _, body = self._dispatch("GET", "/api/admin/withdrawals?status=REQUESTED", token=self.super_token)
        self.assertEqual(status, 200)
        items = body.get("withdrawals", [])
        self.assertEqual(len(items), 2)
        # Verify oldest requested item is first (PAY-PENDING-01 from Nov 10 vs PAY-PENDING-02 from Nov 12)
        self.assertEqual(items[0]["payout_code"], "PAY-PENDING-01")
        self.assertEqual(items[1]["payout_code"], "PAY-PENDING-02")
        # Verify queue positions
        self.assertEqual(items[0].get("queue_position"), 1)
        self.assertEqual(items[1].get("queue_position"), 2)

    def test_03_withdrawal_list_status_filter_approved(self) -> None:
        """GET /api/admin/withdrawals?status=APPROVED returns strictly approved payouts."""
        status, _, body = self._dispatch("GET", "/api/admin/withdrawals?status=APPROVED", token=self.super_token)
        self.assertEqual(status, 200)
        items = body.get("withdrawals", [])
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0]["payout_code"], "PAY-APPROVED-01")
        self.assertEqual(items[0]["status"], "APPROVED")

    def test_04_withdrawal_list_status_filter_paid(self) -> None:
        """GET /api/admin/withdrawals?status=PAID returns strictly completed payouts."""
        status, _, body = self._dispatch("GET", "/api/admin/withdrawals?status=PAID", token=self.super_token)
        self.assertEqual(status, 200)
        items = body.get("withdrawals", [])
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0]["payout_code"], "PAY-PAID-01")
        self.assertEqual(items[0]["status"], "PAID")

    def test_05_withdrawal_list_status_filter_rejected(self) -> None:
        """GET /api/admin/withdrawals?status=REJECTED returns strictly rejected payouts."""
        status, _, body = self._dispatch("GET", "/api/admin/withdrawals?status=REJECTED", token=self.super_token)
        self.assertEqual(status, 200)
        items = body.get("withdrawals", [])
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0]["payout_code"], "PAY-REJECTED-01")
        self.assertEqual(items[0]["status"], "REJECTED")

    def test_06_withdrawal_list_search_by_payout_code(self) -> None:
        """GET /api/admin/withdrawals?search=PAY-PENDING-02 isolates matching payout code."""
        status, _, body = self._dispatch("GET", "/api/admin/withdrawals?search=PAY-PENDING-02", token=self.super_token)
        self.assertEqual(status, 200)
        items = body.get("withdrawals", [])
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0]["payout_code"], "PAY-PENDING-02")

    def test_07_withdrawal_list_search_by_user_id(self) -> None:
        """GET /api/admin/withdrawals?search=1003 isolates withdrawals for user 1003."""
        status, _, body = self._dispatch("GET", "/api/admin/withdrawals?search=1003", token=self.super_token)
        self.assertEqual(status, 200)
        items = body.get("withdrawals", [])
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0]["user_id"], 1003)

    def test_08_withdrawal_list_search_by_account_phone(self) -> None:
        """GET /api/admin/withdrawals?search=01811223344 isolates matching destination account."""
        status, _, body = self._dispatch("GET", "/api/admin/withdrawals?search=01811223344", token=self.super_token)
        self.assertEqual(status, 200)
        items = body.get("withdrawals", [])
        # Both PAY-PENDING-01 and PAY-PAID-01 used this phone number
        self.assertEqual(len(items), 2)

    # -------------------------------------------------------------------------
    # 2. Detail Lookup & Privacy Masking Tests
    # -------------------------------------------------------------------------

    def test_09_withdrawal_detail_lookup_success(self) -> None:
        """GET /api/admin/withdrawals/{payout_code} returns full payout details with masked account."""
        status, _, body = self._dispatch("GET", "/api/admin/withdrawals/PAY-PENDING-01", token=self.super_token)
        self.assertEqual(status, 200)
        self.assertTrue(body.get("success"))
        w = body.get("withdrawal", {})
        self.assertEqual(w.get("payout_code"), "PAY-PENDING-01")
        self.assertEqual(w.get("payment_method"), "bKash")
        # Ensure account is masked
        self.assertTrue(w.get("account_number_masked", "").startswith("***") or "*" in w.get("account_number_masked", ""))
        self.assertEqual(w.get("amount_bdt"), 100.0)

    def test_10_withdrawal_detail_not_found_returns_404(self) -> None:
        """GET /api/admin/withdrawals/{nonexistent} returns HTTP 404."""
        status, _, body = self._dispatch("GET", "/api/admin/withdrawals/PAY-NONEXISTENT", token=self.super_token)
        self.assertEqual(status, 404)
        self.assertFalse(body.get("success"))
        self.assertEqual(body.get("error"), "payout_not_found")

    # -------------------------------------------------------------------------
    # 3. Approval Flow & Idempotency Tests
    # -------------------------------------------------------------------------

    def test_11_withdrawal_approve_success(self) -> None:
        """POST /api/admin/withdrawals/{payout_code}/approve transitions status to APPROVED and audits action."""
        payload = {"review_note": "Verified KYC and activity"}
        status, _, body = self._dispatch("POST", "/api/admin/withdrawals/PAY-PENDING-01/approve", token=self.super_token, body=payload)
        self.assertEqual(status, 200)
        self.assertTrue(body.get("success"))

        # Verify updated status in repository
        p = self.repo.get_payout_by_code("PAY-PENDING-01")
        self.assertEqual(p.get("status"), "APPROVED")
        self.assertEqual(p.get("reviewed_by"), self.super_admin_id)
        self.assertEqual(p.get("review_note"), "Verified KYC and activity")

        # Verify audit log
        logs = list(self.mock_storage["audit_logs"].values())
        approve_logs = [l for l in logs if l.get("action") == "WITHDRAWAL_APPROVE" and l.get("entity_id") == "PAY-PENDING-01"]
        self.assertTrue(len(approve_logs) >= 1)

    def test_12_withdrawal_approve_duplicate_rejected(self) -> None:
        """POST /api/admin/withdrawals/{payout_code}/approve rejects duplicate approval on already approved payout."""
        # PAY-APPROVED-01 is already APPROVED
        status, _, body = self._dispatch("POST", "/api/admin/withdrawals/PAY-APPROVED-01/approve", token=self.super_token)
        self.assertEqual(status, 400)
        self.assertFalse(body.get("success"))
        self.assertIn("already_approved", body.get("error"))

    # -------------------------------------------------------------------------
    # 4. Rejection & Fund Refund Tests
    # -------------------------------------------------------------------------

    def test_13_withdrawal_reject_success_releases_balance(self) -> None:
        """POST /api/admin/withdrawals/{payout_code}/reject marks REJECTED, refunds vault funds, and logs PAYOUT_RELEASE."""
        # Initial user balance: available=50,000, reserved=10,000
        user_bal = self.mock_storage["balances"]["1001"]
        self.assertEqual(user_bal["reserved_paisa"], 10000)
        self.assertEqual(user_bal["available_paisa"], 50000)

        payload = {"review_note": "Suspicious account number"}
        status, _, body = self._dispatch("POST", "/api/admin/withdrawals/PAY-PENDING-01/reject", token=self.super_token, body=payload)
        self.assertEqual(status, 200)
        self.assertTrue(body.get("success"))

        # Verify status is REJECTED
        p = self.repo.get_payout_by_code("PAY-PENDING-01")
        self.assertEqual(p.get("status"), "REJECTED")

        # Verify funds refunded: reserved decreased by 10,000, available increased by 10,000
        self.assertEqual(user_bal["reserved_paisa"], 0)
        self.assertEqual(user_bal["available_paisa"], 60000)

        # Verify PAYOUT_RELEASE ledger transaction created
        txs = list(self.mock_storage["ledger_transactions"].values())
        rel_txs = [t for t in txs if t.get("entry_type") == "PAYOUT_RELEASE" and t.get("related_payout_id") == "PAY-PENDING-01"]
        self.assertEqual(len(rel_txs), 1)
        self.assertEqual(rel_txs[0]["amount_minor"], 10000)

    def test_14_withdrawal_reject_requires_reason(self) -> None:
        """POST /api/admin/withdrawals/{payout_code}/reject strictly requires a non-empty review note."""
        status, _, body = self._dispatch("POST", "/api/admin/withdrawals/PAY-PENDING-01/reject", token=self.super_token, body={"review_note": ""})
        self.assertEqual(status, 400)
        self.assertFalse(body.get("success"))
        self.assertEqual(body.get("error"), "missing_rejection_reason")

    def test_15_withdrawal_reject_approved_payout_releases_balance(self) -> None:
        """POST /api/admin/withdrawals/{payout_code}/reject allows rejecting an already APPROVED payout and releases reserved funds."""
        # User 1003 has PAY-APPROVED-01 (amount_minor=20,000). Set reserved_paisa=20,000
        self.mock_storage["balances"]["1003"]["reserved_paisa"] = 20000
        self.mock_storage["balances"]["1003"]["available_paisa"] = 50000

        payload = {"review_note": "User requested cancellation prior to MFS transfer"}
        status, _, body = self._dispatch("POST", "/api/admin/withdrawals/PAY-APPROVED-01/reject", token=self.super_token, body=payload)
        self.assertEqual(status, 200)
        self.assertTrue(body.get("success"))

        # Verify status became REJECTED
        p = self.repo.get_payout_by_code("PAY-APPROVED-01")
        self.assertEqual(p.get("status"), "REJECTED")

        # Verify reserved funds refunded
        bal = self.mock_storage["balances"]["1003"]
        self.assertEqual(bal["reserved_paisa"], 0)
        self.assertEqual(bal["available_paisa"], 70000)

    # -------------------------------------------------------------------------
    # 5. Mark-Paid Disbursal & Double-Entry Ledger Tests
    # -------------------------------------------------------------------------

    def test_16_withdrawal_mark_paid_success(self) -> None:
        """POST /api/admin/withdrawals/{payout_code}/mark-paid completes disbursement with reference and updates ledger."""
        # User 1003 has PAY-APPROVED-01 (amount=20,000). Set reserved_paisa=20,000
        self.mock_storage["balances"]["1003"]["reserved_paisa"] = 20000
        self.mock_storage["balances"]["1003"]["lifetime_paid_paisa"] = 0

        payload = {
            "payment_reference": "MFS-TRX-88221199",
            "review_note": "Disbursed via Islami Bank agent",
        }
        status, _, body = self._dispatch("POST", "/api/admin/withdrawals/PAY-APPROVED-01/mark-paid", token=self.super_token, body=payload)
        self.assertEqual(status, 200)
        self.assertTrue(body.get("success"))

        # Verify payout status is PAID
        p = self.repo.get_payout_by_code("PAY-APPROVED-01")
        self.assertEqual(p.get("status"), "PAID")
        self.assertEqual(p.get("payment_reference"), "MFS-TRX-88221199")

        # Verify balance: reserved decreased, lifetime_paid increased
        bal = self.mock_storage["balances"]["1003"]
        self.assertEqual(bal["reserved_paisa"], 0)
        self.assertEqual(bal["lifetime_paid_paisa"], 20000)

        # Verify ledger record created
        txs = list(self.mock_storage["ledger_transactions"].values())
        paid_txs = [t for t in txs if t.get("entry_type") == "PAYOUT_COMPLETED" and t.get("related_payout_id") == "PAY-APPROVED-01"]
        self.assertEqual(len(paid_txs), 1)
        self.assertEqual(paid_txs[0]["amount_minor"], 20000)

    def test_17_withdrawal_mark_paid_missing_reference_rejected(self) -> None:
        """POST /api/admin/withdrawals/{payout_code}/mark-paid strictly requires a payment reference."""
        payload = {"payment_reference": "", "review_note": "Paid cash"}
        status, _, body = self._dispatch("POST", "/api/admin/withdrawals/PAY-APPROVED-01/mark-paid", token=self.super_token, body=payload)
        self.assertEqual(status, 400)
        self.assertFalse(body.get("success"))
        self.assertEqual(body.get("error"), "missing_payment_reference")

    def test_18_withdrawal_mark_paid_duplicate_rejected(self) -> None:
        """POST /api/admin/withdrawals/{payout_code}/mark-paid rejects re-marking already completed payout."""
        # PAY-PAID-01 is already PAID
        payload = {"payment_reference": "RETRY-TRX"}
        status, _, body = self._dispatch("POST", "/api/admin/withdrawals/PAY-PAID-01/mark-paid", token=self.super_token, body=payload)
        self.assertEqual(status, 400)
        self.assertFalse(body.get("success"))
        self.assertEqual(body.get("error"), "already_paid")

    # -------------------------------------------------------------------------
    # 6. RBAC & Security Tests
    # -------------------------------------------------------------------------

    def test_19_rbac_unauthenticated_returns_401(self) -> None:
        """Requests without Authorization token return HTTP 401 across all withdrawal endpoints."""
        status_list, _, _ = self._dispatch("GET", "/api/admin/withdrawals")
        self.assertEqual(status_list, 401)

        status_get, _, _ = self._dispatch("GET", "/api/admin/withdrawals/PAY-PENDING-01")
        self.assertEqual(status_get, 401)

        status_app, _, _ = self._dispatch("POST", "/api/admin/withdrawals/PAY-PENDING-01/approve")
        self.assertEqual(status_app, 401)

        status_rej, _, _ = self._dispatch("POST", "/api/admin/withdrawals/PAY-PENDING-01/reject")
        self.assertEqual(status_rej, 401)

        status_paid, _, _ = self._dispatch("POST", "/api/admin/withdrawals/PAY-PENDING-01/mark-paid")
        self.assertEqual(status_paid, 401)

    def test_20_rbac_role_without_withdrawals_read_returns_403(self) -> None:
        """Admins with restricted role lacking withdrawals:read return HTTP 403 on GET endpoints."""
        status_list, _, body_list = self._dispatch("GET", "/api/admin/withdrawals", token=self.restricted_token)
        self.assertEqual(status_list, 403)
        self.assertEqual(body_list.get("error"), "permission_denied")

        status_get, _, body_get = self._dispatch("GET", "/api/admin/withdrawals/PAY-PENDING-01", token=self.restricted_token)
        self.assertEqual(status_get, 403)
        self.assertEqual(body_get.get("error"), "permission_denied")

    def test_21_rbac_role_without_withdrawals_write_returns_403(self) -> None:
        """Support and Auditor roles (which have read-only access) cannot execute approve, reject, or mark-paid."""
        # Support Agent has withdrawals:read, but lacks withdrawals:write
        status_app, _, body_app = self._dispatch("POST", "/api/admin/withdrawals/PAY-PENDING-01/approve", token=self.support_token)
        self.assertEqual(status_app, 403)
        self.assertEqual(body_app.get("error"), "permission_denied")

        status_rej, _, body_rej = self._dispatch("POST", "/api/admin/withdrawals/PAY-PENDING-01/reject", token=self.support_token, body={"review_note": "Test note"})
        self.assertEqual(status_rej, 403)
        self.assertEqual(body_rej.get("error"), "permission_denied")

        status_paid, _, body_paid = self._dispatch("POST", "/api/admin/withdrawals/PAY-APPROVED-01/mark-paid", token=self.support_token, body={"payment_reference": "TRX123"})
        self.assertEqual(status_paid, 403)
        self.assertEqual(body_paid.get("error"), "permission_denied")

    def test_22_reveal_account_super_admin_only(self) -> None:
        """POST /api/admin/withdrawals/{payout_code}/reveal-account allows Super Admin and strictly rejects Support Agent."""
        # Super Admin succeeds
        status_super, _, body_super = self._dispatch("POST", "/api/admin/withdrawals/PAY-PENDING-01/reveal-account", token=self.super_token)
        self.assertEqual(status_super, 200)
        self.assertTrue(body_super.get("success"))
        self.assertEqual(body_super.get("account_number"), "01811223344")

        # Support Agent rejected with 403
        status_supp, _, body_supp = self._dispatch("POST", "/api/admin/withdrawals/PAY-PENDING-01/reveal-account", token=self.support_token)
        self.assertEqual(status_supp, 403)
        self.assertEqual(body_supp.get("error"), "super_admin_required")

    # -------------------------------------------------------------------------
    # 7. Financial Invariants & Firestore Resilience Tests
    # -------------------------------------------------------------------------

    def test_23_integer_paisa_financial_invariants(self) -> None:
        """Financial operations strictly preserve integer paisa without floating point drift."""
        payout = self.repo.get_payout_by_code("PAY-PENDING-01")
        self.assertIsInstance(payout["amount_minor"], int)
        self.assertEqual(payout["amount_minor"], 10000)

        # Approve and check
        self._dispatch("POST", "/api/admin/withdrawals/PAY-PENDING-01/approve", token=self.super_token)
        payout_after = self.repo.get_payout_by_code("PAY-PENDING-01")
        self.assertIsInstance(payout_after["amount_minor"], int)
        self.assertEqual(payout_after["amount_minor"], 10000)

    def test_24_destination_account_masking_in_list_and_detail(self) -> None:
        """Destination numbers are masked in standard responses to prevent unauthorized PII leakage."""
        _, _, body_list = self._dispatch("GET", "/api/admin/withdrawals", token=self.super_token)
        for w in body_list.get("withdrawals", []):
            self.assertNotIn("01811223344", w.get("account_number_masked", ""))
            self.assertNotIn("01722334455", w.get("account_number_masked", ""))

        _, _, body_detail = self._dispatch("GET", "/api/admin/withdrawals/PAY-PENDING-01", token=self.super_token)
        w = body_detail.get("withdrawal", {})
        self.assertNotIn("01811223344", w.get("account_number_masked", ""))

    def test_25_firestore_in_memory_resilience_no_composite_index(self) -> None:
        """Filtering withdrawals by any status operates in memory and does not crash without a composite index."""
        # Query every status filter variant
        for st in ("ALL", "REQUESTED", "UNDER_REVIEW", "APPROVED", "PAID", "REJECTED", "PENDING"):
            docs, total = self.repo.list_withdrawals_paginated(status=st)
            self.assertIsInstance(docs, list)
            self.assertIsInstance(total, int)


if __name__ == "__main__":
    unittest.main()
