"""
PlayOrderBot — Unit & Integration Test Suite for User Details Inspector Bugfix.

Tests verification of:
1. Resilient user ID normalization across Firestore documents and repository layers.
2. list_users_paginated populating canonical user_id, id, and telegram_id even if raw document is sparse.
3. GET /api/admin/users endpoint returns normalized user_id on all items.
4. GET /api/admin/users/{user_id}/full-profile resolves user profile correctly.
5. GET /api/admin/users/undefined/full-profile returns 400 invalid_user_id.
6. Missing user returns 404 user_not_found.
7. Role-based access control (RBAC) enforced on full-profile endpoint.
"""

import json
import unittest
from unittest.mock import patch

from app.database.firestore_repo import FirestoreRepository
from app.handlers.admin_api import (
    handle_admin_api_request,
    AdminSessionManager,
    NonceRegistry,
    reset_session_runtime,
)
from app.services.user_service import UserService


class TestUserDetailsInspectorBugfix(unittest.TestCase):

    def setUp(self):
        reset_session_runtime()
        self.session_mgr = AdminSessionManager()
        self.nonce_reg = NonceRegistry()

        self.admin_id = 99887766
        self.restricted_id = 44556677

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

        # Session for restricted guest (no users:read)
        raw_restricted_token, self.restricted_session = self.session_mgr.create_session(
            self.restricted_id,
            user_data={"id": self.restricted_id, "role": "guest", "first_name": "Guest"},
            password_verified=True,
        )
        self.restricted_headers = {
            "authorization": f"Bearer {raw_restricted_token}",
            "x-requested-with": "XMLHttpRequest",
            "content-type": "application/json",
        }

        self.repo = FirestoreRepository(use_mock=True)
        self.user_service = UserService(firestore_repo=self.repo)

        # Seed test users in mock database with various field configurations
        with self.repo._mock_lock:
            self.repo._mock_data["users"].clear()
            self.repo._mock_data["balances"].clear()
            self.repo._mock_data["users"].update({
                # Doc 1: Only has telegram_id, no user_id or id
                "10001": {
                    "telegram_id": 10001,
                    "first_name": "Alice",
                    "username": "alice_test",
                    "status": "ACTIVE",
                    "created_at": "2026-01-01T00:00:00Z",
                },
                # Doc 2: Has telegram: prefix key in mock store
                "telegram:10002": {
                    "first_name": "Bob",
                    "username": "bob_test",
                    "status": "ACTIVE",
                    "created_at": "2026-01-02T00:00:00Z",
                },
                # Doc 3: Only has id
                "10003": {
                    "id": 10003,
                    "first_name": "Charlie",
                    "username": "charlie_test",
                    "status": "SUSPENDED",
                    "created_at": "2026-01-03T00:00:00Z",
                },
            })
            self.repo._mock_data["balances"].update({
                "10001": {
                    "available_paisa": 50000,
                    "reserved_paisa": 10000,
                    "lifetime_paid_paisa": 20000,
                    "lifetime_earned_paisa": 70000,
                },
                "10002": {
                    "available_paisa": 25000,
                    "reserved_paisa": 0,
                    "lifetime_paid_paisa": 5000,
                    "lifetime_earned_paisa": 30000,
                },
                "10003": {
                    "available_paisa": 0,
                    "reserved_paisa": 0,
                    "lifetime_paid_paisa": 0,
                    "lifetime_earned_paisa": 0,
                },
            })

    def dispatch(self, method: str, path: str, headers: dict = None, body: dict = None):
        """Helper to invoke handle_admin_api_request with isolated mock services."""
        hdrs = dict(self.admin_headers if headers is None else headers)
        body_bytes = json.dumps(body).encode("utf-8") if body is not None else b""
        authorized_ids = {self.admin_id, self.restricted_id}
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
            )

    def test_list_users_paginated_normalizes_user_identifiers(self):
        """Verify list_users_paginated always injects user_id, id, and telegram_id as int."""
        users, total = self.repo.list_users_paginated(limit=10, offset=0)
        self.assertGreaterEqual(total, 3)
        user_ids = {u["user_id"] for u in users}
        self.assertIn(10001, user_ids)
        self.assertIn(10002, user_ids)
        self.assertIn(10003, user_ids)

        for u in users:
            self.assertIn("user_id", u)
            self.assertIn("id", u)
            self.assertIn("telegram_id", u)
            self.assertIsInstance(u["user_id"], int)
            self.assertEqual(u["user_id"], u["id"])
            self.assertEqual(u["user_id"], u["telegram_id"])

    def test_get_user_by_telegram_id_resilience(self):
        """Verify get_user_by_telegram_id finds doc by numeric id or telegram: prefix."""
        # By numeric id
        u1 = self.repo.get_user_by_telegram_id(10001)
        self.assertIsNotNone(u1)
        self.assertEqual(u1["first_name"], "Alice")
        self.assertEqual(u1["user_id"], 10001)

        # By telegram: key
        u2 = self.repo.get_user_by_telegram_id(10002)
        self.assertIsNotNone(u2)
        self.assertEqual(u2["first_name"], "Bob")
        self.assertEqual(u2["user_id"], 10002)

        # By numeric id from id field
        u3 = self.repo.get_user_by_telegram_id(10003)
        self.assertIsNotNone(u3)
        self.assertEqual(u3["first_name"], "Charlie")
        self.assertEqual(u3["user_id"], 10003)

    def test_admin_api_list_users_response_includes_user_id(self):
        """Verify GET /api/admin/users response contracts contain user_id, id, telegram_id."""
        status_code, _, body = self.dispatch("GET", "/api/admin/users")
        self.assertEqual(status_code, 200)
        data = json.loads(body.decode("utf-8"))
        self.assertTrue(data.get("success"))
        users = data.get("users", [])
        self.assertGreaterEqual(len(users), 3)

        for u in users:
            self.assertIn("user_id", u)
            self.assertIsNotNone(u["user_id"])
            self.assertIn("id", u)
            self.assertIn("telegram_id", u)
            self.assertEqual(u["user_id"], u["id"])

    def test_admin_api_get_full_profile_success(self):
        """Verify GET /api/admin/users/10001/full-profile retrieves canonical profile."""
        status_code, _, body = self.dispatch("GET", "/api/admin/users/10001/full-profile")
        self.assertEqual(status_code, 200)
        data = json.loads(body.decode("utf-8"))
        self.assertTrue(data.get("success"))
        profile = data.get("profile")
        self.assertIsNotNone(profile)
        self.assertEqual(profile["user_id"], 10001)
        self.assertEqual(profile["first_name"], "Alice")
        self.assertEqual(profile["status"], "ACTIVE")
        self.assertEqual(profile["available_bdt"], 500.0)

    def test_admin_api_get_full_profile_invalid_id_returns_400(self):
        """Verify GET /api/admin/users/undefined/full-profile returns 400 invalid_user_id."""
        status_code, _, body = self.dispatch("GET", "/api/admin/users/undefined/full-profile")
        self.assertEqual(status_code, 400)
        data = json.loads(body.decode("utf-8"))
        self.assertFalse(data.get("success"))
        self.assertEqual(data.get("error"), "invalid_user_id")

    def test_admin_api_get_full_profile_nonexistent_returns_404(self):
        """Verify GET /api/admin/users/999999/full-profile returns 404 user_not_found."""
        status_code, _, body = self.dispatch("GET", "/api/admin/users/999999/full-profile")
        self.assertEqual(status_code, 404)
        data = json.loads(body.decode("utf-8"))
        self.assertFalse(data.get("success"))
        self.assertEqual(data.get("error"), "user_not_found")

    def test_admin_api_get_full_profile_rbac_enforcement(self):
        """Verify GET /api/admin/users/10001/full-profile requires users:read permission."""
        status_code, _, body = self.dispatch("GET", "/api/admin/users/10001/full-profile", headers=self.restricted_headers)
        self.assertEqual(status_code, 403)
        data = json.loads(body.decode("utf-8"))
        self.assertFalse(data.get("success"))
        self.assertEqual(data.get("error"), "permission_denied")


if __name__ == "__main__":
    unittest.main()
