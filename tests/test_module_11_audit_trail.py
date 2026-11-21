"""
PlayOrderBot — Module 11: Audit Trail Comprehensive Test Suite.

Validates:
A. Event creation (unique ID, server timestamp, actor resolution, optional fields).
B. Event integrity (append-only behavior, anti-spoofing from server session).
C. Sensitive data & PII redaction (passwords, tokens, keys, credentials).
D. Event coverage across administrative workflows (Auth, Users, Orders, Withdrawals, Methods, Ledger, Disputes, Broadcast, Reports, Settings).
E. API security & functionality (401 unauth, 403 forbidden, 405 method not allowed, pagination, filters, export, event_id search).
F. Frontend integration (11-module sidebar alignment, Asia/Dhaka time representation, export triggers).
"""

import csv
import io
import json
import time
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import MagicMock

from app.common.audit_events import AuditEventCategory, AuditEventType, get_event_category
from app.common.pii_sanitizer import sanitize_audit_data
from app.database.daos.audit_dao import AuditDAO
from app.handlers.admin_api import (
    AdminSessionManager,
    NonceRegistry,
    handle_admin_api_request,
    reset_session_runtime,
)
from app.services.audit_service import AuditService, normalize_actor_id


class TestModule11AuditTrail(unittest.TestCase):
    def setUp(self) -> None:
        reset_session_runtime()

        self.mock_storage = {}
        self.audit_dao = AuditDAO(mock_storage=self.mock_storage)
        self.mock_repo = MagicMock()
        self.mock_repo.audit_dao = self.audit_dao
        self.mock_repo.client = None
        self.mock_repo._mock_data = {"audit_logs": self.mock_storage}

        self.audit_service = AuditService(
            firestore_repo=self.mock_repo,
            audit_dao=self.audit_dao,
        )

        self.session_mgr = AdminSessionManager()
        self.nonce_reg = NonceRegistry()

        self.super_admin_id = 1815918735
        self.auditor_id = 99887766
        self.support_id = 55443322

        # Super Admin session
        super_tok, self.super_session = self.session_mgr.create_session(
            user_id=self.super_admin_id,
            user_data={"id": self.super_admin_id, "username": "superadmin", "role": "Super Admin"},
            password_verified=True,
        )
        self.super_headers = {
            "Authorization": f"Bearer {super_tok}",
            "Content-Type": "application/json",
        }

        # Auditor session
        auditor_tok, self.auditor_session = self.session_mgr.create_session(
            user_id=self.auditor_id,
            user_data={"id": self.auditor_id, "username": "compliance_auditor", "role": "Auditor"},
            password_verified=True,
        )
        self.auditor_headers = {
            "Authorization": f"Bearer {auditor_tok}",
            "Content-Type": "application/json",
        }

        # Support Agent session (restricted)
        support_tok, self.support_session = self.session_mgr.create_session(
            user_id=self.support_id,
            user_data={"id": self.support_id, "username": "support_agent", "role": "Support Agent"},
            password_verified=True,
        )
        self.support_headers = {
            "Authorization": f"Bearer {support_tok}",
            "Content-Type": "application/json",
        }

    # =========================================================================
    # A. EVENT CREATION
    # =========================================================================

    def test_01_event_creation_valid(self):
        """Audit event generates unique ID, UTC timestamp, and canonical identity."""
        log = self.audit_service.log(
            actor_telegram_id=self.super_admin_id,
            action="ORDER_APPROVE",
            entity_type="order",
            entity_id="ORD-9901",
            details={"reward_bdt": 50, "note": "Verified"},
            status="SUCCESS",
        )

        self.assertTrue(log["id"].startswith("AUD-"))
        self.assertEqual(len(log["id"]), 16)
        self.assertEqual(log["actor_id"], f"telegram:{self.super_admin_id}")
        self.assertEqual(log["actor_telegram_id"], self.super_admin_id)
        self.assertEqual(log["action"], "ORDER_APPROVE")
        self.assertEqual(log["category"], AuditEventCategory.ORDER_MANAGEMENT.value)
        self.assertEqual(log["status"], "SUCCESS")
        self.assertIn("created_at", log)
        # Verify timestamp format YYYY-MM-DD HH:MM:SS
        datetime.strptime(log["created_at"], "%Y-%m-%d %H:%M:%S")

    def test_02_event_creation_missing_optional_fields(self):
        """Missing optional fields gracefully default without crash."""
        log = self.audit_service.log(
            actor_id="system_cron",
            action="SYSTEM_HEALTH_CHECK",
        )
        self.assertEqual(log["actor_id"], "system_cron")
        self.assertIsNone(log["actor_telegram_id"])
        self.assertIsNone(log["entity_id"])
        self.assertEqual(log["status"], "SUCCESS")
        self.assertIsNone(log["ip_address"])

    # =========================================================================
    # B. EVENT INTEGRITY & ANTI-SPOOFING
    # =========================================================================

    def test_03_append_only_behavior(self):
        """AuditDAO appends logs; zero mutation or deletion interfaces exposed."""
        log1 = self.audit_service.log(actor_telegram_id=111, action="ACT_1")
        log2 = self.audit_service.log(actor_telegram_id=222, action="ACT_2")

        self.assertIn(log1["id"], self.mock_storage)
        self.assertIn(log2["id"], self.mock_storage)
        self.assertEqual(len(self.mock_storage), 2)

        # Confirm AuditDAO has no delete_log or update_log methods
        self.assertFalse(hasattr(self.audit_dao, "delete_log"))
        self.assertFalse(hasattr(self.audit_dao, "update_log"))

    def test_04_actor_identity_resolution(self):
        """normalize_actor_id handles numeric, string, and composite identities."""
        self.assertEqual(normalize_actor_id(12345), ("telegram:12345", 12345))
        self.assertEqual(normalize_actor_id("12345"), ("telegram:12345", 12345))
        self.assertEqual(normalize_actor_id("telegram:999"), ("telegram:999", 999))
        self.assertEqual(normalize_actor_id("webadmin:alice"), ("webadmin:alice", None))
        self.assertEqual(normalize_actor_id(None), ("", None))

    # =========================================================================
    # C. SENSITIVE DATA & PII REDACTION
    # =========================================================================

    def test_05_pii_redaction_passwords_and_secrets(self):
        """Passwords, auth tokens, API keys, and full payment accounts are redacted."""
        payload = {
            "password": "SuperSecretPassword123!",
            "token": "secret_bearer_token_xyz",
            "api_key": "AIzaSyD-1234567890",
            "bkash_number": "01711223344",
            "order_id": "ORD-5544",
        }
        sanitized = sanitize_audit_data(payload)
        self.assertEqual(sanitized["password"], "[REDACTED]")
        self.assertEqual(sanitized["token"], "[REDACTED]")
        self.assertEqual(sanitized["api_key"], "[REDACTED]")
        # Financial accounts are masked preserving last 4 digits
        self.assertEqual(sanitized["bkash_number"], "***3344")
        self.assertEqual(sanitized["order_id"], "ORD-5544")

    # =========================================================================
    # D. CROSS-MODULE EVENT COVERAGE
    # =========================================================================

    def test_06_cross_module_event_coverage(self):
        """All 10 required operational event types resolve to standardized categories."""
        events = [
            ("ADMIN_LOGIN_SUCCESS", AuditEventCategory.AUTHENTICATION.value),
            ("ADMIN_LOGIN_FAILED", AuditEventCategory.AUTHENTICATION.value),
            ("ADMIN_PASSWORD_CHANGED", AuditEventCategory.PASSWORD_AND_RECOVERY.value),
            ("USER_STATUS_TOGGLED", AuditEventCategory.USER_MANAGEMENT.value),
            ("USER_PROFILE_INSPECTED", AuditEventCategory.USER_MANAGEMENT.value),
            ("ORDER_APPROVE", AuditEventCategory.ORDER_MANAGEMENT.value),
            ("ORDER_REJECT", AuditEventCategory.ORDER_MANAGEMENT.value),
            ("WITHDRAWAL_PAID", AuditEventCategory.FINANCIAL_OPERATIONS.value),
            ("PAYMENT_METHOD_UPDATED", AuditEventCategory.SYSTEM_AND_CONFIGURATION.value),
            ("DISPUTE_RESOLVED", AuditEventCategory.ORDER_MANAGEMENT.value),
            ("BROADCAST_CREATED", AuditEventCategory.COMMUNICATION.value),
            ("REPORT_EXPORTED", AuditEventCategory.SYSTEM_AND_CONFIGURATION.value),
            ("SETTINGS_UPDATED", AuditEventCategory.SYSTEM_AND_CONFIGURATION.value),
            ("AUDIT_LOGS_EXPORTED", AuditEventCategory.SYSTEM_AND_CONFIGURATION.value),
        ]
        for action, expected_cat in events:
            cat = get_event_category(action)
            self.assertEqual(cat, expected_cat, f"Action {action} expected {expected_cat}, got {cat}")

    # =========================================================================
    # E. API SECURITY & ACCESS CONTROL
    # =========================================================================

    def test_07_api_unauthenticated_rejected(self):
        """Unauthenticated request to audit API returns 401 Unauthorized."""
        status, headers, body = handle_admin_api_request(
            method="GET",
            path="/api/admin/audit-logs",
            headers={"Content-Type": "application/json"},
            body_bytes=b"",
            session_manager=self.session_mgr,
            nonce_registry=self.nonce_reg,
            audit_service=self.audit_service,
        )
        self.assertEqual(status, 401)
        data = json.loads(body.decode("utf-8"))
        self.assertFalse(data["success"])

    def test_08_api_method_not_allowed(self):
        """POST / PUT / DELETE on audit API returns 405 Method Not Allowed."""
        for method in ("POST", "PUT", "DELETE", "PATCH"):
            status, _, body = handle_admin_api_request(
                method=method,
                path="/api/admin/audit-logs",
                headers=self.super_headers,
                body_bytes=b"",
                session_manager=self.session_mgr,
                nonce_registry=self.nonce_reg,
                audit_service=self.audit_service,
                admin_ids={self.super_admin_id},
            )
            self.assertEqual(status, 405, f"Expected 405 for method {method}")
            data = json.loads(body.decode("utf-8"))
            self.assertEqual(data["error"], "method_not_allowed")

    def test_09_api_forbidden_for_unauthorized_role(self):
        """Support Agent without audit:read permission receives 403 Forbidden."""
        status, _, body = handle_admin_api_request(
            method="GET",
            path="/api/admin/audit-logs",
            headers=self.support_headers,
            body_bytes=b"",
            session_manager=self.session_mgr,
            nonce_registry=self.nonce_reg,
            audit_service=self.audit_service,
            admin_ids={self.super_admin_id, self.support_id},
        )
        self.assertEqual(status, 403)
        data = json.loads(body.decode("utf-8"))
        self.assertEqual(data["error"], "forbidden_insufficient_permissions")

    def test_10_api_list_pagination_and_filtering(self):
        """Auditor and Super Admin can retrieve paginated filtered audit logs."""
        # Seed 5 logs
        for i in range(5):
            self.audit_service.log(
                actor_telegram_id=self.super_admin_id,
                action=f"ACTION_{i}",
                category="ORDER_MANAGEMENT",
                entity_type="order",
                entity_id=f"ORD-00{i}",
            )

        status, _, body = handle_admin_api_request(
            method="GET",
            path="/api/admin/audit-logs?page=1&page_size=3",
            headers=self.auditor_headers,
            body_bytes=b"",
            session_manager=self.session_mgr,
            nonce_registry=self.nonce_reg,
            audit_service=self.audit_service,
            admin_ids={self.super_admin_id, self.auditor_id},
        )
        self.assertEqual(status, 200)
        data = json.loads(body.decode("utf-8"))
        self.assertTrue(data["success"])
        self.assertEqual(len(data["data"]), 3)
        self.assertEqual(data["total"], 5)
        self.assertEqual(data["pagination"]["total_pages"], 2)
        self.assertTrue(data["pagination"]["has_next"])
        self.assertFalse(data["pagination"]["has_prev"])

    def test_11_api_single_log_detail(self):
        """GET /api/admin/audit-logs/{log_id} returns sanitized single event."""
        log = self.audit_service.log(
            actor_telegram_id=self.super_admin_id,
            action="BALANCE_ADJUSTED",
            entity_type="user",
            entity_id="11223344",
            details={"adjustment_bdt": 500, "token": "secret_token"},
        )

        status, _, body = handle_admin_api_request(
            method="GET",
            path=f"/api/admin/audit-logs/{log['id']}",
            headers=self.super_headers,
            body_bytes=b"",
            session_manager=self.session_mgr,
            nonce_registry=self.nonce_reg,
            audit_service=self.audit_service,
            admin_ids={self.super_admin_id},
        )
        self.assertEqual(status, 200)
        data = json.loads(body.decode("utf-8"))
        self.assertTrue(data["success"])
        self.assertEqual(data["data"]["id"], log["id"])
        # Confirm token was sanitized
        raw_dt = data["data"]["raw_details"]
        self.assertEqual(raw_dt["token"], "[REDACTED]")

    def test_12_api_csv_export(self):
        """GET /api/admin/audit-logs/export streams CSV attachment and audits export."""
        self.audit_service.log(
            actor_telegram_id=self.super_admin_id,
            action="ORDER_APPROVE",
            entity_type="order",
            entity_id="ORD-EX-1",
        )

        status, headers, body = handle_admin_api_request(
            method="GET",
            path="/api/admin/audit-logs/export",
            headers=self.super_headers,
            body_bytes=b"",
            session_manager=self.session_mgr,
            nonce_registry=self.nonce_reg,
            audit_service=self.audit_service,
            admin_ids={self.super_admin_id},
        )
        self.assertEqual(status, 200)
        self.assertEqual(headers["Content-Type"], "text/csv; charset=utf-8")
        self.assertIn("attachment; filename=", headers["Content-Disposition"])

        csv_text = body.decode("utf-8")
        reader = csv.reader(io.StringIO(csv_text))
        rows = list(reader)
        self.assertGreaterEqual(len(rows), 2)  # Header + at least 1 record
        self.assertEqual(rows[0][0], "Event ID")
        self.assertEqual(rows[0][5], "Action")

        # Verify AUDIT_LOGS_EXPORTED was logged
        export_audits = [l for l in self.mock_storage.values() if l.get("action") == "AUDIT_LOGS_EXPORTED"]
        self.assertGreaterEqual(len(export_audits), 1)

    def test_13_api_point_lookup_by_event_id(self):
        """Querying ?event_id=AUD-xxx returns exact single record."""
        log = self.audit_service.log(
            actor_telegram_id=self.super_admin_id,
            action="SYSTEM_INIT",
        )
        status, _, body = handle_admin_api_request(
            method="GET",
            path=f"/api/admin/audit-logs?event_id={log['id']}",
            headers=self.super_headers,
            body_bytes=b"",
            session_manager=self.session_mgr,
            nonce_registry=self.nonce_reg,
            audit_service=self.audit_service,
            admin_ids={self.super_admin_id},
        )
        self.assertEqual(status, 200)
        data = json.loads(body.decode("utf-8"))
        self.assertEqual(data["total"], 1)
        self.assertEqual(data["data"][0]["id"], log["id"])

    def test_14_api_invalid_query_parameters(self):
        """Invalid pagination parameters and date ranges return 400 Bad Request."""
        cases = [
            "/api/admin/audit-logs?page=0",
            "/api/admin/audit-logs?page_size=invalid",
            "/api/admin/audit-logs?offset=-1",
            "/api/admin/audit-logs?actor_telegram_id=not_an_int",
            "/api/admin/audit-logs?start_date=invalid_date",
            "/api/admin/audit-logs?start_date=2026-12-31&end_date=2026-01-01",
        ]
        for path in cases:
            status, _, body = handle_admin_api_request(
                method="GET",
                path=path,
                headers=self.super_headers,
                body_bytes=b"",
                session_manager=self.session_mgr,
                nonce_registry=self.nonce_reg,
                audit_service=self.audit_service,
                admin_ids={self.super_admin_id},
            )
            self.assertEqual(status, 400, f"Expected 400 for path: {path}")
            data = json.loads(body.decode("utf-8"))
            self.assertFalse(data["success"])

    # =========================================================================
    # F. FRONTEND INTEGRATION & SIDEBAR AUDIT
    # =========================================================================

    def test_15_frontend_sidebar_has_exactly_11_modules(self):
        """Sidebar.jsx contains exactly 11 modules ending with audit-trail, with no roles."""
        sidebar_path = Path(__file__).resolve().parent.parent / "web/src/components/layout/Sidebar.jsx"
        content = sidebar_path.read_text(encoding="utf-8")

        # Confirm roles is NOT in MODULES
        self.assertNotIn("'roles'", content)
        self.assertNotIn('"roles"', content)

        # Confirm audit-trail is present
        self.assertIn("id: 'audit-trail'", content)
        self.assertIn("name: 'Audit Trail'", content)

        # Confirm count of modules is exactly 11
        module_matches = [line for line in content.splitlines() if "id: '" in line]
        self.assertEqual(len(module_matches), 11, f"Expected 11 modules, found: {len(module_matches)}")

    def test_16_frontend_audit_trail_features(self):
        """AuditTrailPage.jsx includes Export CSV, Asia/Dhaka time representation, and Target ID search."""
        page_path = Path(__file__).resolve().parent.parent / "web/src/pages/AuditTrailPage.jsx"
        content = page_path.read_text(encoding="utf-8")

        self.assertIn("Export CSV", content)
        self.assertIn("formatDhakaTime", content)
        self.assertIn("Asia/Dhaka", content)
        self.assertIn("targetIdSearch", content)
        self.assertIn("Target / Entity ID", content)


if __name__ == "__main__":
    unittest.main()
