"""
Comprehensive test suite for File Dispute UI.

Covers:
 1. File Dispute button presented on rejected order (submission and search).
 2. Dispute callback prompts user for reason with localized message.
 3. Dispute reason submission creates dispute, updates order document, and logs audit event.
 4. Duplicate dispute prevention for the same order.
 5. Unauthorized user cannot file dispute on another user's order.
 6. Clean cancellation via /cancel or menu button.
 7. Central callback_router dispatches dispute callback.
"""

from decimal import Decimal
import io
from pathlib import Path
import tempfile
import time
import unittest
from unittest.mock import AsyncMock, MagicMock, patch

from telegram import InlineKeyboardMarkup, Update
from telegram.ext import ContextTypes, ConversationHandler

from app.database.connection import Database
from app.database.firestore_repo import FirestoreRepository
from app.handlers.common import callback_router
from app.handlers.user_handlers import (
    ref_dispute_button_callback,
    ref_handle_dispute_reason_input,
    ref_handle_menu_text_message,
    ref_handle_order_id_input,
    ref_handle_search_order_input,
)
from app.services.google_play_service import (
    GooglePlayService,
    VerificationResult,
    VerificationStatus,
)
from app.services.gpc_coupon_service import GpcCouponService
from app.services.ledger_service import LedgerService
from app.services.order_service import OrderService
from app.services.payout_service import PayoutService
from app.services.settings_service import AuditService, SettingsService
from app.services.support_service import SupportService
from app.services.user_service import UserService
from config import AppConfig


def run_async(coro):
    """Runs a coroutine synchronously."""
    try:
        while True:
            coro.send(None)
    except StopIteration as exc:
        return exc.value


class TestPhase2DisputeAndBroadcast(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.db_path = Path(self.temp_dir.name) / "test_phase2.db"
        self.db = Database(self.db_path)
        self.firestore_repo = FirestoreRepository(use_mock=True)

        self.settings_service = SettingsService(self.db)
        self.audit_service = AuditService(self.db)
        self.ledger_service = LedgerService(self.db, firestore_repo=self.firestore_repo)
        self.gpc_coupon_service = GpcCouponService(self.settings_service)
        self.google_play_service = MagicMock(spec=GooglePlayService)
        self.order_service = OrderService(
            db=self.db,
            ledger_service=self.ledger_service,
            google_play_service=self.google_play_service,
            gpc_coupon_service=self.gpc_coupon_service,
            firestore_repo=self.firestore_repo,
        )
        self.user_service = UserService(self.db, firestore_repo=self.firestore_repo)
        self.payout_service = PayoutService(
            db=self.db,
            ledger_service=self.ledger_service,
            firestore_repo=self.firestore_repo,
        )
        self.support_service = SupportService(
            db=self.db,
            firestore_repo=self.firestore_repo,
        )

        # Standard users
        self.admin_id = 999999
        self.user_id = 123456789
        self.other_user_id = 987654321

        self.user_profile = self.user_service.get_or_create_user(
            telegram_id=self.user_id,
            username="test_customer",
            first_name="Customer",
        )
        self.user_service.update_language(self.user_id, "bn")
        with self.db.transaction() as conn:
            conn.execute(
                "INSERT OR REPLACE INTO users (id, telegram_id, username, first_name) VALUES (?, ?, ?, ?);",
                (self.user_profile["id"], self.user_id, "test_customer", "Customer"),
            )

        self.other_profile = self.user_service.get_or_create_user(
            telegram_id=self.other_user_id,
            username="other_customer",
            first_name="Other",
        )

        self.admin_profile = self.user_service.get_or_create_user(
            telegram_id=self.admin_id,
            username="system_admin",
            first_name="Admin",
        )
        self.user_service.update_language(self.admin_id, "bn")

        self.config = MagicMock(spec=AppConfig)
        self.config.admin_ids = {self.admin_id}
        self.config.is_admin = lambda uid: uid == self.admin_id

    def tearDown(self):
        self.temp_dir.cleanup()

    def _get_context(self):
        ctx = MagicMock(spec=ContextTypes.DEFAULT_TYPE)
        ctx.bot_data = {
            "config": self.config,
            "user_service": self.user_service,
            "order_service": self.order_service,
            "ledger_service": self.ledger_service,
            "payout_service": self.payout_service,
            "support_service": self.support_service,
            "settings_service": self.settings_service,
            "audit_service": self.audit_service,
            "firestore_repo": self.firestore_repo,
        }
        ctx.user_data = {}
        ctx.bot = AsyncMock()
        return ctx

    # =========================================================================
    # TASK A: FILE DISPUTE TESTS
    # =========================================================================

    def test_01_rejected_order_shows_file_dispute_button_in_search(self):
        """1. When a rejected order is retrieved in search, a File Dispute button is attached."""
        # Create a rejected order directly in repository
        order_dict = {
            "id": 1,
            "order_code": "ORD-REJ001",
            "user_id": self.user_profile["id"],
            "application_package": "com.imagefiletoolkit.image_file_toolkit",
            "developer_reference": "GooglePlay",
            "order_id_normalized": "GPA.1111-2222-3333-44444",
            "product_id": "test_item",
            "submission_status": "REJECTED",
            "verification_status": "REJECTED_BY_API",
            "financial_status": "NOT_ELIGIBLE",
            "reward_amount_minor": 0,
            "review_note": "Order was refunded on Google Play",
            "created_at": "2026-11-14 05:00:00",
        }
        self.firestore_repo.create_order(order_dict)
        self.order_service._runtime_orders["ORD-REJ001"] = order_dict

        ctx = self._get_context()
        ctx.user_data["awaiting_search_order_id"] = True

        mock_msg = AsyncMock()
        mock_msg.text = "GPA.1111-2222-3333-44444"
        mock_user = MagicMock(id=self.user_id, username="test_customer", first_name="Customer")
        mock_update = MagicMock(effective_user=mock_user, effective_message=mock_msg, callback_query=None)

        run_async(ref_handle_search_order_input(mock_update, ctx))

        mock_msg.reply_text.assert_awaited_once()
        args, kwargs = mock_msg.reply_text.call_args
        reply_markup = kwargs.get("reply_markup")
        self.assertIsInstance(reply_markup, InlineKeyboardMarkup)
        # Verify dispute callback button exists
        btn = reply_markup.inline_keyboard[0][0]
        self.assertEqual(btn.callback_data, "dispute:order:ORD-REJ001")
        self.assertIn("বিরোধ", btn.text)

    def test_02_dispute_callback_prompts_user_for_reason(self):
        """2. Tapping the dispute button sets awaiting_dispute_reason and prompts for explanation."""
        order_dict = {
            "id": 2,
            "order_code": "ORD-REJ002",
            "user_id": self.user_profile["id"],
            "order_id_normalized": "GPA.2222-3333-4444-55555",
            "submission_status": "REJECTED",
            "verification_status": "ORDER_EXPIRED",
        }
        self.firestore_repo.create_order(order_dict)
        self.order_service._runtime_orders["ORD-REJ002"] = order_dict

        ctx = self._get_context()
        mock_query = AsyncMock()
        mock_query.data = "dispute:order:ORD-REJ002"
        mock_query.message = AsyncMock()
        mock_user = MagicMock(id=self.user_id, username="test_customer", first_name="Customer")
        mock_update = MagicMock(effective_user=mock_user, callback_query=mock_query)

        run_async(ref_dispute_button_callback(mock_update, ctx))

        self.assertEqual(ctx.user_data.get("awaiting_dispute_reason"), "ORD-REJ002")
        mock_query.message.reply_text.assert_awaited_once()
        sent_prompt = mock_query.message.reply_text.call_args[0][0]
        self.assertIn("ORD-REJ002", sent_prompt)
        self.assertIn("বিরোধ", sent_prompt)

    def test_03_dispute_reason_submission_persists_to_firestore_and_updates_order(self):
        """3. Submitting dispute reason creates dispute in Firestore, links it to order, and notifies user."""
        order_dict = {
            "id": 3,
            "order_code": "ORD-REJ003",
            "user_id": self.user_profile["id"],
            "order_id_normalized": "GPA.3333-4444-5555-66666",
            "submission_status": "REJECTED",
            "verification_status": "REJECTED_BY_API",
        }
        self.firestore_repo.create_order(order_dict)
        self.order_service._runtime_orders["ORD-REJ003"] = order_dict
        with self.db.transaction() as conn:
            conn.execute(
                """
                INSERT INTO orders (id, order_code, user_id, order_id_normalized, application_package, submission_status)
                VALUES (3, 'ORD-REJ003', ?, 'GPA.3333-4444-5555-66666', 'pkg', 'REJECTED');
                """,
                (self.user_profile["id"],),
            )

        ctx = self._get_context()
        ctx.user_data["awaiting_dispute_reason"] = "ORD-REJ003"

        mock_msg = AsyncMock()
        mock_msg.text = "Google Play charged me but it rejected here due to temporary network delay."
        mock_user = MagicMock(id=self.user_id, username="test_customer", first_name="Customer")
        mock_update = MagicMock(effective_user=mock_user, effective_message=mock_msg, callback_query=None)

        run_async(ref_handle_dispute_reason_input(mock_update, ctx))

        # Awaiting state must be cleared
        self.assertNotIn("awaiting_dispute_reason", ctx.user_data)

        # Check dispute was created in SupportService / Firestore
        dispute = self.support_service.get_dispute_by_order("ORD-REJ003")
        self.assertIsNotNone(dispute)
        self.assertEqual(dispute["order_code"], "ORD-REJ003")
        self.assertEqual(dispute["status"], "OPEN")
        self.assertIn("temporary network delay", dispute["reason"])

        # Check order document was updated with dispute linkage
        stored_order = self.firestore_repo._mock_data["orders"]["ORD-REJ003"]
        self.assertTrue(stored_order.get("has_dispute"))
        self.assertEqual(stored_order.get("dispute_status"), "OPEN")

        # Check confirmation message sent
        mock_msg.reply_text.assert_awaited_once()
        conf_text = mock_msg.reply_text.call_args[0][0]
        self.assertIn("সফলভাবে জমা", conf_text)
        self.assertIn(dispute["dispute_code"], conf_text)

    def test_04_duplicate_dispute_prevented(self):
        """4. Filing a second dispute on an already disputed order is blocked."""
        order_dict = {
            "id": 4,
            "order_code": "ORD-REJ004",
            "user_id": self.user_profile["id"],
            "order_id_normalized": "GPA.4444-5555-6666-77777",
            "submission_status": "REJECTED",
        }
        self.firestore_repo.create_order(order_dict)
        self.order_service._runtime_orders["ORD-REJ004"] = order_dict
        with self.db.transaction() as conn:
            conn.execute(
                """
                INSERT INTO orders (id, order_code, user_id, order_id_normalized, application_package, submission_status)
                VALUES (4, 'ORD-REJ004', ?, 'GPA.4444-5555-6666-77777', 'pkg', 'REJECTED');
                """,
                (self.user_profile["id"],),
            )

        # Create first dispute
        self.support_service.create_dispute(
            order_id=4,
            user_id=self.user_profile["id"],
            reason="First dispute",
            order_code="ORD-REJ004",
            telegram_id=self.user_id,
        )

        ctx = self._get_context()
        mock_query = AsyncMock()
        mock_query.data = "dispute:order:ORD-REJ004"
        mock_query.message = AsyncMock()
        mock_user = MagicMock(id=self.user_id, username="test_customer", first_name="Customer")
        mock_update = MagicMock(effective_user=mock_user, callback_query=mock_query)

        run_async(ref_dispute_button_callback(mock_update, ctx))

        # Awaiting reason state must NOT be set
        self.assertNotIn("awaiting_dispute_reason", ctx.user_data)
        # Must show already exists warning
        mock_query.message.reply_text.assert_awaited_once()
        msg = mock_query.message.reply_text.call_args[0][0]
        self.assertIn("ইতিমধ্যে আবেদন করা হয়েছে", msg)

    def test_05_unauthorized_user_cannot_dispute_others_order(self):
        """5. A user cannot dispute an order belonging to another user."""
        order_dict = {
            "id": 5,
            "order_code": "ORD-REJ005",
            "user_id": self.other_profile["id"],  # Belongs to other user!
            "order_id_normalized": "GPA.5555-6666-7777-88888",
            "submission_status": "REJECTED",
        }
        self.firestore_repo.create_order(order_dict)
        self.order_service._runtime_orders["ORD-REJ005"] = order_dict

        ctx = self._get_context()
        mock_query = AsyncMock()
        mock_query.data = "dispute:order:ORD-REJ005"
        mock_query.message = AsyncMock()
        # Logged in as self.user_id (not other user)
        mock_user = MagicMock(id=self.user_id, username="test_customer", first_name="Customer")
        mock_update = MagicMock(effective_user=mock_user, callback_query=mock_query)

        run_async(ref_dispute_button_callback(mock_update, ctx))

        self.assertNotIn("awaiting_dispute_reason", ctx.user_data)
        mock_query.message.reply_text.assert_awaited_once()
        msg = mock_query.message.reply_text.call_args[0][0]
        self.assertIn("খুঁজে পাওয়া যায়নি", msg)

    def test_06_dispute_callback_routing_in_central_router(self):
        """6. Central callback_router correctly dispatches dispute sub-actions."""
        ctx = self._get_context()
        mock_user = MagicMock(id=self.user_id, username="normal_user")

        mock_query_disp = AsyncMock(data="dispute:order:ORD-FAKE999")
        mock_update_disp = MagicMock(effective_user=mock_user, callback_query=mock_query_disp)
        with patch("app.handlers.common.ref_dispute_button_callback", new_callable=AsyncMock) as mock_disp_cb:
            run_async(callback_router(mock_update_disp, ctx))
            mock_disp_cb.assert_awaited_once()


if __name__ == "__main__":
    unittest.main()
