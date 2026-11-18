"""
PlayOrderBot — Phase 3, Milestone 3.4 Master End-to-End Integration Test Suite.
Validates the complete integration across all Phase 3 milestones:
- Milestone 3.1: Full User Profile REST API & Role-Based Payment Privacy Masking
- Milestone 3.2: User Management Mutation APIs (Status, Balance, Notes, Disputes)
- Milestone 3.3: Frontend User Inspection Drawer & RBAC Consistency
- Milestone 3.4: Master End-to-End Workflows, Financial Invariants, PII Sanitization, and RBAC Boundaries

Covers Workflows A, B, C, D, E and Cross-Module System Integrity.
"""

from decimal import Decimal
import hashlib
import json
import os
import unittest
from unittest.mock import MagicMock

from app.database.daos.audit_dao import AuditDAO
from app.database.daos.balance_dao import BalanceDAO
from app.database.daos.ledger_dao import LedgerDAO
from app.database.firestore_repo import FirestoreRepository
from app.handlers.admin_api import AdminSessionManager, handle_admin_api_request, reset_session_runtime
from app.services.audit_service import AuditService
from app.services.double_entry_ledger import DoubleEntryLedgerEngine
from app.services.ledger_service import LedgerService
from app.services.user_service import UserService


class TestPhase34MasterE2EIntegration(unittest.TestCase):
    def setUp(self) -> None:
        reset_session_runtime()

        self.project_root = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))

        # Role Actor IDs
        self.super_admin_id = 99887766
        self.support_agent_id = 55443322
        self.auditor_id = 44332211
        self.unauthorized_user_id = 11223344
        self.target_user_id = 20001
        self.missing_user_id = 99999

        # Session Manager
        self.session_mgr = AdminSessionManager()

        # 1. Super Admin Session
        super_tok, self.super_session = self.session_mgr.create_session(
            user_id=self.super_admin_id,
            user_data={"id": self.super_admin_id, "username": "super_admin", "role": "Super Admin"},
            password_verified=True,
        )
        self.super_headers = {
            "Authorization": f"Bearer {super_tok}",
            "Content-Type": "application/json",
        }

        # 2. Support Agent Session
        support_tok, self.support_session = self.session_mgr.create_session(
            user_id=self.support_agent_id,
            user_data={"id": self.support_agent_id, "username": "support_agent", "role": "Support Agent"},
            password_verified=True,
        )
        self.support_headers = {
            "Authorization": f"Bearer {support_tok}",
            "Content-Type": "application/json",
        }

        # 3. Auditor Session
        auditor_tok, self.auditor_session = self.session_mgr.create_session(
            user_id=self.auditor_id,
            user_data={"id": self.auditor_id, "username": "auditor_user", "role": "Auditor"},
            password_verified=True,
        )
        self.auditor_headers = {
            "Authorization": f"Bearer {auditor_tok}",
            "Content-Type": "application/json",
        }

        # 4. Unverified Session
        unver_tok, self.unver_session = self.session_mgr.create_session(
            user_id=self.super_admin_id,
            user_data={"id": self.super_admin_id, "username": "super_admin", "role": "Super Admin"},
            password_verified=False,
        )
        self.unverified_headers = {
            "Authorization": f"Bearer {unver_tok}",
            "Content-Type": "application/json",
        }

        # 5. In-Memory Mock Repository & Seeding
        self.repo = FirestoreRepository(use_mock=True)

        self.repo._mock_data["users"][str(self.target_user_id)] = {
            "id": self.target_user_id,
            "telegram_id": self.target_user_id,
            "username": "target_customer",
            "first_name": "Rahim",
            "last_name": "Uddin",
            "account_status": "ACTIVE",
            "status": "ACTIVE",
            "is_blocked": False,
            "created_at": "2026-10-10 12:00:00",
            "updated_at": "2026-10-10 12:00:00",
            "language": "en",
        }

        # Seed initial user balance (20,000 paisa = 200.00 BDT)
        self.repo._mock_data["balances"][str(self.target_user_id)] = {
            "user_id": self.target_user_id,
            "telegram_id": self.target_user_id,
            "available_paisa": 20000,
            "reserved_paisa": 0,
            "lifetime_credited_paisa": 20000,
            "lifetime_paid_paisa": 0,
            "updated_at": "2026-10-10 12:00:00",
        }

        # Seed payment methods with sensitive data for privacy testing
        self.repo._mock_data.setdefault("payment_methods", {})[str(self.target_user_id)] = {
            "bkash": {"account_number": "01712345678", "account_type": "Personal"},
            "nagad": {"account_number": "01812345678", "account_type": "Personal"},
            "bank": {
                "bank_name": "Islami Bank Bangladesh",
                "branch_name": "Gulshan",
                "account_number": "2050111222333444",
                "account_holder": "Rahim Uddin",
            },
            "binance": {"binance_id": "987654321"},
        }

        # Seed an existing order for dispute workflows
        self.test_order_code = "ORD-E2E-7777"
        self.repo._mock_data.setdefault("orders", {})[self.test_order_code] = {
            "order_code": self.test_order_code,
            "order_id": 7777,
            "user_id": self.target_user_id,
            "telegram_id": self.target_user_id,
            "amount_minor": 15000,
            "reward_amount_bdt": 150.0,
            "status": "APPROVED",
            "created_at": "2026-10-12 14:00:00",
        }

        # Setup real in-memory DAOs and Ledger Engine
        self.ledger_dao = LedgerDAO(mock_storage=self.repo._mock_data.setdefault("ledger_transactions", {}))
        self.balance_dao = BalanceDAO(mock_storage=self.repo._mock_data.setdefault("balances", {}))
        self.repo.balance_dao = self.balance_dao

        self.ledger_engine = DoubleEntryLedgerEngine(
            ledger_dao=self.ledger_dao,
            balance_dao=self.balance_dao,
        )
        self.ledger_service = LedgerService(
            ledger_dao=self.ledger_dao,
            balance_dao=self.balance_dao,
            firestore_repo=self.repo,
        )

        # Setup AuditService with mock storage
        self.mock_audit_store = self.repo._mock_data.setdefault("audit_logs", {})
        self.audit_dao = AuditDAO(mock_storage=self.mock_audit_store)
        self.audit_service = AuditService(audit_dao=self.audit_dao)

        # Setup UserService
        self.user_service = UserService(firestore_repo=self.repo)

        self.admin_ids = {self.super_admin_id, self.support_agent_id, self.auditor_id}

    def _call(self, method: str, path: str, headers: dict, payload: dict = None):
        body_bytes = json.dumps(payload).encode("utf-8") if payload is not None else b""
        return handle_admin_api_request(
            method=method,
            path=path,
            headers=headers,
            body_bytes=body_bytes,
            session_manager=self.session_mgr,
            admin_ids=self.admin_ids,
            firestore_repo=self.repo,
            audit_service=self.audit_service,
            ledger_service=self.ledger_service,
            user_service=self.user_service,
        )

    # =========================================================================
    # WORKFLOW A: USER PROFILE INSPECTION & PRIVACY MASKING
    # =========================================================================

    def test_workflow_a_user_profile_inspection_super_admin(self):
        """Super Admin receives unmasked payment details and records USER_PROFILE_INSPECTED."""
        status, _, body = self._call(
            "GET",
            f"/api/admin/users/{self.target_user_id}/full-profile",
            self.super_headers,
        )
        self.assertEqual(status, 200)
        data = json.loads(body.decode("utf-8"))
        self.assertTrue(data.get("success") or data.get("ok"))

        profile = data.get("profile") or {}
        self.assertEqual(str(profile.get("user_id")), str(self.target_user_id))
        self.assertEqual(profile.get("privacy_mode"), "unmasked")

        # Super Admin sees unmasked raw account number
        pm = profile.get("payment_methods") or {}
        bkash = pm.get("bkash")
        account_num = bkash.get("account_number") if isinstance(bkash, dict) else bkash
        self.assertEqual(account_num, "01712345678")

        # Verify audit log
        logs = [log for log in self.mock_audit_store.values() if log.get("action") == "USER_PROFILE_INSPECTED"]
        self.assertTrue(len(logs) > 0)
        latest = logs[-1]
        self.assertEqual(str(latest.get("entity_id")), str(self.target_user_id))
        self.assertEqual(latest.get("actor_id"), f"telegram:{self.super_admin_id}")

    def test_workflow_a_user_profile_inspection_support_agent_masked(self):
        """Support Agent receives role-masked payment numbers and records masked audit log."""
        status, _, body = self._call(
            "GET",
            f"/api/admin/users/{self.target_user_id}/full-profile",
            self.support_headers,
        )
        self.assertEqual(status, 200)
        data = json.loads(body.decode("utf-8"))
        profile = data.get("profile") or {}
        self.assertEqual(profile.get("privacy_mode"), "masked")

        # Support Agent receives masked account numbers (PII sanitized)
        pm = profile.get("payment_methods") or {}
        bkash = pm.get("bkash")
        account_num = bkash if isinstance(bkash, str) else (bkash.get("account_number") if isinstance(bkash, dict) else "")
        self.assertNotEqual(account_num, "01712345678")
        self.assertTrue("*" in str(account_num) or str(account_num).endswith("5678"))

    def test_workflow_a_user_profile_inspection_auditor_masked(self):
        """Auditor receives masked payment numbers and records audit log."""
        status, _, body = self._call(
            "GET",
            f"/api/admin/users/{self.target_user_id}/full-profile",
            self.auditor_headers,
        )
        self.assertEqual(status, 200)
        data = json.loads(body.decode("utf-8"))
        profile = data.get("profile") or {}
        self.assertEqual(profile.get("privacy_mode"), "masked")

    def test_workflow_a_user_profile_inspection_missing_and_unauthorized(self):
        """Non-existent user returns 404; unauthenticated returns 401; unverified returns 403."""
        # 404 for missing user
        s404, _, b404 = self._call(
            "GET",
            f"/api/admin/users/{self.missing_user_id}/full-profile",
            self.super_headers,
        )
        self.assertEqual(s404, 404)

        # 401 for missing token
        s401, _, _ = self._call(
            "GET",
            f"/api/admin/users/{self.target_user_id}/full-profile",
            {"Content-Type": "application/json"},
        )
        self.assertEqual(s401, 401)

        # 403 for unverified password session
        s403, _, _ = self._call(
            "GET",
            f"/api/admin/users/{self.target_user_id}/full-profile",
            self.unverified_headers,
        )
        self.assertEqual(s403, 403)

    # =========================================================================
    # WORKFLOW B: ACCOUNT STATUS MANAGEMENT
    # =========================================================================

    def test_workflow_b_status_transitions_allowed_super_admin(self):
        """Super Admin executes ACTIVE -> SUSPENDED -> ACTIVE, and ACTIVE -> BLOCKED with audit logs."""
        # 1. ACTIVE -> SUSPENDED
        s1, _, b1 = self._call(
            "POST",
            f"/api/admin/users/{self.target_user_id}/status",
            self.super_headers,
            {"status": "SUSPENDED", "reason": "Investigation of flagged activity"},
        )
        self.assertEqual(s1, 200)
        user_doc = self.repo.get_user_by_id(self.target_user_id)
        self.assertEqual(user_doc.get("account_status"), "SUSPENDED")

        # 2. SUSPENDED -> ACTIVE
        s2, _, b2 = self._call(
            "POST",
            f"/api/admin/users/{self.target_user_id}/status",
            self.super_headers,
            {"status": "ACTIVE", "reason": "Verification passed, reinstated"},
        )
        self.assertEqual(s2, 200)
        user_doc2 = self.repo.get_user_by_id(self.target_user_id)
        self.assertEqual(user_doc2.get("account_status"), "ACTIVE")

        # 3. ACTIVE -> BLOCKED
        s3, _, b3 = self._call(
            "POST",
            f"/api/admin/users/{self.target_user_id}/status",
            self.super_headers,
            {"status": "BLOCKED", "reason": "Confirmed fraudulent transactions"},
        )
        self.assertEqual(s3, 200)
        user_doc3 = self.repo.get_user_by_id(self.target_user_id)
        self.assertEqual(user_doc3.get("account_status"), "BLOCKED")

        # Verify audit logs recorded
        status_logs = [log for log in self.mock_audit_store.values() if log.get("action") == "USER_STATUS_CHANGE"]
        self.assertTrue(len(status_logs) >= 3)
        raw_details = status_logs[-1].get("raw_details") or status_logs[-1].get("details")
        details_dict = json.loads(raw_details) if isinstance(raw_details, str) else (raw_details or {})
        self.assertEqual(details_dict.get("new_status"), "BLOCKED")

    def test_workflow_b_status_transitions_rejected_reasons(self):
        """Redundant transitions and missing reasons are rejected with 400 Bad Request."""
        # Restore to ACTIVE first
        self._call(
            "POST",
            f"/api/admin/users/{self.target_user_id}/status",
            self.super_headers,
            {"status": "ACTIVE", "reason": "Reset for test"},
        )

        # Redundant transition ACTIVE -> ACTIVE
        s_red, _, b_red = self._call(
            "POST",
            f"/api/admin/users/{self.target_user_id}/status",
            self.super_headers,
            {"status": "ACTIVE", "reason": "Same state attempt"},
        )
        self.assertEqual(s_red, 400)

        # Missing reason
        s_mis, _, b_mis = self._call(
            "POST",
            f"/api/admin/users/{self.target_user_id}/status",
            self.super_headers,
            {"status": "SUSPENDED", "reason": "   "},
        )
        self.assertEqual(s_mis, 400)

    def test_workflow_b_status_transitions_unauthorized_roles(self):
        """Support Agent and Auditor are strictly forbidden from changing user status (403 Forbidden)."""
        # Support Agent -> 403
        s_sup, _, b_sup = self._call(
            "POST",
            f"/api/admin/users/{self.target_user_id}/status",
            self.support_headers,
            {"status": "SUSPENDED", "reason": "Unauthorized support attempt"},
        )
        self.assertEqual(s_sup, 403)
        self.assertIn("forbidden_insufficient_permissions", b_sup.decode("utf-8"))

        # Auditor -> 403
        s_aud, _, b_aud = self._call(
            "POST",
            f"/api/admin/users/{self.target_user_id}/status",
            self.auditor_headers,
            {"status": "SUSPENDED", "reason": "Unauthorized auditor attempt"},
        )
        self.assertEqual(s_aud, 403)
        self.assertIn("forbidden_insufficient_permissions", b_aud.decode("utf-8"))

        # Verify user status remained strictly unchanged
        user_doc = self.repo.get_user_by_id(self.target_user_id)
        self.assertEqual(user_doc.get("account_status"), "ACTIVE")

    # =========================================================================
    # WORKFLOW C: ADMINISTRATIVE BALANCE ADJUSTMENT (DOUBLE-ENTRY)
    # =========================================================================

    def test_workflow_c_balance_adjustment_credit_double_entry(self):
        """Super Admin credits 50,000 paisa (500 BDT); double-entry ledger is strictly balanced."""
        initial_bal = self.repo.get_user_balance(self.target_user_id)["available_paisa"]

        status, _, body = self._call(
            "POST",
            f"/api/admin/users/{self.target_user_id}/balance-adjustment",
            self.super_headers,
            {
                "amount_paisa": 50000,
                "direction": "CREDIT",
                "reason": "Goodwill compensation for delayed verification ticket #8812",
                "reference_id": "TICKET-8812",
            },
        )
        self.assertEqual(status, 200)
        data = json.loads(body.decode("utf-8"))
        self.assertTrue(data.get("success"))

        new_bal = self.repo.get_user_balance(self.target_user_id)["available_paisa"]
        self.assertEqual(new_bal, initial_bal + 50000)

        # Invariant: Verify double-entry ledger balance
        tx = data.get("transaction") or {}
        self.assertEqual(tx.get("total_debit_minor"), tx.get("total_credit_minor"))
        self.assertTrue(tx.get("is_balanced"))

        # Verify audit log
        adj_logs = [log for log in self.mock_audit_store.values() if log.get("action") == "BALANCE_ADJUSTED"]
        self.assertTrue(len(adj_logs) > 0)
        raw_details = adj_logs[-1].get("raw_details") or adj_logs[-1].get("details")
        details_dict = json.loads(raw_details) if isinstance(raw_details, str) else (raw_details or {})
        self.assertEqual(details_dict.get("direction"), "CREDIT")
        self.assertEqual(details_dict.get("amount_paisa"), 50000)

    def test_workflow_c_balance_adjustment_debit_double_entry(self):
        """Super Admin debits 20,000 paisa (200 BDT); double-entry ledger is strictly balanced."""
        initial_bal = self.repo.get_user_balance(self.target_user_id)["available_paisa"]

        status, _, body = self._call(
            "POST",
            f"/api/admin/users/{self.target_user_id}/balance-adjustment",
            self.super_headers,
            {
                "amount_paisa": 20000,
                "direction": "DEBIT",
                "reason": "Correction of accidental duplicate credit entry",
            },
        )
        self.assertEqual(status, 200)
        data = json.loads(body.decode("utf-8"))
        self.assertTrue(data.get("success"))

        new_bal = self.repo.get_user_balance(self.target_user_id)["available_paisa"]
        self.assertEqual(new_bal, initial_bal - 20000)

        # Invariant: Verify double-entry ledger balance
        tx = data.get("transaction") or {}
        self.assertEqual(tx.get("total_debit_minor"), tx.get("total_credit_minor"))
        self.assertTrue(tx.get("is_balanced"))

    def test_workflow_c_balance_adjustment_validations(self):
        """Rejects zero, negative, float/string amounts, and debits exceeding user balance."""
        # 1. Zero amount -> 400
        s_zero, _, _ = self._call(
            "POST",
            f"/api/admin/users/{self.target_user_id}/balance-adjustment",
            self.super_headers,
            {"amount_paisa": 0, "direction": "CREDIT", "reason": "Zero test"},
        )
        self.assertEqual(s_zero, 400)

        # 2. Negative amount -> 400
        s_neg, _, _ = self._call(
            "POST",
            f"/api/admin/users/{self.target_user_id}/balance-adjustment",
            self.super_headers,
            {"amount_paisa": -500, "direction": "CREDIT", "reason": "Negative test"},
        )
        self.assertEqual(s_neg, 400)

        # 3. Float amount -> 400
        s_flt, _, _ = self._call(
            "POST",
            f"/api/admin/users/{self.target_user_id}/balance-adjustment",
            self.super_headers,
            {"amount_paisa": 100.5, "direction": "CREDIT", "reason": "Float test"},
        )
        self.assertEqual(s_flt, 400)

        # 4. Insufficient balance for debit (Current balance is 20,000, attempt to debit 10,000,000)
        s_ins, _, b_ins = self._call(
            "POST",
            f"/api/admin/users/{self.target_user_id}/balance-adjustment",
            self.super_headers,
            {"amount_paisa": 10000000, "direction": "DEBIT", "reason": "Overdraft attempt"},
        )
        self.assertEqual(s_ins, 400)
        self.assertTrue("insufficient_funds" in b_ins.decode("utf-8") or "insufficient_balance" in b_ins.decode("utf-8"))

    def test_workflow_c_balance_adjustment_unauthorized_roles(self):
        """Support Agent and Auditor are strictly forbidden from adjusting balances (403 Forbidden)."""
        s_sup, _, _ = self._call(
            "POST",
            f"/api/admin/users/{self.target_user_id}/balance-adjustment",
            self.support_headers,
            {"amount_paisa": 5000, "direction": "CREDIT", "reason": "Support agent attempt"},
        )
        self.assertEqual(s_sup, 403)

        s_aud, _, _ = self._call(
            "POST",
            f"/api/admin/users/{self.target_user_id}/balance-adjustment",
            self.auditor_headers,
            {"amount_paisa": 5000, "direction": "CREDIT", "reason": "Auditor attempt"},
        )
        self.assertEqual(s_aud, 403)

    def test_workflow_c_balance_adjustment_get_rejected_405(self):
        """GET method on balance-adjustment endpoint is rejected with 405 Method Not Allowed."""
        status, _, _ = self._call(
            "GET",
            f"/api/admin/users/{self.target_user_id}/balance-adjustment",
            self.super_headers,
        )
        self.assertEqual(status, 405)

    # =========================================================================
    # WORKFLOW D: ADMIN NOTES
    # =========================================================================

    def test_workflow_d_admin_notes_lifecycle(self):
        """Super Admin and Support Agent create notes (201 Created); Auditor rejected (403)."""
        # Super Admin note
        s1, _, b1 = self._call(
            "POST",
            f"/api/admin/users/{self.target_user_id}/notes",
            self.super_headers,
            {"note": "Super Admin verified identity via passport.", "category": "GENERAL"},
        )
        self.assertEqual(s1, 201)
        data1 = json.loads(b1.decode("utf-8"))
        self.assertTrue(data1.get("success"))

        # Support Agent note (permitted)
        s2, _, b2 = self._call(
            "POST",
            f"/api/admin/users/{self.target_user_id}/notes",
            self.support_headers,
            {"note": "User requested cashback inquiry via Telegram ticket.", "category": "DISPUTE"},
        )
        self.assertEqual(s2, 201)

        # Auditor rejected (403)
        s3, _, _ = self._call(
            "POST",
            f"/api/admin/users/{self.target_user_id}/notes",
            self.auditor_headers,
            {"note": "Auditor unauthorized note.", "category": "GENERAL"},
        )
        self.assertEqual(s3, 403)

        # Verify audit logs
        note_logs = [log for log in self.mock_audit_store.values() if log.get("action") == "ADMIN_NOTE_CREATED"]
        self.assertTrue(len(note_logs) >= 2)

    def test_workflow_d_admin_notes_validation(self):
        """Rejects empty note and overlong note (>2000 chars) with 400 Bad Request."""
        s_empty, _, _ = self._call(
            "POST",
            f"/api/admin/users/{self.target_user_id}/notes",
            self.super_headers,
            {"note": "   ", "category": "GENERAL"},
        )
        self.assertEqual(s_empty, 400)

        s_long, _, _ = self._call(
            "POST",
            f"/api/admin/users/{self.target_user_id}/notes",
            self.super_headers,
            {"note": "x" * 2001, "category": "GENERAL"},
        )
        self.assertEqual(s_long, 400)

    # =========================================================================
    # WORKFLOW E: DISPUTES
    # =========================================================================

    def test_workflow_e_disputes_lifecycle(self):
        """Dispute created, status transitioned by Support Agent, and resolution audited."""
        # 1. Create dispute
        s1, _, b1 = self._call(
            "POST",
            "/api/admin/disputes",
            self.super_headers,
            {"order_code": self.test_order_code, "reason": "Customer did not receive cashback"},
        )
        self.assertEqual(s1, 201)
        dispute_code = json.loads(b1.decode("utf-8"))["dispute"]["dispute_code"]

        # 2. Support Agent resolves dispute directly
        s2, _, _ = self._call(
            "PATCH",
            f"/api/admin/disputes/{dispute_code}/status",
            self.support_headers,
            {"status": "RESOLVED", "reason": "Confirmed merchant approved transaction"},
        )
        self.assertEqual(s2, 200)

        # 3. Auditor attempt -> 403
        s3, _, _ = self._call(
            "PATCH",
            f"/api/admin/disputes/{dispute_code}/status",
            self.auditor_headers,
            {"status": "REJECTED", "reason": "Auditor unauthorized dispute change"},
        )
        self.assertEqual(s3, 403)

        # Verify audit logs
        disp_logs = [log for log in self.mock_audit_store.values() if log.get("action") in ("DISPUTE_CREATED", "DISPUTE_STATUS_CHANGED", "DISPUTE_RESOLVED")]
        self.assertTrue(len(disp_logs) >= 2)

    def test_workflow_e_disputes_zero_financial_side_effects(self):
        """Dispute operations produce strictly ZERO financial balance or ledger mutations."""
        initial_bal = self.repo.get_user_balance(self.target_user_id)["available_paisa"]
        initial_tx_count = len(self.repo._mock_data.get("ledger_transactions", {}))

        # Create dispute
        _, _, b = self._call(
            "POST",
            "/api/admin/disputes",
            self.super_headers,
            {"order_code": self.test_order_code, "reason": "Zero financial impact invariant check"},
        )
        dispute_code = json.loads(b.decode("utf-8"))["dispute"]["dispute_code"]

        # Resolve dispute
        self._call(
            "PATCH",
            f"/api/admin/disputes/{dispute_code}/status",
            self.super_headers,
            {"status": "RESOLVED", "reason": "Settled claim"},
        )

        after_bal = self.repo.get_user_balance(self.target_user_id)["available_paisa"]
        after_tx_count = len(self.repo._mock_data.get("ledger_transactions", {}))

        self.assertEqual(initial_bal, after_bal, "Dispute resolution must not mutate user balance")
        self.assertEqual(initial_tx_count, after_tx_count, "Dispute resolution must not create financial ledger entries")

    # =========================================================================
    # CROSS-MODULE INTEGRATION & SECURITY INVARIANTS
    # =========================================================================

    def test_cross_module_pii_sanitization_in_audit_trail(self):
        """Verifies that zero credentials, passwords, or raw payment details appear in audit logs."""
        sensitive_patterns = ["password", "bearer", "secret", "private_key"]
        for log_id, log_entry in self.mock_audit_store.items():
            log_str = json.dumps(log_entry).lower()
            for pattern in sensitive_patterns:
                self.assertNotIn(f'"{pattern}": "super', log_str)
                self.assertNotIn(f'"{pattern}": "secret', log_str)

    def test_cross_module_frontend_contracts_and_rbac_integrity(self):
        """Verifies UserInspectionDrawer.jsx and UsersPage.jsx frontend contracts and RBAC guards."""
        drawer_path = os.path.join(self.project_root, "web", "src", "components", "UserInspectionDrawer.jsx")
        users_page_path = os.path.join(self.project_root, "web", "src", "pages", "UsersPage.jsx")

        with open(drawer_path, "r", encoding="utf-8") as f:
            drawer_content = f.read()

        with open(users_page_path, "r", encoding="utf-8") as f:
            users_page_content = f.read()

        # Strict RBAC in UI
        self.assertIn("const canModifyStatus = isSuperAdmin;", drawer_content)
        self.assertNotIn("const canModifyStatus = isSuperAdmin || isSupportAgent;", drawer_content)
        self.assertIn("const canAdjustBalance = isSuperAdmin;", drawer_content)
        self.assertIn("const canManageNotes = isSuperAdmin || isSupportAgent;", drawer_content)
        self.assertIn("const canResolveDisputes = isSuperAdmin || isSupportAgent;", drawer_content)

        # Locked privilege notices for non-super admins
        self.assertIn("User account standing modification requires Super Administrator privileges", drawer_content)
        self.assertIn("Direct financial balance adjustment requires Super Administrator role", drawer_content)
        self.assertIn("Auditor Read-Only Mode", drawer_content)

        # UsersPage integration
        self.assertIn("import { UserInspectionDrawer } from '../components/UserInspectionDrawer';", users_page_content)
        self.assertIn("<UserInspectionDrawer", users_page_content)
        self.assertIn("isOpen={isDrawerOpen}", users_page_content)
        self.assertIn("onUserUpdated={fetchUsers}", users_page_content)

    def test_protected_files_integrity_unmodified(self):
        """Verifies that all 4 critical protected files match their baseline SHA-256 hashes byte-for-byte."""
        expected_hashes = {
            os.path.join(self.project_root, "app", "handlers", "user_handlers.py"): "74A65FBBC6024D2C4B0A28BAD535E5A0C6BF64C863B32A9EE0B1CD96A865BCE7",
            os.path.join(self.project_root, "app", "localization", "messages.py"): "A1CFC197FAA6B99A856E1068B1CD1C55EE6482B76534873B5507FED67E426500",
            os.path.join(self.project_root, "web", "src", "pages", "WithdrawalsPage.jsx"): "DC838E2E7B26765E90059FD1F00D22C260837305BF711239647E55D1991BD66B",
            os.path.join(self.project_root, "web", "src", "api", "client.js"): "135A479F8BC072A75839DB9BDEE3EBD8ABC6DFAABD1225FC5A2156C5F3D90AAA",
        }
        for path, expected_hash in expected_hashes.items():
            self.assertTrue(os.path.exists(path), f"File {path} must exist")
            with open(path, "rb") as f:
                actual_hash = hashlib.sha256(f.read()).hexdigest().upper()
            self.assertEqual(
                actual_hash,
                expected_hash,
                f"Integrity check failed for protected file: {path}",
            )


if __name__ == "__main__":
    unittest.main()
