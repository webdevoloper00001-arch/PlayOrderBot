"""
Tests for Phase 1 Critical Fixes:
1. Dashboard Financial Metric Accuracy (Confirmed Order Volume vs Withdrawal Disbursements).
2. Operational WAU / DAU Calculation (Distinct users in 7d vs 24h rolling windows).
3. Volume Chart Series Isolation (No cross-copying of disbursements into order volume).
4. Orders Field Normalization (submission_status vs status aliasing and reward_amount_bdt normalization).
5. Minimum Withdrawal UI / Backend consistency (300 BDT / 30000 paisa).
"""

from datetime import datetime, timezone, timedelta
from decimal import Decimal
import json
import unittest
from unittest.mock import MagicMock, patch

from app.handlers.admin_api import (
    AdminSessionManager,
    NonceRegistry,
    handle_admin_api_request,
    reset_session_runtime,
)
from app.services.admin_dashboard_service import (
    clear_dashboard_cache,
    AdminDashboardService,
)
from app.services.settings_service import SettingsService
import config


class TestPhase1CriticalFixes(unittest.TestCase):
    """Regression test suite for Phase 1 Critical Fixes."""

    def setUp(self):
        reset_session_runtime()
        clear_dashboard_cache()

        self.admin_id = 99887766
        self.bot_token = "123456:ABC-DEF1234ghIkl-zyx57W2v1u123ew11"

        self.session_mgr = AdminSessionManager()
        self.nonce_reg = NonceRegistry()

        # Create valid admin token
        raw_token, self.admin_session = self.session_mgr.create_session(
            user_id=self.admin_id,
            user_data={"id": self.admin_id, "first_name": "SuperAdmin", "username": "admin_boss"},
            password_verified=True,
        )
        self.admin_token = raw_token
        self.auth_headers = {
            "Authorization": f"Bearer {self.admin_token}",
            "Content-Type": "application/json",
        }

        # Mock Services & Repo
        self.mock_repo = MagicMock()
        self.mock_order_service = MagicMock()
        self.mock_payout_service = MagicMock()
        self.mock_user_service = MagicMock()
        self.mock_audit_service = MagicMock()
        self.mock_settings_service = MagicMock()

        # Defaults
        self.mock_repo.get_user_by_telegram_id.return_value = None
        self.mock_repo.get_user.return_value = None
        self.mock_repo.get_all_users.return_value = []
        self.mock_repo.get_all_orders.return_value = []
        self.mock_repo.get_all_withdrawals.return_value = []
        self.mock_repo.get_all_balances.return_value = []
        self.mock_order_service.get_now.return_value = datetime.now(timezone.utc)

    def tearDown(self):
        reset_session_runtime()
        clear_dashboard_cache()

    def dispatch(self, method: str, path: str, headers: dict = None, body: dict = None):
        """Helper to invoke handle_admin_api_request with configured mocks."""
        h = headers if headers is not None else self.auth_headers
        body_bytes = json.dumps(body).encode("utf-8") if body is not None else b""
        return handle_admin_api_request(
            method=method,
            path=path,
            headers=h,
            body_bytes=body_bytes,
            bot_token=self.bot_token,
            admin_ids={self.admin_id},
            session_manager=self.session_mgr,
            nonce_registry=self.nonce_reg,
            firestore_repo=self.mock_repo,
            order_service=self.mock_order_service,
            payout_service=self.mock_payout_service,
            user_service=self.mock_user_service,
            audit_service=self.mock_audit_service,
            settings_service=self.mock_settings_service,
        )

    # -------------------------------------------------------------------------
    # TEST 1: Dashboard Financial Accuracy (Order Volume vs Disbursements)
    # -------------------------------------------------------------------------
    def test_dashboard_confirmed_order_volume_isolated_from_payouts(self):
        """
        Confirmed Order Volume MUST sum approved order rewards, NOT withdrawal disbursements.
        Withdrawal payouts must remain isolated in separate disbursement metrics.
        """
        now = datetime.now(timezone.utc)
        today_iso = now.isoformat()

        # Seed mock orders:
        # ORD-1: Approved, reward = 120.00 BDT
        # ORD-2: Approved, reward = 250.00 BDT (25000 minor)
        # ORD-3: Pending Review, reward = 100.00 BDT (should NOT count in confirmed volume)
        # ORD-4: Rejected, reward = 50.00 BDT (should NOT count in confirmed volume)
        self.mock_repo.get_all_orders.return_value = [
            {"order_code": "ORD-1", "user_id": 101, "submission_status": "APPROVED", "reward_amount_bdt": 120.0, "created_at": today_iso},
            {"order_code": "ORD-2", "user_id": 102, "submission_status": "APPROVED", "reward_amount_minor": 25000, "created_at": today_iso},
            {"order_code": "ORD-3", "user_id": 103, "submission_status": "PENDING_REVIEW", "reward_amount_bdt": 100.0, "created_at": today_iso},
            {"order_code": "ORD-4", "user_id": 104, "submission_status": "REJECTED", "reward_amount_bdt": 50.0, "created_at": today_iso},
        ]

        # Seed mock withdrawals:
        # WTH-1: Paid, amount = 5,000.00 BDT (500000 paisa)
        # WTH-2: Requested (Pending), amount = 1,200.00 BDT (120000 paisa)
        self.mock_repo.get_all_withdrawals.return_value = [
            {"payout_code": "WTH-1", "user_id": 101, "amount_minor": 500000, "status": "PAID", "reviewed_at": today_iso},
            {"payout_code": "WTH-2", "user_id": 102, "amount_minor": 120000, "status": "REQUESTED", "created_at": today_iso},
        ]

        self.mock_repo.get_all_users.return_value = [
            {"user_id": 101, "status": "ACTIVE"},
            {"user_id": 102, "status": "ACTIVE"},
            {"user_id": 103, "status": "ACTIVE"},
            {"user_id": 104, "status": "ACTIVE"},
        ]
        self.mock_repo.get_all_balances.return_value = [
            {"user_id": 101, "available_paisa": 50000, "reserved_paisa": 0},
            {"user_id": 102, "balance_minor": 30000, "pending_minor": 120000},
        ]

        status, _, body = self.dispatch("GET", "/api/admin/overview?period=today")
        self.assertEqual(status, 200)
        data = json.loads(body.decode("utf-8"))
        ov = data["overview"]

        # Confirmed order volume must be 120.0 + 250.0 = 370.0 BDT
        self.assertEqual(ov["confirmed_volume_bdt"], 370.0)
        self.assertEqual(ov["total_volume_bdt"], 370.0)

        # Withdrawal payouts must be isolated at 5000.0 BDT, NOT reported as order volume
        self.assertEqual(ov["total_withdrawn_bdt"], 5000.0)
        self.assertEqual(ov["period_withdrawn_bdt"], 5000.0)

        # Pending payouts must accurately sum pending withdrawal requests: 1200.0 BDT
        self.assertEqual(ov["pending_payouts_count"], 1)
        self.assertEqual(ov["pending_payouts_bdt"], 1200.0)

        # Vault balance must include both available_paisa and balance_minor
        # 500 + 300 = 800 available, 1200 reserved => 2000 total
        self.assertEqual(ov["total_user_balances_bdt"], 2000.0)

    # -------------------------------------------------------------------------
    # TEST 2: Distinct WAU vs DAU Calculation
    # -------------------------------------------------------------------------
    def test_distinct_wau_and_dau_calculation(self):
        """
        DAU must reflect distinct users submitting orders in last 24h.
        WAU must reflect distinct users submitting orders in last 7d.
        WAU must NOT be a hardcoded duplicate of DAU.
        """
        now = datetime.now(timezone.utc)
        today_iso = now.isoformat()
        two_days_ago_iso = (now - timedelta(days=2)).isoformat()
        four_days_ago_iso = (now - timedelta(days=4)).isoformat()
        ten_days_ago_iso = (now - timedelta(days=10)).isoformat()

        # Seed orders across various days:
        # User 201: submitted today
        # User 202: submitted today
        # User 203: submitted 2 days ago (in WAU, NOT in DAU)
        # User 204: submitted 4 days ago (in WAU, NOT in DAU)
        # User 205: submitted 10 days ago (neither in DAU nor in WAU)
        self.mock_repo.get_all_orders.return_value = [
            {"order_code": "O-1", "user_id": 201, "submission_status": "APPROVED", "created_at": today_iso},
            {"order_code": "O-2", "user_id": 201, "submission_status": "APPROVED", "created_at": today_iso},
            {"order_code": "O-3", "user_id": 202, "submission_status": "PENDING_REVIEW", "created_at": today_iso},
            {"order_code": "O-4", "user_id": 203, "submission_status": "APPROVED", "created_at": two_days_ago_iso},
            {"order_code": "O-5", "user_id": 204, "submission_status": "REJECTED", "created_at": four_days_ago_iso},
            {"order_code": "O-6", "user_id": 205, "submission_status": "APPROVED", "created_at": ten_days_ago_iso},
        ]
        self.mock_repo.get_all_withdrawals.return_value = []
        self.mock_repo.get_all_users.return_value = [{"user_id": uid} for uid in [201, 202, 203, 204, 205]]
        self.mock_repo.get_all_balances.return_value = []

        status, _, body = self.dispatch("GET", "/api/admin/overview?period=today")
        self.assertEqual(status, 200)
        data = json.loads(body.decode("utf-8"))
        ov = data["overview"]

        # DAU: Users 201 and 202 => 2
        self.assertEqual(ov["dau"], 2)

        # WAU: Users 201, 202, 203, 204 => 4 (NOT 2!)
        self.assertEqual(ov["wau"], 4)
        self.assertNotEqual(ov["wau"], ov["dau"])

    # -------------------------------------------------------------------------
    # TEST 3: Charts Dataset Isolation (No Cross-Copying)
    # -------------------------------------------------------------------------
    def test_charts_datasets_order_volume_not_overwritten_by_disbursements(self):
        """
        GET /api/admin/charts must return genuine order volume and disbursement series.
        Missing order volume must NOT be filled with disbursement data.
        """
        now = datetime.now(timezone.utc)
        today_iso = now.isoformat()

        # Seed zero approved orders today, but one paid withdrawal of 1000 BDT
        self.mock_repo.get_all_orders.return_value = [
            {"order_code": "O-10", "submission_status": "PENDING_REVIEW", "reward_amount_bdt": 150.0, "created_at": today_iso}
        ]
        self.mock_repo.get_all_withdrawals.return_value = [
            {"payout_code": "W-10", "status": "PAID", "amount_minor": 100000, "reviewed_at": today_iso}
        ]

        status, _, body = self.dispatch("GET", "/api/admin/charts?period=7d")
        self.assertEqual(status, 200)
        data = json.loads(body.decode("utf-8"))
        charts = data.get("charts", data)
        datasets = charts["datasets"]

        # order_volume_bdt must be 0.0 for today, NOT 1000.0 (the payout amount)
        self.assertIn("order_volume_bdt", datasets)
        self.assertIn("disbursements_bdt", datasets)

        # The last element in order_volume_bdt corresponds to today
        self.assertEqual(datasets["order_volume_bdt"][-1], 0.0)
        self.assertEqual(datasets["disbursements_bdt"][-1], 1000.0)

    # -------------------------------------------------------------------------
    # TEST 4: Orders Status Mapping & Action Availability
    # -------------------------------------------------------------------------
    def test_orders_list_and_detail_normalize_status_and_rewards(self):
        """
        API /api/admin/orders must return both 'status' and 'submission_status' so frontend
        can reliably render badges and the Pending Review review/approve/reject modal.
        """
        now = datetime.now(timezone.utc)
        recent_purchase_iso = (now - timedelta(days=5)).isoformat()

        # Seed an order that in Firestore only has submission_status
        raw_order = {
            "order_code": "ORD-PENDING-99",
            "user_id": 554433,
            "submission_status": "PENDING_REVIEW",
            "purchase_date": recent_purchase_iso,
            "reward_amount_minor": 8000,  # 80.00 BDT
            "item_type": "GPC",
            "created_at": now.isoformat(),
        }

        self.mock_repo.list_orders_paginated.return_value = ([raw_order], 1)
        self.mock_repo.get_order_by_code.return_value = dict(raw_order)
        self.mock_repo.get_user_by_telegram_id.return_value = {"user_id": 554433, "username": "tester"}

        # 1. Paginated list
        status, _, body = self.dispatch("GET", "/api/admin/orders?status=PENDING_REVIEW")
        self.assertEqual(status, 200)
        data = json.loads(body.decode("utf-8"))
        self.assertTrue(data["success"])
        order_res = data["orders"][0]

        # Must have both status and submission_status equal to 'PENDING_REVIEW'
        self.assertEqual(order_res["status"], "PENDING_REVIEW")
        self.assertEqual(order_res["submission_status"], "PENDING_REVIEW")
        # Must normalize reward_amount_bdt to float
        self.assertEqual(order_res["reward_amount_bdt"], 80.0)

        # 2. Detail lookup
        status, _, body = self.dispatch("GET", "/api/admin/orders/ORD-PENDING-99")
        self.assertEqual(status, 200)
        data = json.loads(body.decode("utf-8"))
        single_order = data["order"]
        self.assertEqual(single_order["status"], "PENDING_REVIEW")
        self.assertEqual(single_order["submission_status"], "PENDING_REVIEW")
        self.assertEqual(single_order["reward_amount_bdt"], 80.0)

    def test_order_approval_retains_60_day_rule_and_returns_normalized_status(self):
        """
        Order approval enforces the 60-day rule and returns a normalized order object.
        """
        now = datetime.now(timezone.utc)
        expired_date = (now - timedelta(days=65)).strftime("%Y-%m-%d %H:%M:%S")
        valid_date = (now - timedelta(days=10)).strftime("%Y-%m-%d %H:%M:%S")

        # 1. Expired order cannot be approved
        expired_order = {
            "order_code": "ORD-EXP",
            "user_id": 778899,
            "submission_status": "PENDING_REVIEW",
            "purchase_date": expired_date,
            "reward_amount_minor": 6000,
        }
        self.mock_repo.get_order_by_code.return_value = dict(expired_order)

        status, _, body = self.dispatch("POST", "/api/admin/orders/ORD-EXP/approve", body={"reward_amount_bdt": 60.0})
        self.assertEqual(status, 400)
        data = json.loads(body.decode("utf-8"))
        self.assertEqual(data["error"], "order_expired")

        # 2. Eligible order approval succeeds and returns normalized status
        valid_order = {
            "order_code": "ORD-VALID",
            "user_id": 778899,
            "submission_status": "PENDING_REVIEW",
            "purchase_date": valid_date,
            "reward_amount_minor": 6000,
        }
        self.mock_repo.get_order_by_code.side_effect = [
            dict(valid_order),  # Pre-approval check
            {"order_code": "ORD-VALID", "submission_status": "APPROVED", "reward_amount_minor": 6000},  # Post-approval
        ]
        self.mock_order_service.admin_review_order.return_value = (True, "Order approved")

        status, _, body = self.dispatch("POST", "/api/admin/orders/ORD-VALID/approve", body={"reward_amount_bdt": 60.0})
        self.assertEqual(status, 200)
        data = json.loads(body.decode("utf-8"))
        self.assertTrue(data["success"])
        self.assertEqual(data["order"]["status"], "APPROVED")
        self.assertEqual(data["order"]["submission_status"], "APPROVED")

    # -------------------------------------------------------------------------
    # TEST 5: Authoritative 300 BDT Minimum Withdrawal Consistency
    # -------------------------------------------------------------------------
    def test_settings_service_and_config_enforce_300_bdt_minimum(self):
        """
        Verify that SettingsService and config.AppConfig enforce 30,000 paisa (300 BDT) as minimum payout.
        """
        settings_svc = SettingsService()
        min_payout_paisa = settings_svc.get_int("min_payout_bdt_paisa", default=30000)
        self.assertEqual(min_payout_paisa, 30000)
        self.assertEqual(min_payout_paisa / 100, 300.0)

        # Config default verification
        self.assertEqual(config.AppConfig.min_payout_bdt_paisa, 30000)


if __name__ == "__main__":
    unittest.main()
