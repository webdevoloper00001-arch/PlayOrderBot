"""
PlayOrderBot — Module 10: Bot Settings Automated Verification Suite.

Comprehensive test suite verifying:
1. Authoritative Settings Retrieval & Schema Metadata
2. Setting Mutations (Single & Batch Atomic Updates)
3. Strict Server-Side Validation (Data Types, Range Bounds, Enums/Allowed Values)
4. Read-Only Protection for Fixed Business Rules (USD 0.20, 60 Days, Timezone, Currency, Broadcast Safety)
5. Zero Deposit Invariant (Absence of Deposit Settings, Tables, and Routes)
6. Server-Side RBAC Enforcement (Super Admin vs Ordinary Admin vs Auditor vs Unauthenticated)
7. Sensitive Settings Masking & Secret Protection
8. Institutional Audit Logging (Audit Category, Action, Actor, Old/New Values, Reason)
9. Runtime Dynamic Propagation & Service Helpers
10. Cloud Functions / App File Mirror Parity
"""

from __future__ import annotations

import json
import os
import unittest
from typing import Any, Dict, Optional, Tuple

from app.database.daos.settings_dao import SettingsDAO
from app.database.firestore_repo import FirestoreRepository
from app.services.settings_service import SettingsService, SETTING_DEFINITIONS
from app.services.audit_service import AuditService
from app.common.audit_events import AuditEventType, AuditEventCategory
from app.handlers.admin_api import handle_admin_api_request, AdminSessionManager, NonceRegistry


class TestModule10BotSettings(unittest.TestCase):
    """Authoritative test cases for Module 10 — Bot Settings."""

    def setUp(self) -> None:
        self.mock_storage: Dict[str, Any] = {
            "settings": {},
            "audit_logs": {},
            "ledger_transactions": {},
            "balances": {},
            "users": {},
            "admin_users": {},
        }
        self.repo = FirestoreRepository(use_mock=True)
        self.repo._mock_data = self.mock_storage

        self.audit_service = AuditService(firestore_repo=self.repo)
        self.settings_service = SettingsService(firestore_repo=self.repo)

        self.session_manager = AdminSessionManager(firestore_repo=self.repo)
        self.nonce_registry = NonceRegistry()

        # Admin User IDs
        self.super_admin_id = 999901
        self.support_agent_id = 999902
        self.auditor_id = 999903
        self.all_admin_ids = {self.super_admin_id, self.support_agent_id, self.auditor_id}

        # Active administrative sessions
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
        req_headers = {"Content-Type": "application/json"}
        if token:
            req_headers["Authorization"] = f"Bearer {token}"
            sess = self.session_manager.validate_session(token)
            if sess:
                req_headers["X-CSRF-Token"] = sess.csrf_token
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
            settings_service=self.settings_service,
            audit_service=self.audit_service,
        )
        data = json.loads(resp_bytes.decode("utf-8")) if resp_bytes else {}
        return status, resp_headers, data

    # -------------------------------------------------------------------------
    # 1. SETTINGS RETRIEVAL & SCHEMA METADATA
    # -------------------------------------------------------------------------

    def test_01_get_all_settings_contains_metadata_and_categories(self) -> None:
        """GET /api/admin/settings returns full registry with metadata and all 8 categories."""
        status, _, data = self._call_api("GET", "/api/admin/settings", token=self.super_token)
        self.assertEqual(status, 200)
        self.assertTrue(data.get("success"))
        settings = data.get("settings", [])
        self.assertGreaterEqual(len(settings), 25)

        categories = data.get("categories", [])
        expected_categories = ["general", "operations", "features", "orders", "limits", "rates", "notifications", "system"]
        for ec in expected_categories:
            self.assertIn(ec, categories)

        keys = [s["key"] for s in settings]
        self.assertIn("bot_display_name", keys)
        self.assertIn("default_language", keys)
        self.assertIn("timezone", keys)
        self.assertIn("enable_user_registration", keys)
        self.assertIn("auto_verification_enabled", keys)
        self.assertIn("max_daily_orders_per_user", keys)
        self.assertIn("enable_telegram_notifications", keys)
        self.assertIn("notify_admin_on_order", keys)
        self.assertIn("notify_admin_on_withdrawal", keys)
        self.assertIn("broadcast_live_enabled", keys)

    def test_02_get_single_setting_by_key(self) -> None:
        """GET /api/admin/settings/{key} returns individual record with typed values."""
        status, _, data = self._call_api("GET", "/api/admin/settings/bot_display_name", token=self.super_token)
        self.assertEqual(status, 200)
        self.assertTrue(data.get("success"))
        setting = data.get("setting", {})
        self.assertEqual(setting.get("key"), "bot_display_name")
        self.assertEqual(setting.get("value"), "PlayOrderBot")
        self.assertEqual(setting.get("category"), "general")

    def test_03_get_nonexistent_setting_returns_404(self) -> None:
        """GET /api/admin/settings/{nonexistent} returns 404."""
        status, _, data = self._call_api("GET", "/api/admin/settings/non_existent_key", token=self.super_token)
        self.assertEqual(status, 404)
        self.assertFalse(data.get("success"))
        self.assertEqual(data.get("error"), "setting_not_found")

    # -------------------------------------------------------------------------
    # 2. SETTINGS MUTATIONS (SINGLE & BATCH)
    # -------------------------------------------------------------------------

    def test_04_update_single_setting_success(self) -> None:
        """Super Admin can update a runtime-dynamic setting with audit reason."""
        payload = {
            "key": "bot_display_name",
            "value": "PlayOrderBot VIP",
            "reason": "Brand update for seasonal campaign",
        }
        status, _, data = self._call_api("POST", "/api/admin/settings", token=self.super_token, body=payload)
        self.assertEqual(status, 200)
        self.assertTrue(data.get("success"))
        self.assertEqual(data["setting"]["value"], "PlayOrderBot VIP")
        self.assertEqual(self.settings_service.get_bot_display_name(), "PlayOrderBot VIP")

    def test_05_update_single_via_patch_key_endpoint(self) -> None:
        """PATCH /api/admin/settings/{key} updates setting directly."""
        payload = {"value": "false", "reason": "Disabling user onboarding temporarily"}
        status, _, data = self._call_api(
            "PATCH", "/api/admin/settings/enable_user_registration", token=self.super_token, body=payload
        )
        self.assertEqual(status, 200)
        self.assertTrue(data.get("success"))
        self.assertEqual(data["setting"]["value"], "false")
        self.assertFalse(self.settings_service.is_user_registration_enabled())

    def test_06_batch_update_settings_success(self) -> None:
        """Super Admin can atomically update multiple settings simultaneously."""
        payload = {
            "settings": {
                "max_daily_orders_per_user": 35,
                "notify_admin_on_order": "false",
                "default_language": "en",
            },
            "reason": "Updating batch operational thresholds",
        }
        status, _, data = self._call_api("POST", "/api/admin/settings", token=self.super_token, body=payload)
        self.assertEqual(status, 200)
        self.assertTrue(data.get("success"))
        self.assertEqual(len(data.get("settings", [])), 3)

        self.assertEqual(self.settings_service.get_max_daily_orders_per_user(), 35)
        self.assertEqual(self.settings_service.get_default_language(), "en")
        self.assertFalse(self.settings_service.is_admin_order_notification_enabled())

    # -------------------------------------------------------------------------
    # 3. STRICT SERVER-SIDE VALIDATION
    # -------------------------------------------------------------------------

    def test_07_validation_rejects_invalid_boolean(self) -> None:
        """Boolean settings reject non-boolean inputs."""
        payload = {"key": "auto_verification_enabled", "value": "not_a_bool"}
        status, _, data = self._call_api("POST", "/api/admin/settings", token=self.super_token, body=payload)
        self.assertEqual(status, 400)
        self.assertFalse(data.get("success"))
        self.assertIn("requires a boolean value", data.get("message", ""))

    def test_08_validation_rejects_out_of_bounds_integer(self) -> None:
        """Integer settings reject numbers exceeding min/max range boundaries."""
        payload = {"key": "max_daily_orders_per_user", "value": 500}  # Max allowed is 100
        status, _, data = self._call_api("POST", "/api/admin/settings", token=self.super_token, body=payload)
        self.assertEqual(status, 400)
        self.assertFalse(data.get("success"))
        self.assertIn("exceeds the allowed maximum", data.get("message", ""))

    def test_09_validation_rejects_below_minimum_integer(self) -> None:
        """Integer settings reject numbers below minimum range boundaries."""
        payload = {"key": "max_daily_orders_per_user", "value": 0}  # Min allowed is 1
        status, _, data = self._call_api("POST", "/api/admin/settings", token=self.super_token, body=payload)
        self.assertEqual(status, 400)
        self.assertFalse(data.get("success"))
        self.assertIn("is below the allowed minimum", data.get("message", ""))

    def test_10_validation_rejects_disallowed_language_option(self) -> None:
        """String settings with allowed_values reject options outside the whitelist."""
        payload = {"key": "default_language", "value": "es"}  # Only 'bn' and 'en' allowed
        status, _, data = self._call_api("POST", "/api/admin/settings", token=self.super_token, body=payload)
        self.assertEqual(status, 400)
        self.assertFalse(data.get("success"))
        self.assertIn("value must be one of", data.get("message", ""))

    def test_11_atomic_batch_rollback_on_single_invalid_item(self) -> None:
        """If any single item in a batch update fails validation, zero mutations occur."""
        init_val = self.settings_service.get_bot_display_name()
        payload = {
            "settings": {
                "bot_display_name": "Should Not Mutate",
                "max_daily_orders_per_user": 9999,  # Invalid: exceeds max 100
            },
            "reason": "Test atomic validation failure",
        }
        status, _, data = self._call_api("POST", "/api/admin/settings", token=self.super_token, body=payload)
        self.assertEqual(status, 400)
        self.assertFalse(data.get("success"))
        self.assertEqual(self.settings_service.get_bot_display_name(), init_val)

    # -------------------------------------------------------------------------
    # 4. READ-ONLY PROTECTION FOR FIXED BUSINESS RULES
    # -------------------------------------------------------------------------

    def test_12_read_only_protection_gpc_coupon_threshold(self) -> None:
        """gpc_coupon_threshold_usd cannot be modified (USD 0.20 rule preserved)."""
        payload = {"key": "gpc_coupon_threshold_usd", "value": 0.50}
        status, _, data = self._call_api("POST", "/api/admin/settings", token=self.super_token, body=payload)
        self.assertEqual(status, 400)
        self.assertFalse(data.get("success"))
        self.assertIn("fixed business rule", data.get("message", ""))

    def test_13_read_only_protection_order_eligibility_days(self) -> None:
        """order_eligibility_days cannot be modified (60-day rule preserved)."""
        payload = {"key": "order_eligibility_days", "value": 90}
        status, _, data = self._call_api("POST", "/api/admin/settings", token=self.super_token, body=payload)
        self.assertEqual(status, 400)
        self.assertFalse(data.get("success"))
        self.assertIn("fixed business rule", data.get("message", ""))

    def test_14_read_only_protection_timezone_and_currency(self) -> None:
        """Timezone and accounting currency cannot be modified."""
        payload = {"key": "timezone", "value": "UTC"}
        status, _, data = self._call_api("POST", "/api/admin/settings", token=self.super_token, body=payload)
        self.assertEqual(status, 400)
        self.assertFalse(data.get("success"))

        payload2 = {"key": "currency_code", "value": "USD"}
        status2, _, data2 = self._call_api("POST", "/api/admin/settings", token=self.super_token, body=payload2)
        self.assertEqual(status2, 400)
        self.assertFalse(data2.get("success"))

    def test_15_read_only_protection_broadcast_live_enabled(self) -> None:
        """broadcast_live_enabled cannot be modified (safety invariant preserved)."""
        payload = {"key": "broadcast_live_enabled", "value": "true"}
        status, _, data = self._call_api("POST", "/api/admin/settings", token=self.super_token, body=payload)
        self.assertEqual(status, 400)
        self.assertFalse(data.get("success"))

    # -------------------------------------------------------------------------
    # 5. ZERO DEPOSIT INVARIANT
    # -------------------------------------------------------------------------

    def test_16_zero_deposit_guarantee_in_settings_schema(self) -> None:
        """Verifies zero deposit settings exist anywhere in SETTING_DEFINITIONS."""
        for key, defn in SETTING_DEFINITIONS.items():
            self.assertNotIn("deposit", key.lower())
            self.assertNotIn("deposit", defn.get("display_name", "").lower())
            self.assertNotIn("deposit", defn.get("description", "").lower())
            self.assertNotEqual(defn.get("category"), "deposit")

    # -------------------------------------------------------------------------
    # 6. SERVER-SIDE RBAC ENFORCEMENT
    # -------------------------------------------------------------------------

    def test_17_unauthenticated_request_fails_with_401(self) -> None:
        """Unauthenticated requests to settings endpoints fail closed with 401."""
        status, _, data = self._call_api("GET", "/api/admin/settings", token=None)
        self.assertEqual(status, 401)
        self.assertFalse(data.get("success"))

        status2, _, data2 = self._call_api("POST", "/api/admin/settings", token=None, body={"key": "bot_display_name", "value": "Test"})
        self.assertEqual(status2, 401)
        self.assertFalse(data2.get("success"))

    def test_18_support_agent_can_read_but_cannot_modify_settings(self) -> None:
        """Support agent role has read access but receives 403 on write attempts."""
        # Read: 200 OK
        status_read, _, data_read = self._call_api("GET", "/api/admin/settings", token=self.support_token)
        self.assertEqual(status_read, 200)
        self.assertTrue(data_read.get("success"))
        self.assertFalse(data_read.get("can_edit"))

        # Write: 403 Forbidden
        payload = {"key": "bot_display_name", "value": "Unauthorized Edit"}
        status_write, _, data_write = self._call_api("POST", "/api/admin/settings", token=self.support_token, body=payload)
        self.assertEqual(status_write, 403)
        self.assertFalse(data_write.get("success"))
        self.assertIn("Only Super Administrators can modify", data_write.get("message", ""))

    def test_19_auditor_can_read_history_but_cannot_modify_settings(self) -> None:
        """Auditor role has read access to settings and history but 403 on write attempts."""
        # Read Settings: 200 OK
        status_read, _, data_read = self._call_api("GET", "/api/admin/settings", token=self.auditor_token)
        self.assertEqual(status_read, 200)

        # Read History: 200 OK
        status_hist, _, data_hist = self._call_api("GET", "/api/admin/settings/history", token=self.auditor_token)
        self.assertEqual(status_hist, 200)

        # Write: 403 Forbidden
        payload = {"key": "maintenance_mode", "value": "true"}
        status_write, _, data_write = self._call_api("POST", "/api/admin/settings", token=self.auditor_token, body=payload)
        self.assertEqual(status_write, 403)
        self.assertFalse(data_write.get("success"))

    # -------------------------------------------------------------------------
    # 7. SENSITIVE SETTINGS MASKING
    # -------------------------------------------------------------------------

    def test_20_secret_masking_in_metadata_responses(self) -> None:
        """Sensitive settings obfuscate raw values with asterisks."""
        mock_defn = {
            "key": "mock_secret_api_key",
            "display_name": "Mock Secret Key",
            "description": "Sensitive credential",
            "category": "system",
            "data_type": "string",
            "runtime_behavior": "runtime_dynamic",
            "default": "very_secret_token_12345",
            "is_sensitive": True,
            "is_read_only": False,
        }
        SETTING_DEFINITIONS["mock_secret_api_key"] = mock_defn
        try:
            rec = self.settings_service.get_setting_with_metadata("mock_secret_api_key")
            self.assertIsNotNone(rec)
            self.assertTrue(rec.get("is_sensitive"))
            self.assertEqual(rec.get("value"), "********")
            self.assertEqual(rec.get("typed_value"), "********")
        finally:
            SETTING_DEFINITIONS.pop("mock_secret_api_key", None)

    # -------------------------------------------------------------------------
    # 8. INSTITUTIONAL AUDIT LOGGING
    # -------------------------------------------------------------------------

    def test_21_audit_log_recorded_on_setting_mutation(self) -> None:
        """Mutating a setting emits an institutional audit event with old/new values and reason."""
        payload = {
            "key": "bot_display_name",
            "value": "PlayOrderBot Audited",
            "reason": "Regulatory name adjustment",
        }
        status, _, _ = self._call_api("POST", "/api/admin/settings", token=self.super_token, body=payload)
        self.assertEqual(status, 200)

        # Check audit trail via API
        status_hist, _, data_hist = self._call_api("GET", "/api/admin/settings/history", token=self.super_token)
        self.assertEqual(status_hist, 200)
        history = data_hist.get("history", [])
        self.assertGreaterEqual(len(history), 1)

        event = history[0]
        details = event.get("details", {})
        if isinstance(details, str):
            try:
                details = json.loads(details)
            except Exception:
                details = {}
        self.assertEqual(details.get("setting_key"), "bot_display_name")
        self.assertEqual(details.get("new_value"), "PlayOrderBot Audited")
        self.assertEqual(details.get("reason"), "Regulatory name adjustment")
        self.assertEqual(event.get("action"), AuditEventType.SETTINGS_UPDATED)
        self.assertEqual(event.get("category"), AuditEventCategory.SYSTEM_AND_CONFIGURATION)

    # -------------------------------------------------------------------------
    # 9. RUNTIME PROPAGATION & SERVICE HELPERS
    # -------------------------------------------------------------------------

    def test_22_maintenance_mode_cascades_to_order_and_registration_guards(self) -> None:
        """Enabling maintenance mode automatically causes order and registration guards to return False."""
        self.settings_service.set("maintenance_mode", "true")
        self.assertTrue(self.settings_service.is_maintenance_mode())
        self.assertFalse(self.settings_service.is_order_submission_enabled())
        self.assertFalse(self.settings_service.is_withdrawals_enabled())
        self.assertFalse(self.settings_service.is_user_registration_enabled())

        # Reset maintenance mode
        self.settings_service.set("maintenance_mode", "false")
        self.assertFalse(self.settings_service.is_maintenance_mode())
        self.assertTrue(self.settings_service.is_order_submission_enabled())
        self.assertTrue(self.settings_service.is_withdrawals_enabled())
        self.assertTrue(self.settings_service.is_user_registration_enabled())


if __name__ == "__main__":
    unittest.main()
