"""
PlayOrderBot — Second-Layer Admin Password Authentication Tests.

Tests:
1. Password strength validator: length, complexity, dictionary/pattern rejection.
2. In-memory / Firestore persistence & Argon2id/scrypt verification.
3. First-time setup flow (success, mismatch, weak, already_configured).
4. Status endpoint (configured, verified, locked, retry_after).
5. Password verification (correct password, incorrect password, rate-limiting lockout).
6. Multi-tier brute-force protection (5 attempts -> 60s, 6 -> 300s, 7+ -> 900s).
7. Password Gate enforcement: protected endpoints return 403 password_verification_required when unverified.
8. Password change: correct current password, reuse prevention, mismatch, session revocation.
9. Audit logging of security events.
"""

import json
import time
import unittest
from unittest.mock import MagicMock, patch

from app.services.admin_password_service import (
    validate_password_strength,
    PasswordRateLimiter,
    AdminPasswordManager,
)
from app.handlers.admin_api import (
    AdminSessionManager,
    NonceRegistry,
    handle_admin_api_request,
    reset_session_runtime,
    get_password_manager,
)


class TestPasswordStrengthValidation(unittest.TestCase):
    """Unit tests for password strength criteria."""

    def test_empty_or_short_rejected(self):
        ok, msg = validate_password_strength("")
        self.assertFalse(ok)
        ok, msg = validate_password_strength("Short1!")
        self.assertFalse(ok)
        self.assertIn("at least 12 characters", msg)

    def test_too_long_rejected(self):
        ok, msg = validate_password_strength("A" * 129 + "b1!")
        self.assertFalse(ok)
        self.assertIn("cannot exceed 128", msg)

    def test_low_entropy_rejected(self):
        ok, msg = validate_password_strength("aaaaaaaaaaaa1!")
        self.assertFalse(ok)
        self.assertIn("too few unique", msg)

    def test_common_patterns_rejected(self):
        patterns = [
            "password12345",
            "password123456",
            "123456789012",
            "adminadminadmin",
            "qwertyuiop12",
        ]
        for p in patterns:
            ok, msg = validate_password_strength(p)
            self.assertFalse(ok, f"Expected {p} to be rejected")

    def test_missing_classes_rejected(self):
        # Only lowercase and numbers (2 classes)
        ok, msg = validate_password_strength("abcdefghijk123")
        self.assertFalse(ok)
        self.assertIn("at least 3 of", msg)

    def test_valid_strong_passwords_accepted(self):
        strong_passwords = [
            "Correct-Horse-Battery-Staple-99!",
            "PlayOrder#AdminSecure2026",
            "Vault.Alpha.Bravo.9988",
            "Super$tr0ngP@ssword2026!",
        ]
        for p in strong_passwords:
            ok, msg = validate_password_strength(p)
            self.assertTrue(ok, f"Expected '{p}' to pass validation: {msg}")
            self.assertIsNone(msg)


class TestRateLimiter(unittest.TestCase):
    """Unit tests for PasswordRateLimiter lockout tiers."""

    def setUp(self):
        self.limiter = PasswordRateLimiter()

    def test_lockout_escalation(self):
        key = "admin_user_42"
        # 1-4 failures: no lockout
        for i in range(1, 5):
            lock = self.limiter.record_failure(key, now_ts=1000.0)
            self.assertEqual(lock, 0)
            self.assertEqual(self.limiter.get_lockout_remaining(key, now_ts=1000.0), 0)

        # 5th failure: 60s cooldown
        lock = self.limiter.record_failure(key, now_ts=1000.0)
        self.assertEqual(lock, 60)
        self.assertEqual(self.limiter.get_lockout_remaining(key, now_ts=1000.0), 60)
        self.assertEqual(self.limiter.get_lockout_remaining(key, now_ts=1030.0), 30)
        self.assertEqual(self.limiter.get_lockout_remaining(key, now_ts=1061.0), 0)

        # 6th failure: 300s
        lock = self.limiter.record_failure(key, now_ts=1070.0)
        self.assertEqual(lock, 300)
        self.assertEqual(self.limiter.get_lockout_remaining(key, now_ts=1070.0), 300)

        # 7th failure: 900s
        lock = self.limiter.record_failure(key, now_ts=1400.0)
        self.assertEqual(lock, 900)
        self.assertEqual(self.limiter.get_lockout_remaining(key, now_ts=1400.0), 900)

    def test_success_resets_counter(self):
        key = "admin_user_99"
        for _ in range(4):
            self.limiter.record_failure(key, now_ts=1000.0)
        self.limiter.record_success(key)
        # Next failure is 1st again
        lock = self.limiter.record_failure(key, now_ts=1005.0)
        self.assertEqual(lock, 0)


class TestSecondLayerPasswordEndpoints(unittest.TestCase):
    """End-to-end tests for second-layer password endpoints & Password Gate."""

    def setUp(self):
        reset_session_runtime()
        self.admin_id = 99887766
        self.other_admin_id = 99887767
        self.non_admin_id = 11223344
        self.bot_token = "123456:ABC-DEF1234ghIkl-zyx57W2v1u123ew11"

        self.session_mgr = AdminSessionManager()
        self.nonce_reg = NonceRegistry()

        # Mock dependencies
        self.mock_repo = MagicMock()
        self.mock_repo.get_setting.return_value = None
        self.mock_order_service = MagicMock()
        self.mock_payout_service = MagicMock()
        self.mock_user_service = MagicMock()
        self.mock_audit_service = MagicMock()
        self.mock_settings_service = MagicMock()
        self.mock_settings_service.get.return_value = None

        # Create session with password_verified=False (default)
        self.admin_token, self.admin_session = self.session_mgr.create_session(
            user_id=self.admin_id,
            user_data={"id": self.admin_id, "first_name": "AdminBoss", "username": "boss"},
        )
        self.auth_headers = {
            "Authorization": f"Bearer {self.admin_token}",
            "Content-Type": "application/json",
        }

        # Initialize fresh password manager using our session manager and mocks
        self.pwd_mgr = AdminPasswordManager(
            settings_service=self.mock_settings_service,
            firestore_repo=self.mock_repo,
        )

    def tearDown(self):
        reset_session_runtime()

    def dispatch(self, method: str, path: str, headers: dict = None, body: dict = None, now_ts: float = None):
        h = headers if headers is not None else self.auth_headers
        body_bytes = json.dumps(body).encode("utf-8") if body is not None else b""
        with patch("app.handlers.admin_api._PASSWORD_MANAGER", self.pwd_mgr):
            return handle_admin_api_request(
                method=method,
                path=path,
                headers=h,
                body_bytes=body_bytes,
                now_ts=now_ts,
                bot_token=self.bot_token,
                admin_ids={self.admin_id, self.other_admin_id},
                session_manager=self.session_mgr,
                nonce_registry=self.nonce_reg,
                firestore_repo=self.mock_repo,
                order_service=self.mock_order_service,
                payout_service=self.mock_payout_service,
                user_service=self.mock_user_service,
                audit_service=self.mock_audit_service,
                settings_service=self.mock_settings_service,
            )

    def test_status_endpoint_unconfigured(self):
        """GET /api/admin/auth/password/status before setup returns configured=False."""
        status, _, body = self.dispatch("GET", "/api/admin/auth/password/status")
        self.assertEqual(status, 200)
        data = json.loads(body.decode("utf-8"))
        self.assertTrue(data["ok"])
        self.assertFalse(data["configured"])
        self.assertFalse(data["verified"])
        self.assertFalse(data["locked"])

    def test_first_time_setup_success(self):
        """POST /api/admin/auth/password/setup initializes password and unlocks current session."""
        payload = {
            "password": "StrongSecret2026!#",
            "confirm_password": "StrongSecret2026!#",
        }
        status, _, body = self.dispatch("POST", "/api/admin/auth/password/setup", body=payload)
        self.assertEqual(status, 200)
        data = json.loads(body.decode("utf-8"))
        self.assertTrue(data["ok"])
        self.assertTrue(data["verified"])

        # Current session should now be verified
        self.assertTrue(self.admin_session.password_verified)
        self.assertTrue(self.pwd_mgr.is_configured())

        # Audit log verified
        self.mock_audit_service.log_action.assert_called_with(
            admin_id=self.admin_id,
            action="ADMIN_PASSWORD_INITIALIZED",
            details={"admin_id": self.admin_id},
        )

    def test_first_time_setup_mismatch_and_weak(self):
        """Setup rejects mismatched confirmation or weak password."""
        # Mismatch
        status, _, body = self.dispatch(
            "POST",
            "/api/admin/auth/password/setup",
            body={"password": "StrongSecret2026!#", "confirm_password": "DifferentSecret2026!#"},
        )
        self.assertEqual(status, 400)
        data = json.loads(body.decode("utf-8"))
        self.assertEqual(data["error"], "passwords_do_not_match")

        # Weak password
        status, _, body = self.dispatch(
            "POST",
            "/api/admin/auth/password/setup",
            body={"password": "weak", "confirm_password": "weak"},
        )
        self.assertEqual(status, 400)
        data = json.loads(body.decode("utf-8"))
        self.assertIn("at least 12 characters", data["message"])

    def test_setup_when_already_configured_fails(self):
        """Once configured, POST setup is rejected with already_configured."""
        self.pwd_mgr.set_initial_password("StrongSecret2026!#", "StrongSecret2026!#")
        status, _, body = self.dispatch(
            "POST",
            "/api/admin/auth/password/setup",
            body={"password": "AnotherSecret2026!#", "confirm_password": "AnotherSecret2026!#"},
        )
        self.assertEqual(status, 400)
        data = json.loads(body.decode("utf-8"))
        self.assertEqual(data["error"], "already_configured")

    def test_password_gate_blocks_protected_endpoints_when_unverified(self):
        """Protected endpoints (overview, orders, users, withdrawals) return 403 when unverified."""
        # Ensure session is not password verified
        self.assertFalse(self.admin_session.password_verified)

        protected_paths = [
            ("GET", "/api/admin/overview"),
            ("GET", "/api/admin/charts"),
            ("GET", "/api/admin/recent-activity"),
            ("GET", "/api/admin/orders"),
            ("GET", "/api/admin/users"),
            ("GET", "/api/admin/withdrawals"),
        ]
        for method, path in protected_paths:
            status, _, body = self.dispatch(method, path)
            self.assertEqual(status, 403, f"Expected 403 for unverified {path}")
            data = json.loads(body.decode("utf-8"))
            self.assertEqual(data["error"], "password_verification_required")

    def test_verification_success_unlocks_gate(self):
        """POST /api/admin/auth/password/verify with valid password marks session verified and allows access."""
        self.pwd_mgr.set_initial_password("SuperSecret2026!#", "SuperSecret2026!#")

        # Verify
        status, _, body = self.dispatch(
            "POST",
            "/api/admin/auth/password/verify",
            body={"password": "SuperSecret2026!#"},
        )
        self.assertEqual(status, 200)
        data = json.loads(body.decode("utf-8"))
        self.assertTrue(data["verified"])
        self.assertTrue(self.admin_session.password_verified)

        # Overview should now succeed (200)
        self.mock_repo.get_all_orders.return_value = []
        self.mock_repo.get_all_users.return_value = []
        self.mock_repo.get_all_withdrawals.return_value = []
        status, _, _ = self.dispatch("GET", "/api/admin/overview")
        self.assertEqual(status, 200)

    def test_verification_wrong_password_and_brute_force_lockout(self):
        """Repeated invalid passwords trigger 429 lockout at 5 attempts."""
        self.pwd_mgr.set_initial_password("SuperSecret2026!#", "SuperSecret2026!#")
        base_time = 2000.0

        # Attempts 1-4: 401 invalid_password
        for i in range(1, 5):
            status, _, body = self.dispatch(
                "POST",
                "/api/admin/auth/password/verify",
                body={"password": "WrongPassword123!"},
                now_ts=base_time + i,
            )
            self.assertEqual(status, 401, f"Attempt {i} expected 401")
            data = json.loads(body.decode("utf-8"))
            self.assertEqual(data["error"], "invalid_password")

        # Attempt 5: triggers 60s lockout -> 429
        status, _, body = self.dispatch(
            "POST",
            "/api/admin/auth/password/verify",
            body={"password": "WrongPassword123!"},
            now_ts=base_time + 5,
        )
        self.assertEqual(status, 429)
        data = json.loads(body.decode("utf-8"))
        self.assertEqual(data["error"], "rate_limited")
        self.assertEqual(data["retry_after"], 60)

        # While locked, even correct password returns 429
        status, _, body = self.dispatch(
            "POST",
            "/api/admin/auth/password/verify",
            body={"password": "SuperSecret2026!#"},
            now_ts=base_time + 10,
        )
        self.assertEqual(status, 429)

        # After cooldown passes (e.g. at +70s), correct password succeeds
        status, _, body = self.dispatch(
            "POST",
            "/api/admin/auth/password/verify",
            body={"password": "SuperSecret2026!#"},
            now_ts=base_time + 70,
        )
        self.assertEqual(status, 200)
        data = json.loads(body.decode("utf-8"))
        self.assertTrue(data["verified"])

    def test_password_change_flow_and_session_revocation(self):
        """POST /api/admin/auth/password/change updates password and revokes all other sessions."""
        self.pwd_mgr.set_initial_password("InitialSecret2026!#", "InitialSecret2026!#")

        # Create a second active session for another admin or tab
        other_token, other_sess = self.session_mgr.create_session(
            user_id=self.other_admin_id,
            user_data={"id": self.other_admin_id, "first_name": "CoAdmin"},
            password_verified=True,
        )

        # Verify second session exists before change
        self.assertIsNotNone(self.session_mgr.validate_session(other_token))

        # Attempt change with wrong current password -> 401
        status, _, body = self.dispatch(
            "POST",
            "/api/admin/auth/password/change",
            body={
                "current_password": "WrongCurrent123!",
                "new_password": "NewSecret2026!#",
                "confirm_password": "NewSecret2026!#",
            },
        )
        self.assertEqual(status, 401)
        data = json.loads(body.decode("utf-8"))
        self.assertEqual(data["error"], "incorrect_current_password")

        # Attempt change with reused password -> 400
        status, _, body = self.dispatch(
            "POST",
            "/api/admin/auth/password/change",
            body={
                "current_password": "InitialSecret2026!#",
                "new_password": "InitialSecret2026!#",
                "confirm_password": "InitialSecret2026!#",
            },
        )
        self.assertEqual(status, 400)
        data = json.loads(body.decode("utf-8"))
        self.assertEqual(data["error"], "password_reuse_not_allowed")

        # Valid password change
        status, _, body = self.dispatch(
            "POST",
            "/api/admin/auth/password/change",
            body={
                "current_password": "InitialSecret2026!#",
                "new_password": "NewBrandSecure2026!#",
                "confirm_password": "NewBrandSecure2026!#",
            },
        )
        self.assertEqual(status, 200)
        data = json.loads(body.decode("utf-8"))
        self.assertTrue(data["ok"])

        # Current session remains active and verified
        self.assertIsNotNone(self.session_mgr.validate_session(self.admin_token))
        self.assertTrue(self.admin_session.password_verified)

        # Other session was revoked!
        self.assertIsNone(self.session_mgr.validate_session(other_token))

        # New password can verify, old cannot
        self.assertTrue(self.pwd_mgr.verify_password("NewBrandSecure2026!#"))
        self.assertFalse(self.pwd_mgr.verify_password("InitialSecret2026!#"))


if __name__ == "__main__":
    unittest.main()
