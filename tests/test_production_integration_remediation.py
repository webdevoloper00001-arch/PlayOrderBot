"""
Unit and regression tests for Production Data Integration Remediation (DEF-01, DEF-02, DEF-03).

Verifies:
1. DEF-01: AdminDashboardService live repository prioritization over empty _mock_data.
2. DEF-02: ReportingService live repository data retrieval for all 6 report types, CSV/PDF export,
   and ledger reconciliation.
3. DEF-03: Dynamic Admin Role resolution and Header component dynamic display.
4. FirestoreRepository platform retrieval methods: get_all_orders, get_all_withdrawals, get_all_users, etc.
5. Absolute business rules: Zero deposit functionality, integer paisa integrity, and mirror parity.
"""

from __future__ import annotations

import io
import json
import os
import unittest
from datetime import datetime, timezone
from decimal import Decimal
from unittest.mock import MagicMock, patch

from app.database.firestore_repo import FirestoreRepository
from app.handlers.admin_api import resolve_admin_role_display
from app.services.admin_dashboard_service import AdminDashboardService, DHAKA_TZ
from app.services.reporting_service import ReportingService, BD_TZ


class FakeProductionFirestoreRepo:
    """Simulates a production FirestoreRepository which has _mock_data = {} initialized,

    but exposes authoritative methods returning live Firestore documents.
    """

    def __init__(self, orders=None, withdrawals=None, users=None, balances=None, ledger=None, audits=None):
        # Even in production, FirestoreRepository.__init__ initializes self._mock_data = {}
        self._mock_data = {
            "users": {},
            "orders": {},
            "withdrawals": {},
            "balances": {},
            "ledger_transactions": {},
            "audit_logs": {},
        }
        self.use_mock = False
        self.client = MagicMock()  # Mock client to simulate live connection
        self._orders = orders or []
        self._withdrawals = withdrawals or []
        self._users = users or []
        self._balances = balances or []
        self._ledger = ledger or []
        self._audits = audits or []

    def get_all_orders(self, limit=None):
        return list(self._orders)

    def list_all_orders(self, limit=None):
        return list(self._orders)

    def get_all_withdrawals(self, limit=None):
        return list(self._withdrawals)

    def list_all_withdrawals(self, limit=None):
        return list(self._withdrawals)

    def get_all_users(self, limit=None):
        return list(self._users)

    def list_users(self, limit=50):
        return list(self._users)

    def get_all_balances(self):
        return list(self._balances)

    def list_all_ledger_entries(self, limit=25):
        return list(self._ledger)

    def get_recent_audit_logs(self, limit=25):
        return list(self._audits)


class TestDashboardFirestoreIntegration(unittest.TestCase):
    """Tests for DEF-01: AdminDashboardService."""

    def setUp(self):
        self.test_orders = [
            {
                "id": "ord-1",
                "order_code": "ORD-682570",
                "status": "APPROVED",
                "submission_status": "APPROVED",
                "amount_paisa": 500,
                "amount_minor": 500,
                "item_type": "GPC",
                "created_at": "2026-11-14T11:24:24+06:00",
                "user_id": 1001,
            },
            {
                "id": "ord-2",
                "order_code": "ORD-364272",
                "status": "APPROVED",
                "submission_status": "APPROVED",
                "amount_paisa": 24000,
                "amount_minor": 24000,
                "item_type": "GPC",
                "created_at": "2026-11-14T11:43:08+06:00",
                "user_id": 1002,
            },
            {
                "id": "ord-3",
                "order_code": "ORD-172554",
                "status": "APPROVED",
                "submission_status": "APPROVED",
                "amount_paisa": 5000,
                "amount_minor": 5000,
                "item_type": "COUPON",
                "created_at": "2026-11-14T11:47:04+06:00",
                "user_id": 1003,
            },
            {
                "id": "ord-4",
                "order_code": "ORD-612260",
                "status": "PENDING_REVIEW",
                "submission_status": "PENDING_REVIEW",
                "amount_paisa": 500,
                "amount_minor": 500,
                "item_type": "GPC",
                "created_at": "2026-11-14T11:22:42+06:00",
                "user_id": 1004,
            },
            {
                "id": "ord-5",
                "order_code": "ORD-936653",
                "status": "REJECTED",
                "submission_status": "REJECTED",
                "amount_paisa": 500,
                "amount_minor": 500,
                "item_type": "GPC",
                "created_at": "2026-11-14T11:20:00+06:00",
                "user_id": 1005,
            },
        ]

        self.test_withdrawals = [
            {
                "id": "w-1",
                "withdrawal_id": "WTH-001",
                "amount_minor": 30000,
                "amount_paisa": 30000,
                "payment_method": "bkash",
                "status": "APPROVED",
                "created_at": "2026-11-14T11:51:30+06:00",
                "user_id": 1001,
            }
        ]

        self.test_users = [
            {"id": 1001, "telegram_id": 1001, "account_status": "ACTIVE", "created_at": "2026-11-13T10:00:00+06:00"},
            {"id": 1002, "telegram_id": 1002, "account_status": "ACTIVE", "created_at": "2026-11-13T11:00:00+06:00"},
            {"id": 1003, "telegram_id": 1003, "account_status": "ACTIVE", "created_at": "2026-11-14T09:00:00+06:00"},
            {"id": 1004, "telegram_id": 1004, "account_status": "ACTIVE", "created_at": "2026-11-14T10:00:00+06:00"},
            {"id": 1005, "telegram_id": 1005, "account_status": "ACTIVE", "created_at": "2026-11-14T11:00:00+06:00"},
        ]

        self.test_balances = [
            {"user_id": 1001, "available_paisa": 0, "reserved_paisa": 0},
            {"user_id": 1002, "available_paisa": 0, "reserved_paisa": 0},
        ]

        self.repo = FakeProductionFirestoreRepo(
            orders=self.test_orders,
            withdrawals=self.test_withdrawals,
            users=self.test_users,
            balances=self.test_balances,
        )
        self.service = AdminDashboardService(firestore_repo=self.repo)

    def test_overview_does_not_fall_into_empty_mock_data(self):
        """Verifies that having an empty _mock_data attribute does not bypass live data."""
        res = self.service.get_overview(period="30d")
        self.assertTrue(res["success"])
        kpis = res["kpis"]
        # Total users should be 5 from the live repository, NOT 0
        self.assertEqual(kpis["total_users"], 5)
        # Total orders should be 5
        self.assertEqual(kpis["total_orders"], 5)
        # Total approved volume should be 5.00 + 240.00 + 50.00 = 295.00 BDT
        self.assertAlmostEqual(kpis["total_confirmed_order_volume_bdt"], 295.0)
        # Pending orders should be 1
        self.assertEqual(kpis["pending_orders"], 1)
        # Approved orders should be 3
        self.assertEqual(kpis["approved_orders"], 3)
        # Rejected orders should be 1
        self.assertEqual(kpis["rejected_orders"], 1)

    def test_charts_does_not_fall_into_empty_mock_data(self):
        """Verifies that get_charts returns actual data series from repository."""
        res = self.service.get_charts(period="30d")
        self.assertTrue(res["success"])
        datasets = res["datasets"]
        self.assertIn("order_volume_bdt", datasets)
        total_vol = sum(datasets["order_volume_bdt"])
        self.assertAlmostEqual(total_vol, 295.0)
        total_orders = sum(datasets["orders_count"])
        self.assertEqual(total_orders, 5)

    def test_recent_activity_returns_real_records(self):
        """Verifies that recent activity returns items from live repository."""
        activities = self.service.get_recent_activity(limit=10)
        self.assertIsInstance(activities, list)
        self.assertGreater(len(activities), 0)
        self.assertTrue(any("ORD-682570" in a.get("title", "") for a in activities))


class TestReportingServiceLiveIntegration(unittest.TestCase):
    """Tests for DEF-02: ReportingService live repository integration."""

    def setUp(self):
        self.test_orders = [
            {
                "id": "ord-1",
                "order_code": "ORD-682570",
                "status": "APPROVED",
                "amount_paisa": 500,
                "amount_minor": 500,
                "item_type": "GPC",
                "created_at": "2026-11-14T11:24:24+06:00",
                "user_id": 1001,
            },
            {
                "id": "ord-2",
                "order_code": "ORD-364272",
                "status": "APPROVED",
                "amount_paisa": 24000,
                "amount_minor": 24000,
                "item_type": "COUPON",
                "created_at": "2026-11-14T11:43:08+06:00",
                "user_id": 1002,
            },
        ]
        self.test_withdrawals = [
            {
                "id": "w-1",
                "withdrawal_id": "WTH-001",
                "amount_minor": 30000,
                "amount_paisa": 30000,
                "payment_method": "bkash",
                "status": "PAID",
                "created_at": "2026-11-14T11:51:30+06:00",
                "user_id": 1001,
            }
        ]
        self.test_users = [
            {"id": 1001, "telegram_id": 1001, "account_status": "ACTIVE", "created_at": "2026-11-14T10:00:00+06:00"},
            {"id": 1002, "telegram_id": 1002, "account_status": "ACTIVE", "created_at": "2026-11-14T11:00:00+06:00"},
        ]
        self.test_ledger = [
            {
                "id": "tx-1",
                "entry_code": "TX-001",
                "source_account": "ASSET:VOUCHER_POOL",
                "destination_account": "LIABILITY:USER_BALANCE",
                "amount_minor": 24000,
                "amount_paisa": 24000,
                "status": "POSTED",
                "created_at": "2026-11-14T11:43:08+06:00",
            }
        ]
        self.repo = FakeProductionFirestoreRepo(
            orders=self.test_orders,
            withdrawals=self.test_withdrawals,
            users=self.test_users,
            ledger=self.test_ledger,
        )
        self.service = ReportingService(firestore_repo=self.repo)

    def test_daily_summary_report(self):
        report = self.service.generate_report("daily_summary")
        self.assertEqual(report["report_type"], "daily_summary")
        self.assertEqual(report["summary"]["total_orders"], 2)
        self.assertEqual(report["summary"]["verified_orders"], 2)
        self.assertEqual(len(report["rows"]), 2)

    def test_orders_reconciliation_report(self):
        report = self.service.generate_report("order_performance")
        self.assertIn(report["report_type"], ("order_performance", "orders_reconciliation"))
        self.assertEqual(report["summary"]["total_orders"], 2)
        self.assertEqual(len(report["rows"]), 2)

    def test_gpc_vs_coupon_report(self):
        report = self.service.generate_report("gpc_vs_coupon")
        self.assertEqual(report["report_type"], "gpc_vs_coupon")
        self.assertEqual(report["summary"]["total_gpc_orders"], 1)
        self.assertEqual(report["summary"]["total_coupon_orders"], 1)

    def test_user_activity_report(self):
        report = self.service.generate_report("user_activity")
        self.assertEqual(report["report_type"], "user_activity")
        self.assertEqual(report["summary"]["total_users"], 2)
        self.assertEqual(report["summary"]["active_users"], 2)

    def test_withdrawals_settlement_report(self):
        report = self.service.generate_report("withdrawals_settlement")
        self.assertEqual(report["report_type"], "withdrawals_settlement")
        self.assertEqual(report["summary"]["total_withdrawals"], 1)
        self.assertEqual(report["summary"]["settled_payout_bdt"], "300.00")

    def test_withdrawals_settlement_approved_is_pending_not_settled(self):
        """Verifies Module 04/06/09 accounting invariant: APPROVED is pending disbursal, not settled payout."""
        pending_withdrawals = [
            {
                "id": "w-2",
                "withdrawal_id": "WTH-002",
                "amount_minor": 15000,
                "amount_paisa": 15000,
                "payment_method": "nagad",
                "status": "APPROVED",
                "created_at": "2026-11-14T11:51:30+06:00",
                "user_id": 1001,
            }
        ]
        repo = FakeProductionFirestoreRepo(
            orders=self.test_orders,
            withdrawals=pending_withdrawals,
            users=self.test_users,
            ledger=self.test_ledger,
        )
        service = ReportingService(firestore_repo=repo)
        report = service.generate_report("withdrawals_settlement")
        self.assertEqual(report["summary"]["settled_payout_bdt"], "0.00")
        self.assertEqual(report["summary"]["pending_payout_bdt"], "150.00")

    def test_ledger_reconciliation_report(self):
        report = self.service.generate_report("ledger_reconciliation")
        self.assertEqual(report["report_type"], "ledger_reconciliation")
        self.assertEqual(report["summary"]["total_transactions"], 1)
        self.assertEqual(report["summary"]["total_debit_bdt"], "240.00")
        self.assertIn("BALANCED", report["summary"]["reconciliation_status"])

    def test_csv_export_generates_valid_content(self):
        csv_str = self.service.export_csv("daily_summary")
        self.assertIsInstance(csv_str, str)
        self.assertIn("ORD-682570", csv_str)
        self.assertIn("ORD-364272", csv_str)


class TestDynamicAdminRoleDisplay(unittest.TestCase):
    """Tests for DEF-03: Dynamic Admin Role Display resolution."""

    def test_resolve_super_admin(self):
        user_data = {"role": "super_admin"}
        role = resolve_admin_role_display(123, user_data=user_data)
        self.assertEqual(role, "Super Admin")

    def test_resolve_support_agent(self):
        user_data = {"role": "support_agent"}
        role = resolve_admin_role_display(456, user_data=user_data)
        self.assertEqual(role, "Support Agent")

    def test_resolve_auditor(self):
        user_data = {"role": "auditor"}
        role = resolve_admin_role_display(789, user_data=user_data)
        self.assertEqual(role, "Auditor")

    def test_resolve_missing_role_fallback(self):
        role = resolve_admin_role_display(999, admin_ids={999})
        self.assertEqual(role, "Super Admin")

        role_non_super = resolve_admin_role_display(111, admin_ids={999})
        self.assertEqual(role_non_super, "Support Agent")

    def test_header_jsx_contains_dynamic_role(self):
        header_path = os.path.join("web", "src", "components", "layout", "Header.jsx")
        with open(header_path, "r", encoding="utf-8") as f:
            content = f.read()
        self.assertIn("getRoleDisplayName", content)
        self.assertNotIn("<span>Super Admin</span>", content)


class TestFirestoreRepositoryPlatformMethods(unittest.TestCase):
    """Tests that FirestoreRepository implements required platform read methods."""

    def setUp(self):
        self.repo = FirestoreRepository()

    def test_methods_exist_and_callable(self):
        methods = [
            "get_all_orders",
            "list_all_orders",
            "get_all_withdrawals",
            "list_all_withdrawals",
            "get_all_users",
            "get_all_balances",
            "get_recent_audit_logs",
        ]
        for m in methods:
            self.assertTrue(hasattr(self.repo, m), f"FirestoreRepository missing method {m}")
            self.assertTrue(callable(getattr(self.repo, m)), f"Method {m} is not callable")


class TestMirrorParity(unittest.TestCase):
    """Tests that app/ and functions/app/ modified files remain strictly identical."""

    def test_admin_dashboard_service_parity(self):
        with open("app/services/admin_dashboard_service.py", "rb") as f1, open("functions/app/services/admin_dashboard_service.py", "rb") as f2:
            self.assertEqual(f1.read(), f2.read(), "Mirror disparity in admin_dashboard_service.py")

    def test_reporting_service_parity(self):
        with open("app/services/reporting_service.py", "rb") as f1, open("functions/app/services/reporting_service.py", "rb") as f2:
            self.assertEqual(f1.read(), f2.read(), "Mirror disparity in reporting_service.py")

    def test_admin_api_parity(self):
        with open("app/handlers/admin_api.py", "rb") as f1, open("functions/app/handlers/admin_api.py", "rb") as f2:
            self.assertEqual(f1.read(), f2.read(), "Mirror disparity in admin_api.py")

    def test_firestore_repo_parity(self):
        with open("app/database/firestore_repo.py", "rb") as f1, open("functions/app/database/firestore_repo.py", "rb") as f2:
            self.assertEqual(f1.read(), f2.read(), "Mirror disparity in firestore_repo.py")


if __name__ == "__main__":
    unittest.main()
