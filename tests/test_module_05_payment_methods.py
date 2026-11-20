"""
PlayOrderBot — Module 05: Payment Methods (Payout / Disbursement Rails) Test Suite.

Exhaustive verification of:
1. Payout rails integrity & Zero Deposit compliance (strict disbursement-only).
2. Integer paisa boundaries & processing fee validation.
3. Storage Layer (PaymentMethodDAO) CRUD, seeding, live Firestore delete fix & repo aliases.
4. Domain Layer (PaymentMethodService) validation, sanitization, referential integrity guards.
5. HTTP Layer (/api/admin/payment-methods) REST contracts, query filtering, and 401/403/404 handling.
6. RBAC Matrix: Super Admin (read/write), Finance (read-only), Support/Auditor (read-only), Unauth (401).
7. Audit Trail integration for all mutation lifecycles.
"""

from __future__ import annotations

import json
import unittest
from typing import Any, Dict, List, Optional, Tuple
from unittest.mock import MagicMock

from app.database.daos.payment_method_dao import (
    DEFAULT_SYSTEM_PAYMENT_METHODS,
    PaymentMethodDAO,
)
from app.database.firestore_repo import FirestoreRepository
from app.services.payment_method_service import PaymentMethodService
from app.services.audit_service import AuditService
from app.handlers.admin_api import handle_admin_api_request, AdminSessionManager, NonceRegistry


class Module05PaymentMethodsTestCase(unittest.TestCase):
    """Exhaustive test suite for Module 05 — Payment Methods."""

    def setUp(self) -> None:
        self.mock_storage: Dict[str, Any] = {
            "system_payment_methods": {},
            "audit_logs": {},
            "users": {},
            "balances": {},
            "payouts": {},
            "withdrawals": {},
        }
        self.repo = FirestoreRepository(use_mock=True)
        self.repo._mock_data = self.mock_storage

        self.audit_service = AuditService(firestore_repo=self.repo)
        self.pm_dao = PaymentMethodDAO(client=None, mock_storage=self.mock_storage["system_payment_methods"])
        self.pm_dao.seed_initial_defaults()
        self.pm_service = PaymentMethodService(
            dao=self.pm_dao,
            audit_service=self.audit_service,
            firestore_repo=self.repo,
        )

        self.session_manager = AdminSessionManager(firestore_repo=self.repo)
        self.nonce_registry = NonceRegistry()

        # Roster of identities
        self.super_admin_id = 900001
        self.finance_id = 900002
        self.support_agent_id = 900003
        self.auditor_id = 900004
        self.all_admin_ids = {self.super_admin_id, self.finance_id, self.support_agent_id, self.auditor_id}

        # Active bearer sessions
        self.super_token = self._create_session(self.super_admin_id, "super_admin")
        self.finance_token = self._create_session(self.finance_id, "finance")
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
            payment_method_service=self.pm_service,
            audit_service=self.audit_service,
        )
        parsed_body: Dict[str, Any] = {}
        if resp_bytes:
            try:
                parsed_body = json.loads(resp_bytes.decode("utf-8"))
            except Exception:
                pass
        return status, dict(resp_headers), parsed_body

    # =========================================================================
    # 1. CORE DATA INTEGRITY & ZERO DEPOSIT COMPLIANCE
    # =========================================================================

    def test_01_default_system_payment_methods_integrity(self) -> None:
        """Standard Bangladeshi payout rails must exist with valid limits and zero deposit terminology."""
        methods = DEFAULT_SYSTEM_PAYMENT_METHODS
        self.assertGreaterEqual(len(methods), 4)

        method_map = {m["id"]: m for m in methods}
        self.assertIn("bkash_personal", method_map)
        self.assertIn("nagad_personal", method_map)
        self.assertIn("cellfin_ibbl", method_map)
        self.assertIn("binance_usdt", method_map)

        for mid, m in method_map.items():
            self.assertEqual(m["status"], "active")
            self.assertIn(m["type"], ("MANUAL", "AUTOMATED"))
            self.assertIsInstance(m["min_amount_paisa"], int)
            self.assertIsInstance(m["max_amount_paisa"], int)
            self.assertGreaterEqual(m["max_amount_paisa"], m["min_amount_paisa"])
            # Strict Zero Deposit verification
            self.assertNotIn("deposit", m.get("instructions", "").lower())
            self.assertNotIn("deposit", mid.lower())

    def test_02_dao_empty_initialization(self) -> None:
        """A new, unconfigured PaymentMethodDAO must not silently seed data."""
        clean_dao = PaymentMethodDAO(mock_storage={})
        self.assertEqual(clean_dao.list_all(), [])
        self.assertIsNone(clean_dao.get("bkash_personal"))

    def test_03_dao_seed_initial_defaults(self) -> None:
        """Explicitly calling seed_initial_defaults populates rails without duplicates."""
        mock_store: Dict[str, Any] = {}
        dao = PaymentMethodDAO(mock_storage=mock_store)
        seeded = dao.seed_initial_defaults()
        self.assertGreaterEqual(len(seeded), 4)
        self.assertEqual(len(mock_store), len(seeded))

        # Idempotent second invocation does not duplicate
        seeded_again = dao.seed_initial_defaults()
        self.assertEqual(len(seeded_again), len(seeded))

    def test_04_dao_crud_operations(self) -> None:
        """DAO provides basic Get, Set, and Delete primitives."""
        self.pm_dao.set("nagad_merchant", {
            "name": "Nagad Merchant",
            "type": "AUTOMATED",
            "status": "active",
            "fee_pct": 1.5,
            "min_amount_paisa": 50000,
            "max_amount_paisa": 2500000,
        })
        got = self.pm_dao.get("nagad_merchant")
        self.assertIsNotNone(got)
        self.assertEqual(got["name"], "Nagad Merchant")
        self.assertIn("updated_at", got)

        deleted = self.pm_dao.delete("nagad_merchant")
        self.assertTrue(deleted)
        self.assertIsNone(self.pm_dao.get("nagad_merchant"))

    def test_05_dao_delete_firestore_live_fix(self) -> None:
        """PaymentMethodDAO.delete handles live Firestore document lifecycle without depending on mock store."""
        mock_client = MagicMock()
        mock_col = MagicMock()
        mock_doc = MagicMock()
        mock_doc_snap = MagicMock()

        mock_client.collection.return_value = mock_col
        mock_col.document.return_value = mock_doc
        mock_doc.get.return_value = mock_doc_snap

        dao = PaymentMethodDAO(client=mock_client, mock_storage={})

        # Case A: Document exists in Firestore -> deletes and returns True
        mock_doc_snap.exists = True
        result = dao.delete("live_doc_id")
        self.assertTrue(result)
        mock_doc.delete.assert_called_once()

        # Case B: Document does not exist in Firestore -> returns False
        mock_doc_snap.exists = False
        result_non_existent = dao.delete("missing_doc_id")
        self.assertFalse(result_non_existent)

    def test_06_dao_repository_compatibility_aliases(self) -> None:
        """DAO provides list_payment_methods, get_payment_method, set_payment_method, delete_payment_method."""
        self.assertTrue(hasattr(self.pm_dao, "list_payment_methods"))
        self.assertTrue(hasattr(self.pm_dao, "get_payment_method"))
        self.assertTrue(hasattr(self.pm_dao, "set_payment_method"))
        self.assertTrue(hasattr(self.pm_dao, "delete_payment_method"))

        all_methods = self.pm_dao.list_payment_methods(include_inactive=True)
        self.assertGreaterEqual(len(all_methods), 4)

        got = self.pm_dao.get_payment_method("bkash_personal")
        self.assertIsNotNone(got)
        self.assertEqual(got["id"], "bkash_personal")

    # =========================================================================
    # 2. DOMAIN SERVICE VALIDATIONS & LIMITS
    # =========================================================================

    def test_07_service_validation_name(self) -> None:
        """Method name must be at least 2 characters."""
        valid, err, _ = self.pm_service.validate_payload({"name": "A", "type": "MANUAL"})
        self.assertFalse(valid)
        self.assertIn("at least 2 characters", err)

    def test_08_service_validation_type(self) -> None:
        """Method type must be MANUAL or AUTOMATED."""
        valid, err, _ = self.pm_service.validate_payload({"name": "Rocket", "type": "CRYPTO_DIRECT"})
        self.assertFalse(valid)
        self.assertIn("Invalid type", err)

        valid_manual, _, cleaned = self.pm_service.validate_payload({"name": "Rocket", "type": "manual"})
        self.assertTrue(valid_manual)
        self.assertEqual(cleaned["type"], "MANUAL")

    def test_09_service_validation_status(self) -> None:
        """Status must be active, disabled, or maintenance."""
        valid, err, _ = self.pm_service.validate_payload({"name": "Rocket", "type": "MANUAL", "status": "deprecated"})
        self.assertFalse(valid)
        self.assertIn("Invalid status", err)

        for s in ("active", "disabled", "maintenance"):
            valid, _, cleaned = self.pm_service.validate_payload({"name": "Rocket", "type": "MANUAL", "status": s})
            self.assertTrue(valid)
            self.assertEqual(cleaned["status"], s)

    def test_10_service_validation_fee_pct(self) -> None:
        """Fee percentage must be between 0.0 and 100.0."""
        valid_neg, err, _ = self.pm_service.validate_payload({"name": "Rocket", "type": "MANUAL", "fee_pct": -0.5})
        self.assertFalse(valid_neg)
        self.assertIn("fee_pct", err)

        valid_over, err2, _ = self.pm_service.validate_payload({"name": "Rocket", "type": "MANUAL", "fee_pct": 100.1})
        self.assertFalse(valid_over)
        self.assertIn("fee_pct", err2)

        valid_ok, _, cleaned = self.pm_service.validate_payload({"name": "Rocket", "type": "MANUAL", "fee_pct": 2.5})
        self.assertTrue(valid_ok)
        self.assertEqual(cleaned["fee_pct"], 2.5)

    def test_11_service_validation_integer_paisa(self) -> None:
        """Limits must be integers in paisa and min <= max."""
        valid_neg, err, _ = self.pm_service.validate_payload({
            "name": "Rocket", "type": "MANUAL", "min_amount_paisa": -100,
        })
        self.assertFalse(valid_neg)
        self.assertIn("cannot be negative", err)

        valid_inverted, err2, _ = self.pm_service.validate_payload({
            "name": "Rocket", "type": "MANUAL",
            "min_amount_paisa": 500000,
            "max_amount_paisa": 100000,
        })
        self.assertFalse(valid_inverted)
        self.assertIn("cannot exceed", err2)

    def test_12_service_validation_patch_min_max_cross_check(self) -> None:
        """PATCH updating only min_amount_paisa or max_amount_paisa prevents cross-limit corruption."""
        # Setup base method: min=10000 (100 BDT), max=50000 (500 BDT)
        self.pm_service.create_method(
            method_id="limit_test",
            payload={
                "name": "Limit Test",
                "type": "MANUAL",
                "min_amount_paisa": 10000,
                "max_amount_paisa": 50000,
            },
            actor_id="admin_900001",
        )

        # Attempt PATCH max to 5000 (below existing min of 10000)
        ok, err, _ = self.pm_service.update_method(
            method_id="limit_test",
            payload={"max_amount_paisa": 5000},
            actor_id="admin_900001",
        )
        self.assertFalse(ok)
        self.assertIn("cannot exceed", err)

    def test_13_service_create_id_validation(self) -> None:
        """Method ID must be 2-32 chars alphanumeric and underscores."""
        # Too short
        ok, err, _ = self.pm_service.create_method("x", {"name": "Too Short"}, actor_id="admin_900001")
        self.assertFalse(ok)
        self.assertIn("2-32 lowercase", err)

        # Illegal symbols
        ok, err2, _ = self.pm_service.create_method("bkash$special!", {"name": "Bad Chars"}, actor_id="admin_900001")
        self.assertFalse(ok)
        self.assertIn("2-32 lowercase", err2)

    def test_14_service_create_duplicate_prevention(self) -> None:
        """Creating an existing payment method ID is cleanly rejected."""
        ok, err, _ = self.pm_service.create_method(
            method_id="bkash_personal",
            payload={"name": "Duplicate bKash", "type": "MANUAL"},
            actor_id="admin_900001",
        )
        self.assertFalse(ok)
        self.assertIn("already exists", err)

    def test_15_service_delete_active_withdrawal_guard(self) -> None:
        """Deleting a rail referenced by active PENDING or APPROVED withdrawals is prevented."""
        # Create test method
        self.pm_service.create_method(
            method_id="guarded_rail",
            payload={"name": "Guarded Rail", "type": "MANUAL", "status": "active"},
            actor_id="admin_900001",
        )

        # Simulate an active pending withdrawal referencing guarded_rail
        self.mock_storage["withdrawals"]["PAY-TEST-001"] = {
            "payout_code": "PAY-TEST-001",
            "status": "PENDING",
            "payment_method": "guarded_rail",
            "amount_minor": 50000,
        }

        # Attempt deletion
        ok, err = self.pm_service.delete_method("guarded_rail", actor_id="admin_900001")
        self.assertFalse(ok)
        self.assertIn("active withdrawal(s) reference this rail", err)
        self.assertIn("disable the method instead", err.lower())

    def test_16_service_delete_safe_when_no_active_withdrawals(self) -> None:
        """Deleting a rail with no active withdrawals succeeds."""
        self.pm_service.create_method(
            method_id="safe_rail",
            payload={"name": "Safe Rail", "type": "MANUAL", "status": "active"},
            actor_id="admin_900001",
        )
        ok, err = self.pm_service.delete_method("safe_rail", actor_id="admin_900001")
        self.assertTrue(ok)
        self.assertIsNone(self.pm_service.get_method("safe_rail"))

    # =========================================================================
    # 3. HTTP REST API CONTRACTS & FILTERING
    # =========================================================================

    def test_17_api_get_list_all_and_active_only(self) -> None:
        """GET /api/admin/payment-methods returns all methods; ?active_only=true filters disabled ones."""
        # Disable one method
        self.pm_service.update_method(
            method_id="cellfin_ibbl",
            payload={"status": "disabled"},
            actor_id="admin_900001",
        )

        # List all
        status, _, body = self._call_api("GET", "/api/admin/payment-methods", token=self.super_token)
        self.assertEqual(status, 200)
        self.assertTrue(body["success"])
        all_ids = [m["id"] for m in body["payment_methods"]]
        self.assertIn("cellfin_ibbl", all_ids)

        # List active only
        status, _, body_active = self._call_api(
            "GET", "/api/admin/payment-methods?active_only=true", token=self.super_token
        )
        self.assertEqual(status, 200)
        active_ids = [m["id"] for m in body_active["payment_methods"]]
        self.assertNotIn("cellfin_ibbl", active_ids)
        self.assertIn("bkash_personal", active_ids)

    def test_18_api_get_single_method_and_404(self) -> None:
        """GET /api/admin/payment-methods/{id} returns 200 for existing, 404 for unknown."""
        status, _, body = self._call_api("GET", "/api/admin/payment-methods/bkash_personal", token=self.super_token)
        self.assertEqual(status, 200)
        self.assertTrue(body["success"])
        self.assertEqual(body["payment_method"]["id"], "bkash_personal")

        status_404, _, body_404 = self._call_api("GET", "/api/admin/payment-methods/non_existent_rail", token=self.super_token)
        self.assertEqual(status_404, 404)
        self.assertEqual(body_404.get("error"), "not_found")

    def test_19_api_post_create_super_admin(self) -> None:
        """POST /api/admin/payment-methods creates a new rail for Super Admin (201)."""
        payload = {
            "id": "surecash_payout",
            "name": "SureCash Payout",
            "type": "MANUAL",
            "status": "active",
            "fee_pct": 0.0,
            "min_amount_paisa": 30000,
            "max_amount_paisa": 2500000,
            "instructions": "Manual disbursement via SureCash",
            "reason": "Expanding mobile wallet coverage",
        }
        status, _, body = self._call_api(
            "POST", "/api/admin/payment-methods", token=self.super_token, body=payload
        )
        self.assertEqual(status, 201)
        self.assertTrue(body["success"])
        self.assertEqual(body["payment_method"]["id"], "surecash_payout")

    def test_20_api_patch_update_super_admin(self) -> None:
        """PATCH /api/admin/payment-methods/{id} updates method attributes non-destructively."""
        status, _, body = self._call_api(
            "PATCH",
            "/api/admin/payment-methods/bkash_personal",
            token=self.super_token,
            body={"status": "maintenance", "fee_pct": 0.5, "reason": "bKash scheduled gateway maintenance"},
        )
        self.assertEqual(status, 200)
        self.assertTrue(body["success"])
        self.assertEqual(body["payment_method"]["status"], "maintenance")
        self.assertEqual(body["payment_method"]["fee_pct"], 0.5)
        # Verify min_amount_paisa remained preserved
        self.assertEqual(body["payment_method"]["min_amount_paisa"], 30000)

    def test_21_api_delete_super_admin(self) -> None:
        """DELETE /api/admin/payment-methods/{id} deletes the rail and records audit."""
        # Create temporary rail
        self.pm_service.create_method(
            method_id="temp_rail",
            payload={"name": "Temp Rail", "type": "MANUAL"},
            actor_id="admin_900001",
        )

        status, _, body = self._call_api(
            "DELETE",
            "/api/admin/payment-methods/temp_rail",
            token=self.super_token,
            body={"reason": "Test rail teardown"},
        )
        self.assertEqual(status, 200)
        self.assertTrue(body["success"])
        self.assertIsNone(self.pm_service.get_method("temp_rail"))

    def test_22_api_unauthenticated_rejected(self) -> None:
        """Unauthenticated requests without Bearer token return 401."""
        status, _, body = self._call_api("GET", "/api/admin/payment-methods")
        self.assertEqual(status, 401)
        self.assertIn(body.get("error"), ("unauthorized", "missing_or_invalid_authorization"))

    # =========================================================================
    # 4. RBAC MATRIX & FINANCE PERMISSIONS
    # =========================================================================

    def test_23_api_finance_role_read_permission(self) -> None:
        """Finance role can view payment methods (can_edit=False) and is blocked on write (403)."""
        # Finance can view list
        status, _, body = self._call_api("GET", "/api/admin/payment-methods", token=self.finance_token)
        self.assertEqual(status, 200)
        self.assertTrue(body["success"])
        self.assertFalse(body["can_edit"])

        # Finance cannot create (403)
        status_create, _, body_create = self._call_api(
            "POST",
            "/api/admin/payment-methods",
            token=self.finance_token,
            body={"id": "fin_rail", "name": "Finance Rail"},
        )
        self.assertEqual(status_create, 403)
        self.assertEqual(body_create.get("error"), "forbidden_insufficient_permissions")

        # Finance cannot update (403)
        status_patch, _, _ = self._call_api(
            "PATCH",
            "/api/admin/payment-methods/bkash_personal",
            token=self.finance_token,
            body={"status": "disabled"},
        )
        self.assertEqual(status_patch, 403)

        # Finance cannot delete (403)
        status_del, _, _ = self._call_api(
            "DELETE",
            "/api/admin/payment-methods/bkash_personal",
            token=self.finance_token,
        )
        self.assertEqual(status_del, 403)

    def test_24_audit_trail_recorded_on_all_mutations(self) -> None:
        """All mutations (create, update, delete, initialize) record structured audit logs."""
        initial_logs = self.audit_service.list_logs(limit=100)
        initial_count = len(initial_logs)

        # 1. Create
        self.pm_service.create_method(
            method_id="audit_test_rail",
            payload={"name": "Audit Rail", "type": "MANUAL"},
            actor_id="admin_900001",
            reason="Testing audit creation",
        )

        # 2. Update
        self.pm_service.update_method(
            method_id="audit_test_rail",
            payload={"fee_pct": 2.0},
            actor_id="admin_900001",
            reason="Testing audit update",
        )

        # 3. Delete
        self.pm_service.delete_method(
            method_id="audit_test_rail",
            actor_id="admin_900001",
            reason="Testing audit deletion",
        )

        updated_logs = self.audit_service.list_logs(limit=100)
        self.assertEqual(len(updated_logs), initial_count + 3)

        actions = [log.get("action") or log.get("event_type") for log in updated_logs]
        self.assertIn("PAYMENT_METHOD_CREATED", actions)
        self.assertIn("PAYMENT_METHOD_UPDATED", actions)
        self.assertIn("PAYMENT_METHOD_DELETED", actions)

    def test_25_zero_deposit_guarantee(self) -> None:
        """Verification that no payment method route or configuration exposes deposit operations."""
        # Querying methods shows only payout instructions
        status, _, body = self._call_api("GET", "/api/admin/payment-methods", token=self.super_token)
        self.assertEqual(status, 200)

        for m in body["payment_methods"]:
            self.assertNotIn("deposit", str(m.get("instructions", "")).lower())
            self.assertNotIn("deposit_fee", m)
            self.assertNotIn("deposit_url", m)


if __name__ == "__main__":
    unittest.main()
