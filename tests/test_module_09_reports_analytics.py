"""
PlayOrderBot — Module 09: Reports & Analytics Unit & Regression Test Suite.

Verifies:
- Asia/Dhaka (+06:00) timezone alignment & preset resolution (today, yesterday, 7d, 30d, month, custom)
- End-of-day boundary normalization (23:59:59.999999)
- Executive overview metric calculations (orders, withdrawals, users, refunds)
- GPC vs Coupon volume classification (including margin threshold |list_price - total| <= 0.20)
- Withdrawal settlement integrity (unpaid/rejected excluded from settled totals)
- Double-entry ledger reconciliation (0-paisa discrepancy invariant)
- CSV formula injection protection (escapes =, +, -, @, \\t, \\r)
- PDF report export generation
- RBAC authorization enforcement
"""

import io
import json
import os
import unittest
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo
from typing import Any, Dict, List, Optional, Tuple

from app.services.reporting_service import (
    ReportingService,
    resolve_date_range,
    _sanitize_csv_cell,
    BD_TZ,
)
from app.handlers.admin_api import (
    handle_admin_api_request,
    AdminSessionManager,
    NonceRegistry,
    reset_session_runtime,
)
from app.database.firestore_repo import FirestoreRepository
from app.services.audit_service import AuditService


class MockRepo:
    """Mock repository providing deterministic test data for ReportingService."""

    def __init__(self) -> None:
        self.orders = [
            {
                "id": "ord_001",
                "order_code": "ORD-001",
                "item_type": "GPC",
                "list_price": 10.0,
                "total_price": 9.95,
                "submission_status": "APPROVED",
                "reward_amount_minor": 15000,  # 150.00 BDT
                "auto_verified": True,
                "created_at": datetime.now(BD_TZ).isoformat(),
            },
            {
                "id": "ord_002",
                "order_code": "ORD-002",
                "item_type": "COUPON",
                "list_price": 20.0,
                "total_price": 15.0,
                "submission_status": "PENDING",
                "reward_amount_minor": 20000,  # 200.00 BDT
                "auto_verified": False,
                "created_at": datetime.now(BD_TZ).isoformat(),
            },
            {
                "id": "ord_003",
                "order_code": "ORD-003",
                "item_type": "GPC",
                "list_price": 5.0,
                "total_price": 5.0,
                "submission_status": "REJECTED",
                "reward_amount_minor": 5000,
                "auto_verified": False,
                "created_at": (datetime.now(BD_TZ) - timedelta(days=2)).isoformat(),
            },
            {
                "id": "ord_004",
                "order_code": "ORD-004",
                "item_type": "GPC",
                "list_price": 15.0,
                "total_price": 15.0,
                "submission_status": "ORDER_EXPIRED",
                "reward_amount_minor": 10000,
                "auto_verified": False,
                "created_at": (datetime.now(BD_TZ) - timedelta(days=1)).isoformat(),
            },
            # Implicit GPC via margin (|10.0 - 9.90| = 0.10 <= 0.20)
            {
                "id": "ord_005",
                "order_code": "ORD-005",
                "item_type": "",
                "list_price": 10.0,
                "total_price": 9.90,
                "submission_status": "APPROVED",
                "reward_amount_minor": 10000,
                "auto_verified": True,
                "created_at": datetime.now(BD_TZ).isoformat(),
            },
        ]

        self.withdrawals = [
            {
                "id": "wd_001",
                "withdrawal_id": "WD-001",
                "payment_method": "bKash",
                "status": "PAID",
                "amount_paisa": 50000,  # 500.00 BDT
                "created_at": datetime.now(BD_TZ).isoformat(),
            },
            {
                "id": "wd_002",
                "withdrawal_id": "WD-002",
                "payment_method": "Nagad",
                "status": "REQUESTED",
                "amount_paisa": 30000,  # 300.00 BDT
                "created_at": datetime.now(BD_TZ).isoformat(),
            },
            {
                "id": "wd_003",
                "withdrawal_id": "WD-003",
                "payment_method": "Bank",
                "status": "REJECTED",
                "amount_paisa": 100000,  # 1000.00 BDT
                "created_at": datetime.now(BD_TZ).isoformat(),
            },
        ]

        self.users = [
            {
                "id": "usr_001",
                "telegram_id": 111111,
                "username": "active_user",
                "account_status": "ACTIVE",
                "balance_paisa": 25000,
                "created_at": datetime.now(BD_TZ).isoformat(),
            },
            {
                "id": "usr_002",
                "telegram_id": 222222,
                "username": "suspended_user",
                "account_status": "SUSPENDED",
                "balance_paisa": 0,
                "created_at": (datetime.now(BD_TZ) - timedelta(days=60)).isoformat(),
            },
        ]

        self.disputes = [
            {
                "id": "disp_001",
                "dispute_code": "DSP-001",
                "status": "RESOLVED",
                "refund_amount_minor": 15000,  # 150.00 BDT
                "created_at": datetime.now(BD_TZ).isoformat(),
            }
        ]

        self.ledger_entries = [
            {
                "entry_code": "LED-001",
                "source_account": "ASSET:VOUCHER_POOL",
                "destination_account": "LIABILITY:USER_BALANCE",
                "amount_minor": 15000,
                "created_at": datetime.now(BD_TZ).isoformat(),
            },
            {
                "entry_code": "LED-002",
                "source_account": "LIABILITY:USER_BALANCE",
                "destination_account": "ASSET:BANK_VAULT",
                "amount_minor": 50000,
                "created_at": datetime.now(BD_TZ).isoformat(),
            },
        ]

    def list_all_orders(self) -> List[Dict[str, Any]]:
        return list(self.orders)

    def list_all_withdrawals(self) -> List[Dict[str, Any]]:
        return list(self.withdrawals)

    def get_all_users(self) -> List[Dict[str, Any]]:
        return list(self.users)

    def list_disputes_paginated(self, limit: int = 1000) -> tuple:
        return list(self.disputes), len(self.disputes)

    def list_all_ledger_entries(self, limit: int = 1000) -> List[Dict[str, Any]]:
        return list(self.ledger_entries)


class TestModule09ReportsAnalytics(unittest.TestCase):
    """Test suite for Module 09 Reports & Analytics."""

    def setUp(self) -> None:
        self.mock_repo = MockRepo()
        self.service = ReportingService(firestore_repo=self.mock_repo)

    # -------------------------------------------------------------------------
    # 1. Date Range & Timezone Boundary Tests
    # -------------------------------------------------------------------------

    def test_resolve_date_range_presets(self) -> None:
        """Verifies presets resolve accurately within Asia/Dhaka (+06:00)."""
        now_bd = datetime.now(BD_TZ)

        # Today
        s_today, e_today = resolve_date_range("today")
        self.assertIsNotNone(s_today)
        self.assertIsNotNone(e_today)
        self.assertEqual(s_today.hour, 0)
        self.assertEqual(s_today.minute, 0)
        self.assertEqual(e_today.hour, 23)
        self.assertEqual(e_today.minute, 59)
        self.assertEqual(e_today.second, 59)
        self.assertEqual(e_today.microsecond, 999999)
        self.assertEqual(s_today.day, now_bd.day)

        # Yesterday
        s_yest, e_yest = resolve_date_range("yesterday")
        self.assertEqual(e_yest.hour, 23)
        self.assertEqual(e_yest.microsecond, 999999)
        self.assertEqual((s_today - s_yest).days, 1)

        # Last 7 Days
        s_7d, e_7d = resolve_date_range("last_7_days")
        self.assertEqual((e_7d.date() - s_7d.date()).days, 6)

        # Last 30 Days
        s_30d, e_30d = resolve_date_range("last_30_days")
        self.assertEqual((e_30d.date() - s_30d.date()).days, 29)

        # Custom bounds
        s_cust, e_cust = resolve_date_range("custom", start_date="2026-11-01", end_date="2026-11-15")
        self.assertEqual(s_cust.strftime("%Y-%m-%d"), "2026-11-01")
        self.assertEqual(e_cust.strftime("%Y-%m-%d"), "2026-11-15")
        self.assertEqual(e_cust.hour, 23)
        self.assertEqual(e_cust.microsecond, 999999)

    # -------------------------------------------------------------------------
    # 2. Daily & Executive Summary Calculation Tests
    # -------------------------------------------------------------------------

    def test_daily_summary_metrics(self) -> None:
        """Verifies total orders, rewards, payout, withdrawals, and user counts."""
        rep = self.service.generate_report("daily_summary", preset="last_7_days")
        summary = rep.get("summary", {})

        # Orders verification
        self.assertEqual(summary.get("total_orders"), 5)
        self.assertEqual(summary.get("approved_orders"), 2)  # ord_001 and ord_005
        self.assertEqual(summary.get("pending_orders"), 1)   # ord_002
        self.assertEqual(summary.get("rejected_orders"), 1)  # ord_003
        self.assertEqual(summary.get("expired_orders"), 1)   # ord_004
        self.assertEqual(summary.get("total_reward_bdt"), "250.00")  # (15000 + 10000) / 100

        # Withdrawals verification
        self.assertEqual(summary.get("total_withdrawals"), 3)
        self.assertEqual(summary.get("completed_withdrawals"), 1)  # wd_001
        self.assertEqual(summary.get("pending_withdrawals"), 1)    # wd_002
        self.assertEqual(summary.get("rejected_withdrawals"), 1)   # wd_003
        self.assertEqual(summary.get("total_payout_bdt"), "500.00")  # 50000 / 100 (completed only)

        # Users and refunds
        self.assertEqual(summary.get("active_users"), 1)
        self.assertEqual(summary.get("total_refund_bdt"), "150.00")

    # -------------------------------------------------------------------------
    # 3. Order Performance & Verification Rates Tests
    # -------------------------------------------------------------------------

    def test_order_performance_metrics(self) -> None:
        """Verifies auto-verification rate and success rate calculation."""
        rep = self.service.generate_report("order_performance", preset="last_7_days")
        summary = rep.get("summary", {})

        self.assertEqual(summary.get("total_orders"), 5)
        self.assertEqual(summary.get("verified_orders"), 2)
        self.assertEqual(summary.get("auto_verified"), 2)  # both ord_001 and ord_005 are auto_verified
        self.assertEqual(summary.get("manual_verified"), 0)
        self.assertEqual(summary.get("verification_success_rate"), "40.0%")
        self.assertEqual(summary.get("auto_verification_rate"), "100.0%")

    # -------------------------------------------------------------------------
    # 4. GPC vs Coupon Volume Breakdown Tests
    # -------------------------------------------------------------------------

    def test_gpc_vs_coupon_classification(self) -> None:
        """Verifies classification of GPC vs Coupon by type and fallback price margin."""
        rep = self.service.generate_report("gpc_vs_coupon", preset="last_7_days")
        summary = rep.get("summary", {})

        # 4 GPC (ord_001, ord_003, ord_004, ord_005) and 1 Coupon (ord_002)
        self.assertEqual(summary.get("total_gpc_orders"), 4)
        self.assertEqual(summary.get("total_coupon_orders"), 1)
        self.assertEqual(summary.get("coupon_volume_bdt"), "200.00")
        self.assertEqual(summary.get("gpc_volume_bdt"), "400.00")  # (15000 + 5000 + 10000 + 10000)/100

    # -------------------------------------------------------------------------
    # 5. Withdrawal Settlement Integrity Tests
    # -------------------------------------------------------------------------

    def test_withdrawal_settlement_excludes_rejected(self) -> None:
        """Guarantees rejected withdrawals are excluded from settled payout totals."""
        rep = self.service.generate_report("withdrawals_settlement", preset="last_7_days")
        summary = rep.get("summary", {})

        self.assertEqual(summary.get("total_withdrawals"), 3)
        self.assertEqual(summary.get("completed_payouts"), 1)
        self.assertEqual(summary.get("settled_payout_bdt"), "500.00")
        self.assertEqual(summary.get("pending_payout_bdt"), "300.00")
        self.assertEqual(summary.get("rejected_payouts"), 1)
        self.assertEqual(summary.get("average_completed_payout_bdt"), "500.00")

    # -------------------------------------------------------------------------
    # 6. Ledger Double-Entry Reconciliation Tests
    # -------------------------------------------------------------------------

    def test_ledger_reconciliation_zero_discrepancy(self) -> None:
        """Verifies debit equals credit in double-entry reconciliation."""
        rep = self.service.generate_report("ledger_reconciliation", preset="last_7_days")
        summary = rep.get("summary", {})

        self.assertEqual(summary.get("total_transactions"), 2)
        self.assertEqual(summary.get("net_discrepancy_paisa"), 0)
        self.assertEqual(summary.get("total_debit_bdt"), summary.get("total_credit_bdt"))
        self.assertIn("0 Paisa Discrepancy", summary.get("reconciliation_status", ""))

    # -------------------------------------------------------------------------
    # 7. CSV Formula Injection Defense Tests
    # -------------------------------------------------------------------------

    def test_csv_formula_injection_sanitization(self) -> None:
        """Verifies potentially malicious spreadsheet formula prefixes are safely quoted."""
        dangerous_inputs = ["=SUM(A1:A10)", "+12345", "-100", "@admin", "\tcmd", "\reval"]
        for dangerous in dangerous_inputs:
            sanitized = _sanitize_csv_cell(dangerous)
            self.assertTrue(
                sanitized.startswith("'"),
                f"Expected dangerous input '{dangerous}' to be escaped with leading quote, got '{sanitized}'",
            )

        safe_input = "ORD-001"
        self.assertEqual(_sanitize_csv_cell(safe_input), "ORD-001")

        # Full CSV generation sanitization
        csv_text = self.service.export_csv("daily_summary")
        self.assertIn("PLAYORDERBOT FINANCIAL & OPERATIONAL REPORT", csv_text)
        self.assertIn("Timezone:", csv_text)

    # -------------------------------------------------------------------------
    # 8. PDF Export Document Tests
    # -------------------------------------------------------------------------

    def test_pdf_export_generation(self) -> None:
        """Verifies PDF document generation produces valid PDF bytes."""
        pdf_bytes = self.service.export_pdf("daily_summary")
        self.assertIsInstance(pdf_bytes, bytes)
        self.assertTrue(pdf_bytes.startswith(b"%PDF-"), "Expected PDF file header '%PDF-'")
        self.assertGreater(len(pdf_bytes), 500)

    # -------------------------------------------------------------------------
    # 9. RBAC & Security Handler Tests
    # -------------------------------------------------------------------------

    def test_rbac_reports_access(self) -> None:
        """Verifies RBAC rules on /api/admin/reports and /api/admin/reports/export."""
        reset_session_runtime()
        session_manager = AdminSessionManager()
        nonce_registry = NonceRegistry()

        admin_id = 999901
        auditor_id = 999902
        unauth_id = 777777
        admin_ids = {admin_id, auditor_id}

        repo = FirestoreRepository(use_mock=True)
        repo._mock_data = {
            "users": {},
            "orders": {},
            "withdrawals": {},
            "disputes": {},
            "audit_logs": {},
            "ledger_transactions": {},
        }
        audit_service = AuditService(firestore_repo=repo)
        reporting_service = ReportingService(firestore_repo=repo)

        super_token, _ = session_manager.create_session(
            user_id=admin_id,
            user_data={"user_id": admin_id, "username": "admin", "role": "super_admin"},
            password_verified=True,
        )
        auditor_token, _ = session_manager.create_session(
            user_id=auditor_id,
            user_data={"user_id": auditor_id, "username": "auditor", "role": "auditor"},
            password_verified=True,
        )
        unauth_token, _ = session_manager.create_session(
            user_id=unauth_id,
            user_data={"user_id": unauth_id, "username": "guest", "role": "user"},
            password_verified=True,
        )

        base_headers = {
            "host": "playorderbot-83v8.onrender.com",
            "content-type": "application/json",
        }

        # 1. Unauthenticated request -> 401
        status, _, _ = handle_admin_api_request(
            method="GET",
            path="/api/admin/reports?type=daily_summary",
            headers=base_headers,
            body_bytes=b"",
            session_manager=session_manager,
            nonce_registry=nonce_registry,
            admin_ids=admin_ids,
            firestore_repo=repo,
            reporting_service=reporting_service,
            audit_service=audit_service,
        )
        self.assertEqual(status, 401)

        # 2. Super Admin session -> 200
        super_headers = dict(base_headers)
        super_headers["authorization"] = f"Bearer {super_token}"
        super_headers["x-csrf-token"] = "mock_test_csrf_token"
        status, _, body_bytes = handle_admin_api_request(
            method="GET",
            path="/api/admin/reports?type=daily_summary&preset=today",
            headers=super_headers,
            body_bytes=b"",
            session_manager=session_manager,
            nonce_registry=nonce_registry,
            admin_ids=admin_ids,
            firestore_repo=repo,
            reporting_service=reporting_service,
            audit_service=audit_service,
        )
        self.assertEqual(status, 200)
        data = json.loads(body_bytes.decode("utf-8"))
        self.assertTrue(data.get("success"))

        # 3. Auditor session -> 200 (read-only permitted)
        auditor_headers = dict(base_headers)
        auditor_headers["authorization"] = f"Bearer {auditor_token}"
        auditor_headers["x-csrf-token"] = "mock_test_csrf_token"
        status, _, body_bytes = handle_admin_api_request(
            method="GET",
            path="/api/admin/reports?type=ledger_reconciliation",
            headers=auditor_headers,
            body_bytes=b"",
            session_manager=session_manager,
            nonce_registry=nonce_registry,
            admin_ids=admin_ids,
            firestore_repo=repo,
            reporting_service=reporting_service,
            audit_service=audit_service,
        )
        self.assertEqual(status, 200)

        # 4. Unauthorized session -> 403
        unauth_headers = dict(base_headers)
        unauth_headers["authorization"] = f"Bearer {unauth_token}"
        unauth_headers["x-csrf-token"] = "mock_test_csrf_token"
        status, _, _ = handle_admin_api_request(
            method="GET",
            path="/api/admin/reports?type=daily_summary",
            headers=unauth_headers,
            body_bytes=b"",
            session_manager=session_manager,
            nonce_registry=nonce_registry,
            admin_ids=admin_ids,
            firestore_repo=repo,
            reporting_service=reporting_service,
            audit_service=audit_service,
        )
        self.assertEqual(status, 403)


if __name__ == "__main__":
    unittest.main()
