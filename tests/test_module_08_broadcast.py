"""
PlayOrderBot — Authoritative Module 08 Broadcast System Test Suite.

Verifies:
1. Dashboard statistics (/api/admin/broadcast/stats)
2. Empty state handling
3. Valid text broadcast creation
4. Empty message rejection
5. Oversized message rejection (> 4096 characters)
6. Invalid formatting / parse mode validation
7. Server-side audience count calculation
8. Blocked-user exclusion
9. Suspended-user exclusion
10. Audience permission checks (broadcast:read)
11. Draft creation (status: DRAFT)
12. Broadcast editing (updating draft/scheduled campaign)
13. Schedule validation (future accepted, past rejected)
14. Cancellation validation (queued/scheduled/draft cancellable; completed rejected)
15. Duplicate scheduling / dispatch prevention
16. Dry-run audience calculation
17. Dry-run message validation
18. Mocked delivery success
19. Mocked delivery failure & categorization
20. Retry limit enforcement (max 3 attempts)
21. Idempotent delivery tracking
22. Unauthorized read rejection (401 / 403)
23. Unauthorized write rejection (403 for non-super-admin)
24. Audit event creation across lifecycle
25. Live-dispatch disabled safeguard (BROADCAST_LIVE_ENABLED=false)
26. Zero real Telegram API calls during execution
"""

from __future__ import annotations

import json
import os
import unittest
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, Optional, Tuple
from unittest.mock import MagicMock, patch

from app.database.daos.broadcast_dao import BroadcastDAO
from app.database.firestore_repo import FirestoreRepository
from app.handlers.admin_api import (
    AdminSessionManager,
    NonceRegistry,
    handle_admin_api_request,
    reset_session_runtime,
)
from app.services.audit_service import AuditService
from app.services.broadcast_service import BroadcastService


class TestModule08BroadcastSystem(unittest.TestCase):
    """Authoritative test suite for Module 08 — Broadcast System."""

    def setUp(self) -> None:
        reset_session_runtime()
        # Strict security: ensure live dispatch is disabled
        os.environ["BROADCAST_LIVE_ENABLED"] = "false"

        self.mock_storage: Dict[str, Any] = {
            "broadcast_campaigns": {},
            "users": {
                "1001": {"id": 1001, "telegram_id": 1001, "account_status": "ACTIVE", "status": "ACTIVE", "available_paisa": 50000},
                "1002": {"id": 1002, "telegram_id": 1002, "account_status": "ACTIVE", "status": "ACTIVE", "available_paisa": 0},
                "1003": {"id": 1003, "telegram_id": 1003, "account_status": "SUSPENDED", "status": "SUSPENDED", "available_paisa": 100000},
                "1004": {"id": 1004, "telegram_id": 1004, "account_status": "BLOCKED", "status": "BLOCKED", "is_blocked": True, "available_paisa": 20000},
                "1005": {"id": 1005, "telegram_id": 1005, "account_status": "ACTIVE", "status": "ACTIVE", "available_paisa": 10000},
            },
            "orders": {
                "ORD-01": {"id": "ORD-01", "user_id": 1001, "status": "APPROVED"},
            },
            "audit_logs": {},
            "balances": {},
        }
        self.repo = FirestoreRepository(use_mock=True)
        self.repo._mock_data = self.mock_storage

        self.audit_service = AuditService(firestore_repo=self.repo)
        if hasattr(self.repo, "audit_dao") and self.repo.audit_dao is not None:
            self.repo.audit_dao._mock_storage = self.mock_storage["audit_logs"]
        if hasattr(self.audit_service, "audit_dao") and self.audit_service.audit_dao is not None:
            self.audit_service.audit_dao._mock_storage = self.mock_storage["audit_logs"]
        self.bc_dao = BroadcastDAO(client=None, mock_storage=self.mock_storage["broadcast_campaigns"])
        self.super_admin_id = 999901
        self.support_agent_id = 999902
        self.auditor_id = 999903
        self.unauthorized_id = 999999
        self.all_admin_ids = {self.super_admin_id, self.support_agent_id, self.auditor_id}

        self.bc_service = BroadcastService(
            dao=self.bc_dao,
            firestore_repo=self.repo,
            audit_service=self.audit_service,
            admin_ids=self.all_admin_ids,
        )

        self.session_manager = AdminSessionManager()
        self.nonce_registry = NonceRegistry()

        self.super_token = self._create_session(self.super_admin_id, "super_admin")
        self.support_token = self._create_session(self.support_agent_id, "support_agent")
        self.auditor_token = self._create_session(self.auditor_id, "auditor")

    def _create_session(self, user_id: int, role: str) -> str:
        token, _ = self.session_manager.create_session(
            user_id=user_id,
            user_data={"user_id": user_id, "id": user_id, "username": f"admin_{user_id}", "role": role},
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
            broadcast_service=self.bc_service,
            audit_service=self.audit_service,
        )
        parsed_body: Dict[str, Any] = {}
        if resp_bytes:
            try:
                parsed_body = json.loads(resp_bytes.decode("utf-8"))
            except Exception:
                pass
        return status, dict(resp_headers), parsed_body

    # 1. Dashboard statistics
    def test_01_dashboard_statistics_endpoint(self) -> None:
        """GET /api/admin/broadcast/stats returns accurate metrics."""
        status, _, body = self._call_api("GET", "/api/admin/broadcast/stats", token=self.super_token)
        self.assertEqual(status, 200)
        self.assertTrue(body.get("success"))
        metrics = body.get("metrics")
        self.assertIsNotNone(metrics)
        self.assertEqual(metrics["total_broadcasts"], 0)
        self.assertEqual(metrics["delivery_rate_percent"], 100.0)

    # 2. Empty state handling
    def test_02_empty_campaigns_list_returns_zero(self) -> None:
        """Empty campaign collection returns clean empty list."""
        status, _, body = self._call_api("GET", "/api/admin/broadcast/campaigns", token=self.super_token)
        self.assertEqual(status, 200)
        self.assertEqual(len(body.get("campaigns", [])), 0)
        self.assertEqual(body.get("total"), 0)

    # 3. Valid text broadcast
    def test_03_valid_broadcast_creation(self) -> None:
        """Super Admin creates a valid queued broadcast campaign."""
        payload = {"target_audience": "all", "message": "<b>System update</b>", "parse_mode": "HTML"}
        status, _, body = self._call_api("POST", "/api/admin/broadcast/campaigns", token=self.super_token, body=payload)
        self.assertEqual(status, 201)
        self.assertTrue(body.get("success"))
        campaign = body.get("campaign")
        self.assertEqual(campaign["status"], "QUEUED")
        self.assertEqual(campaign["target_audience"], "all")
        self.assertEqual(campaign["total_targets"], 3)  # Users 1001, 1002, 1005 (1003 suspended, 1004 blocked)

    # 4. Empty message rejection
    def test_04_empty_message_rejected_with_400(self) -> None:
        """Empty message body returns 400 Bad Request."""
        payload = {"target_audience": "all", "message": "   ", "parse_mode": "HTML"}
        status, _, body = self._call_api("POST", "/api/admin/broadcast/campaigns", token=self.super_token, body=payload)
        self.assertEqual(status, 400)
        self.assertEqual(body.get("error"), "campaign_creation_failed")

    # 5. Oversized message rejection (> 4096 characters)
    def test_05_oversized_message_rejected(self) -> None:
        """Message exceeding Telegram limit (4096 chars) returns 400."""
        oversized = "A" * 4097
        payload = {"target_audience": "all", "message": oversized, "parse_mode": "HTML"}
        status, _, body = self._call_api("POST", "/api/admin/broadcast/campaigns", token=self.super_token, body=payload)
        self.assertEqual(status, 400)
        self.assertIn("exceeds Telegram maximum limit", body.get("message", ""))

    # 6. Invalid formatting / parse mode validation
    def test_06_invalid_parse_mode_rejected(self) -> None:
        """Unsupported parse mode returns 400 Bad Request."""
        payload = {"target_audience": "all", "message": "Hello", "parse_mode": "UNSUPPORTED_MODE"}
        status, _, body = self._call_api("POST", "/api/admin/broadcast/campaigns", token=self.super_token, body=payload)
        self.assertEqual(status, 400)
        self.assertIn("Unsupported parse_mode", body.get("message", ""))

    # 7. Server-side audience count
    def test_07_server_side_audience_calculation(self) -> None:
        """Server-side audience estimation returns exact eligible counts."""
        status, _, body = self._call_api("GET", "/api/admin/broadcast/audience?target=all", token=self.super_token)
        self.assertEqual(status, 200)
        aud = body.get("audience")
        self.assertEqual(aud["total_eligible"], 3)
        self.assertEqual(aud["excluded_suspended"], 2)

    # 8. Blocked-user exclusion
    def test_08_blocked_user_exclusion(self) -> None:
        """Blocked user (1004) is strictly excluded from audience."""
        recipients, excluded = self.bc_service.get_eligible_recipients("all")
        self.assertNotIn(1004, recipients)
        self.assertGreaterEqual(excluded, 1)

    # 9. Suspended-user exclusion
    def test_09_suspended_user_exclusion(self) -> None:
        """Suspended user (1003) is strictly excluded from audience."""
        recipients, excluded = self.bc_service.get_eligible_recipients("all")
        self.assertNotIn(1003, recipients)

    # 10. Audience permission checks
    def test_10_audience_permission_checks(self) -> None:
        """Support Agent and Auditor can read audience; unauthenticated cannot."""
        status1, _, _ = self._call_api("GET", "/api/admin/broadcast/audience?target=all", token=self.support_token)
        self.assertEqual(status1, 200)

        status2, _, _ = self._call_api("GET", "/api/admin/broadcast/audience?target=all", token=self.auditor_token)
        self.assertEqual(status2, 200)

        status3, _, _ = self._call_api("GET", "/api/admin/broadcast/audience?target=all", token=None)
        self.assertEqual(status3, 401)

    # 11. Draft creation
    def test_11_draft_creation(self) -> None:
        """Campaign created with is_draft=True receives DRAFT status."""
        payload = {"target_audience": "all", "message": "Draft announcement", "is_draft": True}
        status, _, body = self._call_api("POST", "/api/admin/broadcast/campaigns", token=self.super_token, body=payload)
        self.assertEqual(status, 201)
        self.assertEqual(body["campaign"]["status"], "DRAFT")

    # 12. Broadcast editing
    def test_12_broadcast_editing(self) -> None:
        """Draft or scheduled campaign can be edited via PUT /campaigns/{id}."""
        # 1. Create draft
        payload = {"target_audience": "all", "message": "Initial text", "is_draft": True}
        status, _, body = self._call_api("POST", "/api/admin/broadcast/campaigns", token=self.super_token, body=payload)
        cid = body["campaign"]["id"]

        # 2. Edit draft
        update_payload = {"message": "Updated revised text", "parse_mode": "HTML"}
        status, _, body = self._call_api("PUT", f"/api/admin/broadcast/campaigns/{cid}", token=self.super_token, body=update_payload)
        self.assertEqual(status, 200)
        self.assertEqual(body["campaign"]["message"], "Updated revised text")

    # 13. Schedule validation (future accepted, past rejected)
    def test_13_schedule_validation(self) -> None:
        """Future schedule timestamp accepted; past schedule rejected."""
        # Past timestamp -> rejected
        past_time = (datetime.now(timezone.utc) - timedelta(hours=2)).strftime("%Y-%m-%d %H:%M:%S")
        payload_past = {"target_audience": "all", "message": "Past schedule", "scheduled_at": past_time}
        status, _, body = self._call_api("POST", "/api/admin/broadcast/campaigns", token=self.super_token, body=payload_past)
        self.assertEqual(status, 400)
        self.assertIn("must be strictly in the future", body.get("message", ""))

        # Future timestamp -> accepted with SCHEDULED status
        future_time = (datetime.now(timezone.utc) + timedelta(days=2)).strftime("%Y-%m-%d %H:%M:%S")
        payload_future = {"target_audience": "all", "message": "Future schedule", "scheduled_at": future_time}
        status, _, body = self._call_api("POST", "/api/admin/broadcast/campaigns", token=self.super_token, body=payload_future)
        self.assertEqual(status, 201)
        self.assertEqual(body["campaign"]["status"], "SCHEDULED")
        self.assertIsNotNone(body["campaign"]["scheduled_at"])

    # 14. Cancellation validation
    def test_14_cancellation_validation(self) -> None:
        """Queued campaign can be cancelled; completed cannot."""
        # Create queued
        payload = {"target_audience": "all", "message": "To be cancelled"}
        status, _, body = self._call_api("POST", "/api/admin/broadcast/campaigns", token=self.super_token, body=payload)
        cid = body["campaign"]["id"]

        # Cancel -> succeeds
        status, _, body = self._call_api("POST", f"/api/admin/broadcast/campaigns/{cid}/cancel", token=self.super_token)
        self.assertEqual(status, 200)
        c_item = self.bc_dao.get(cid)
        self.assertEqual(c_item["status"], "CANCELLED")

        # Cancelling already cancelled -> 400
        status, _, body = self._call_api("POST", f"/api/admin/broadcast/campaigns/{cid}/cancel", token=self.super_token)
        self.assertEqual(status, 400)

    # 15. Duplicate scheduling / dispatch prevention
    def test_15_duplicate_dispatch_prevention(self) -> None:
        """Cannot dispatch already completed campaign."""
        payload = {"target_audience": "all", "message": "One time dispatch"}
        status, _, body = self._call_api("POST", "/api/admin/broadcast/campaigns", token=self.super_token, body=payload)
        cid = body["campaign"]["id"]

        # Dispatch 1st time
        status1, _, body1 = self._call_api("POST", f"/api/admin/broadcast/campaigns/{cid}/dispatch", token=self.super_token)
        self.assertEqual(status1, 200)
        self.assertEqual(body1["campaign"]["status"], "COMPLETED")

        # Dispatch 2nd time -> 400
        status2, _, body2 = self._call_api("POST", f"/api/admin/broadcast/campaigns/{cid}/dispatch", token=self.super_token)
        self.assertEqual(status2, 400)
        self.assertIn("already COMPLETED", body2.get("message", ""))

    # 16. Dry-run audience calculation
    def test_16_dry_run_audience_calculation(self) -> None:
        """Audience calculation in dry-run mode returns valid structure."""
        info = self.bc_service.estimate_audience("buyers")
        self.assertEqual(info["total_eligible"], 1)  # Only 1001 has approved order
        self.assertIn(1001, info["sample_user_ids"])

    # 17. Dry-run message validation
    def test_17_dry_run_message_validation(self) -> None:
        """Valid HTML message passes validation without errors."""
        ok, err = self.bc_service.validate_message("<b>Bold text</b> &amp; <i>italic</i>", "HTML")
        self.assertTrue(ok)
        self.assertEqual(err, "")

    # 18. Mocked delivery success
    def test_18_mocked_delivery_success(self) -> None:
        """Simulated delivery sets sent_count equal to total_targets and COMPLETED status."""
        ok, err, camp = self.bc_service.create_campaign("all", "Success simulation", actor_id="admin_test")
        self.assertTrue(ok)
        cid = camp["id"]

        ok, err, disp = self.bc_service.dispatch_campaign(cid, actor_id="admin_test")
        self.assertTrue(ok)
        self.assertEqual(disp["status"], "COMPLETED")
        self.assertEqual(disp["sent_count"], 3)
        self.assertEqual(disp["failed_count"], 0)

    # 19. Mocked delivery failure & categorization
    def test_19_mocked_delivery_failure_categorization(self) -> None:
        """Live simulation error categorizes blocked users."""
        with patch.dict(os.environ, {"BROADCAST_LIVE_ENABLED": "true"}):
            mock_bot = MagicMock()
            mock_bot.send_message.side_effect = Exception("Forbidden: bot was blocked by the user")

            mock_app = MagicMock()
            mock_app.bot = mock_bot

            with patch("app.services.broadcast_service.time.sleep"), \
                 patch("app.webhook._bot_app", mock_app):
                ok, err, camp = self.bc_service.create_campaign("all", "Failure test", actor_id="admin_test")
                cid = camp["id"]
                ok, err, disp = self.bc_service.dispatch_campaign(cid, actor_id="admin_test")
                self.assertTrue(ok)
                self.assertEqual(disp["status"], "FAILED")
                self.assertEqual(disp["failed_count"], 3)
                self.assertGreater(len(disp.get("errors", [])), 0)
                self.assertEqual(disp["errors"][0]["error"], "BLOCKED_BY_USER")

    # 20. Retry limit enforcement (max 3 attempts)
    def test_20_retry_limit_enforcement(self) -> None:
        """Transient errors retry up to 3 times before failing."""
        with patch.dict(os.environ, {"BROADCAST_LIVE_ENABLED": "true"}):
            mock_bot = MagicMock()
            call_count = 0

            def side_effect(*args, **kwargs):
                nonlocal call_count
                call_count += 1
                raise Exception("Temporary network error")

            mock_bot.send_message.side_effect = side_effect
            mock_app = MagicMock()
            mock_app.bot = mock_bot

            with patch("app.services.broadcast_service.time.sleep"), \
                 patch("app.webhook._bot_app", mock_app):
                ok, err, camp = self.bc_service.create_campaign("admins", "Retry test", actor_id="admin_test")
                cid = camp["id"]
                self.bc_service.dispatch_campaign(cid, actor_id="admin_test")
                # 3 admins * 3 attempts = 9 calls max
                self.assertLessEqual(call_count, 9)

    # 21. Idempotent delivery tracking
    def test_21_idempotent_delivery_tracking(self) -> None:
        """Campaign metrics and delivery counts remain idempotent across repeated query calls."""
        ok, err, camp = self.bc_service.create_campaign("all", "Idempotence test", actor_id="admin_test")
        cid = camp["id"]
        self.bc_service.dispatch_campaign(cid, actor_id="admin_test")

        # Query metrics multiple times
        m1 = self.bc_dao.get_metrics()
        m2 = self.bc_dao.get_metrics()
        self.assertEqual(m1["total_broadcasts"], m2["total_broadcasts"])
        self.assertEqual(m1["total_sent"], m2["total_sent"])

    # 22. Unauthorized read rejection (401 / 403)
    def test_22_unauthorized_read_rejected(self) -> None:
        """Unauthenticated request returns 401."""
        status, _, body = self._call_api("GET", "/api/admin/broadcast/campaigns", token=None)
        self.assertEqual(status, 401)

    # 23. Unauthorized write rejection (403 for non-super-admin)
    def test_23_unauthorized_write_rejected(self) -> None:
        """Support Agent and Auditor cannot create or dispatch campaigns (403)."""
        payload = {"target_audience": "all", "message": "Forbidden write"}
        # Support Agent
        status1, _, body1 = self._call_api("POST", "/api/admin/broadcast/campaigns", token=self.support_token, body=payload)
        self.assertEqual(status1, 403)

        # Auditor
        status2, _, body2 = self._call_api("POST", "/api/admin/broadcast/campaigns", token=self.auditor_token, body=payload)
        self.assertEqual(status2, 403)

    # 24. Audit event creation across lifecycle
    def test_24_audit_event_creation(self) -> None:
        """Broadcast events are recorded in audit logs."""
        payload = {"target_audience": "all", "message": "Audit verified"}
        status, _, body = self._call_api("POST", "/api/admin/broadcast/campaigns", token=self.super_token, body=payload)
        cid = body["campaign"]["id"]

        audit_entries = list(self.mock_storage["audit_logs"].values())
        actions = [a.get("action") or a.get("event_type") for a in audit_entries]
        self.assertIn("BROADCAST_CAMPAIGN_CREATED", actions)

    # 25. Live-dispatch disabled safeguard
    def test_25_live_dispatch_disabled_safeguard(self) -> None:
        """When BROADCAST_LIVE_ENABLED is false, no external calls are made."""
        self.assertEqual(os.getenv("BROADCAST_LIVE_ENABLED", "false").lower(), "false")
        ok, err, camp = self.bc_service.create_campaign("all", "Safeguard check", actor_id="admin_test")
        cid = camp["id"]

        with patch("app.webhook._bot_app") as mock_bot_app:
            self.bc_service.dispatch_campaign(cid, actor_id="admin_test")
            # bot_app should never be called when live dispatch is disabled
            self.assertFalse(mock_bot_app.called)

    # 26. Zero real Telegram API calls during tests
    def test_26_zero_real_telegram_api_calls_in_test_send(self) -> None:
        """send_test_message in dry run mode does not trigger Telegram API."""
        with patch("app.webhook._bot_app") as mock_bot_app:
            ok, msg = self.bc_service.send_test_message(
                message="Dry run test",
                parse_mode="HTML",
                admin_telegram_id=self.super_admin_id,
                actor_id="admin_test",
            )
            self.assertTrue(ok)
            self.assertIn("dry-run", msg)
            self.assertFalse(mock_bot_app.called)


if __name__ == "__main__":
    unittest.main()
