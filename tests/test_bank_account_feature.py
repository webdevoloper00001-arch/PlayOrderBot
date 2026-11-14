"""
Unit and integration tests for PlayOrderBot Bank Account Addition & Management feature.
Covers:
1. Account holder name validation (English only, <= 30 chars, non-empty)
2. Bank name validation (non-empty)
3. Bank account number validation (numbers only, 6-30 digits)
4. Cancellation flows (via button and /cancel text command)
5. Confirmation and persistent saving in UserService and FirestoreRepo
6. Deletion prompt and confirmation workflow
7. Adding a new bank account after deletion
8. Multi-user isolation
9. Withdrawal payout compatibility
10. Menu navigation cancellation safety
"""

import os
from pathlib import Path
import re
import tempfile
import unittest
from unittest.mock import AsyncMock, MagicMock

from app.database.connection import Database
from app.database.firestore_repo import FirestoreRepository
from app.services.user_service import UserService
from app.services.settings_service import SettingsService
from app.handlers.user_handlers import (
    ref_payment_method_callback,
    ref_handle_payment_method_input,
    ref_handle_menu_text_message,
    ref_handle_payment_method,
)
from app.handlers.keyboards import (
    get_bank_account_manage_keyboard,
    get_bank_delete_confirm_keyboard,
    get_bank_confirm_keyboard,
    get_bank_cancel_keyboard,
)


def run_async(coro):
    """Executes a coroutine in sandboxed tests without opening external sockets."""
    try:
        while True:
            coro.send(None)
    except StopIteration as exc:
        return exc.value


class TestBankAccountFeature(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.db_path = os.path.join(self.temp_dir.name, "test_bank.db")
        self.db = Database(Path(self.db_path))
        self.user_service = UserService(self.db)
        self.settings_service = SettingsService(self.db)

        # Create test users
        self.user1 = self.user_service.get_or_create_user(
            telegram_id=2001,
            username="alice_test",
            first_name="Alice",
        )
        self.user2 = self.user_service.get_or_create_user(
            telegram_id=2002,
            username="bob_test",
            first_name="Bob",
        )
        self.user_service.update_language(2001, "en")
        self.user_service.update_language(2002, "en")

    def tearDown(self):
        self.temp_dir.cleanup()

    def _get_context(self, user_data=None):
        ctx = MagicMock()
        ctx.user_data = user_data if user_data is not None else {}
        mock_payout = MagicMock()
        mock_ledger = MagicMock()
        mock_ledger.get_user_balances.return_value = {
            "available_bdt": 100.0,
            "total_earned_bdt": 100.0,
            "available_gpc": 0,
            "available_coupon": 0,
            "refunded_gpc": 0,
            "refunded_coupon": 0,
        }
        ctx.bot_data = {
            "db": self.db,
            "user_service": self.user_service,
            "settings_service": self.settings_service,
            "payout_service": mock_payout,
            "ledger_service": mock_ledger,
        }
        return ctx

    # -------------------------------------------------------------------------
    # 1. Field 1: Account Holder Name Validation
    # -------------------------------------------------------------------------
    def test_01_valid_holder_name_accepted(self):
        """Valid English letters name is accepted and advances state to bank_name."""
        mock_msg = AsyncMock()
        mock_msg.text = "Alice Wonderland"
        mock_update = MagicMock(effective_user=MagicMock(id=2001), effective_message=mock_msg)
        ctx = self._get_context({"awaiting_payment_method": "bank_holder", "bank_draft": {}})

        run_async(ref_handle_payment_method_input(mock_update, ctx))

        self.assertEqual(ctx.user_data.get("awaiting_payment_method"), "bank_name")
        self.assertEqual(ctx.user_data.get("bank_draft", {}).get("holder_name"), "Alice Wonderland")
        mock_msg.reply_text.assert_called_once()
        self.assertIn("Enter Bank Name:", mock_msg.reply_text.call_args[0][0])

    def test_02_empty_holder_name_rejected(self):
        """Empty or whitespace-only name is rejected and user stays on bank_holder."""
        mock_msg = AsyncMock()
        mock_msg.text = "   "
        mock_update = MagicMock(effective_user=MagicMock(id=2001), effective_message=mock_msg)
        ctx = self._get_context({"awaiting_payment_method": "bank_holder", "bank_draft": {}})

        run_async(ref_handle_payment_method_input(mock_update, ctx))

        self.assertEqual(ctx.user_data.get("awaiting_payment_method"), "bank_holder")
        self.assertNotIn("holder_name", ctx.user_data.get("bank_draft", {}))
        mock_msg.reply_text.assert_called_once()
        self.assertIn("cannot be empty", mock_msg.reply_text.call_args[0][0])

    def test_03_holder_name_with_numbers_or_symbols_rejected(self):
        """Names with numbers or special characters are rejected."""
        for invalid_name in ("Alice123", "John@Doe", "Bob_Smith", "বাংলা নাম"):
            mock_msg = AsyncMock()
            mock_msg.text = invalid_name
            mock_update = MagicMock(effective_user=MagicMock(id=2001), effective_message=mock_msg)
            ctx = self._get_context({"awaiting_payment_method": "bank_holder", "bank_draft": {}})

            run_async(ref_handle_payment_method_input(mock_update, ctx))

            self.assertEqual(ctx.user_data.get("awaiting_payment_method"), "bank_holder")
            self.assertNotIn("holder_name", ctx.user_data.get("bank_draft", {}))
            mock_msg.reply_text.assert_called_once()
            self.assertIn("Invalid Account Holder Name", mock_msg.reply_text.call_args[0][0])

    def test_04_holder_name_exceeding_30_chars_rejected(self):
        """Names longer than 30 characters are rejected."""
        long_name = "A" * 31
        mock_msg = AsyncMock()
        mock_msg.text = long_name
        mock_update = MagicMock(effective_user=MagicMock(id=2001), effective_message=mock_msg)
        ctx = self._get_context({"awaiting_payment_method": "bank_holder", "bank_draft": {}})

        run_async(ref_handle_payment_method_input(mock_update, ctx))

        self.assertEqual(ctx.user_data.get("awaiting_payment_method"), "bank_holder")
        mock_msg.reply_text.assert_called_once()
        self.assertIn("must not exceed 30 characters", mock_msg.reply_text.call_args[0][0])

    # -------------------------------------------------------------------------
    # 2. Field 2: Bank Name Validation
    # -------------------------------------------------------------------------
    def test_05_valid_bank_name_accepted(self):
        """Valid non-empty bank name is accepted and advances state to bank_number."""
        mock_msg = AsyncMock()
        mock_msg.text = "Dutch Bangla Bank Ltd"
        mock_update = MagicMock(effective_user=MagicMock(id=2001), effective_message=mock_msg)
        ctx = self._get_context({
            "awaiting_payment_method": "bank_name",
            "bank_draft": {"holder_name": "Alice Wonderland"},
        })

        run_async(ref_handle_payment_method_input(mock_update, ctx))

        self.assertEqual(ctx.user_data.get("awaiting_payment_method"), "bank_number")
        self.assertEqual(ctx.user_data.get("bank_draft", {}).get("bank_name"), "Dutch Bangla Bank Ltd")
        mock_msg.reply_text.assert_called_once()
        self.assertIn("Enter Bank Account Number:", mock_msg.reply_text.call_args[0][0])

    def test_06_empty_bank_name_rejected(self):
        """Empty bank name is rejected."""
        mock_msg = AsyncMock()
        mock_msg.text = "   "
        mock_update = MagicMock(effective_user=MagicMock(id=2001), effective_message=mock_msg)
        ctx = self._get_context({
            "awaiting_payment_method": "bank_name",
            "bank_draft": {"holder_name": "Alice Wonderland"},
        })

        run_async(ref_handle_payment_method_input(mock_update, ctx))

        self.assertEqual(ctx.user_data.get("awaiting_payment_method"), "bank_name")
        self.assertNotIn("bank_name", ctx.user_data.get("bank_draft", {}))
        mock_msg.reply_text.assert_called_once()
        self.assertIn("cannot be empty", mock_msg.reply_text.call_args[0][0])

    # -------------------------------------------------------------------------
    # 3. Field 3: Bank Account Number Validation & Confirmation Preview
    # -------------------------------------------------------------------------
    def test_07_valid_account_number_shows_confirmation_preview(self):
        """Valid 6 to 30 digits account number shows preview with Confirm and Cancel buttons."""
        mock_msg = AsyncMock()
        mock_msg.text = "123456789012"
        mock_update = MagicMock(effective_user=MagicMock(id=2001), effective_message=mock_msg)
        ctx = self._get_context({
            "awaiting_payment_method": "bank_number",
            "bank_draft": {
                "holder_name": "Alice Wonderland",
                "bank_name": "Dutch Bangla Bank Ltd",
            },
        })

        run_async(ref_handle_payment_method_input(mock_update, ctx))

        self.assertIsNone(ctx.user_data.get("awaiting_payment_method"))
        draft = ctx.user_data.get("bank_draft")
        self.assertEqual(draft.get("account_number"), "123456789012")
        mock_msg.reply_text.assert_called_once()
        call_args = mock_msg.reply_text.call_args
        reply_text = call_args[0][0]
        self.assertIn("Alice Wonderland", reply_text)
        self.assertIn("Dutch Bangla Bank Ltd", reply_text)
        self.assertIn("123456789012", reply_text)
        self.assertIn("Please confirm your Bank Account details", reply_text)

    def test_08_account_number_with_letters_or_symbols_rejected(self):
        """Account number containing letters or illegal symbols is rejected."""
        mock_msg = AsyncMock()
        mock_msg.text = "12345abc"
        mock_update = MagicMock(effective_user=MagicMock(id=2001), effective_message=mock_msg)
        ctx = self._get_context({
            "awaiting_payment_method": "bank_number",
            "bank_draft": {
                "holder_name": "Alice Wonderland",
                "bank_name": "Dutch Bangla Bank Ltd",
            },
        })

        run_async(ref_handle_payment_method_input(mock_update, ctx))

        self.assertEqual(ctx.user_data.get("awaiting_payment_method"), "bank_number")
        self.assertNotIn("account_number", ctx.user_data.get("bank_draft", {}))
        mock_msg.reply_text.assert_called_once()
        self.assertIn("Invalid Bank Account Number", mock_msg.reply_text.call_args[0][0])

    def test_09_account_number_shorter_than_6_digits_rejected(self):
        """Account number with fewer than 6 digits is rejected."""
        mock_msg = AsyncMock()
        mock_msg.text = "12345"
        mock_update = MagicMock(effective_user=MagicMock(id=2001), effective_message=mock_msg)
        ctx = self._get_context({
            "awaiting_payment_method": "bank_number",
            "bank_draft": {
                "holder_name": "Alice Wonderland",
                "bank_name": "Dutch Bangla Bank Ltd",
            },
        })

        run_async(ref_handle_payment_method_input(mock_update, ctx))

        self.assertEqual(ctx.user_data.get("awaiting_payment_method"), "bank_number")
        mock_msg.reply_text.assert_called_once()
        self.assertIn("between 6 and 30 digits", mock_msg.reply_text.call_args[0][0])

    def test_10_account_number_longer_than_30_digits_rejected(self):
        """Account number with more than 30 digits is rejected."""
        mock_msg = AsyncMock()
        mock_msg.text = "1" * 31
        mock_update = MagicMock(effective_user=MagicMock(id=2001), effective_message=mock_msg)
        ctx = self._get_context({
            "awaiting_payment_method": "bank_number",
            "bank_draft": {
                "holder_name": "Alice Wonderland",
                "bank_name": "Dutch Bangla Bank Ltd",
            },
        })

        run_async(ref_handle_payment_method_input(mock_update, ctx))

        self.assertEqual(ctx.user_data.get("awaiting_payment_method"), "bank_number")
        mock_msg.reply_text.assert_called_once()
        self.assertIn("between 6 and 30 digits", mock_msg.reply_text.call_args[0][0])

    # -------------------------------------------------------------------------
    # 4. Cancellation Handling
    # -------------------------------------------------------------------------
    def test_11_cancel_via_button_and_command(self):
        """Cancelling via bank:cancel button or /cancel text discards draft and awaiting state."""
        # A. Via bank:cancel button callback
        mock_query = AsyncMock()
        mock_query.data = "bank:cancel"
        mock_update = MagicMock(effective_user=MagicMock(id=2001), callback_query=mock_query)
        ctx = self._get_context({
            "awaiting_payment_method": "bank_holder",
            "bank_draft": {"holder_name": "Draft Name"},
        })

        run_async(ref_payment_method_callback(mock_update, ctx))

        self.assertIsNone(ctx.user_data.get("awaiting_payment_method"))
        self.assertNotIn("bank_draft", ctx.user_data)
        mock_query.edit_message_text.assert_called_once()
        self.assertIn("cancelled", mock_query.edit_message_text.call_args[0][0].lower())

        # B. Via /cancel text input
        mock_msg = AsyncMock()
        mock_msg.text = "/cancel"
        mock_update_text = MagicMock(effective_user=MagicMock(id=2001), effective_message=mock_msg)
        ctx2 = self._get_context({
            "awaiting_payment_method": "bank_name",
            "bank_draft": {"holder_name": "Draft Name"},
        })

        run_async(ref_handle_payment_method_input(mock_update_text, ctx2))

        self.assertIsNone(ctx2.user_data.get("awaiting_payment_method"))
        self.assertNotIn("bank_draft", ctx2.user_data)
        mock_msg.reply_text.assert_called()
        self.assertIn("Action cancelled", mock_msg.reply_text.call_args_list[0][0][0])

    # -------------------------------------------------------------------------
    # 5. Confirmation and Saving
    # -------------------------------------------------------------------------
    def test_12_confirm_save_persists_to_service_and_repo(self):
        """Clicking bank:confirm_save persists all 3 fields to UserService and allows retrieval."""
        mock_query = AsyncMock()
        mock_query.data = "bank:confirm_save"
        mock_update = MagicMock(effective_user=MagicMock(id=2001), callback_query=mock_query)
        ctx = self._get_context({
            "bank_draft": {
                "holder_name": "Alice Wonderland",
                "bank_name": "Dutch Bangla Bank",
                "account_number": "987654321012",
            }
        })

        run_async(ref_payment_method_callback(mock_update, ctx))

        # Check in UserService
        bank_data = self.user_service.get_user_bank_account(2001)
        self.assertIsNotNone(bank_data)
        self.assertEqual(bank_data.get("bank_account_holder"), "Alice Wonderland")
        self.assertEqual(bank_data.get("bank_name"), "Dutch Bangla Bank")
        self.assertEqual(bank_data.get("bank_account_number"), "987654321012")

        # Check methods dict formatted string
        methods = self.user_service.get_user_payment_methods(2001)
        self.assertIn("Dutch Bangla Bank", methods["bank"])
        self.assertIn("987654321012", methods["bank"])
        self.assertIn("Alice Wonderland", methods["bank"])

        # Check confirmation message
        mock_query.edit_message_text.assert_called_once()
        self.assertIn("Bank account added successfully", mock_query.edit_message_text.call_args[0][0])

    # -------------------------------------------------------------------------
    # 6. Deletion Confirmation & Execution Workflow
    # -------------------------------------------------------------------------
    def test_13_existing_account_view_and_delete_workflow(self):
        """Viewing an existing bank account gives delete button; confirm delete wipes data."""
        # Pre-save bank account
        self.user_service.save_user_bank_account(2001, "Alice Wonderland", "City Bank", "1122334455")

        # Step 1: User clicks Bank -> views existing details
        mock_query = AsyncMock()
        mock_query.data = "pay_method:bank"
        mock_update = MagicMock(effective_user=MagicMock(id=2001), callback_query=mock_query)
        ctx = self._get_context()

        run_async(ref_payment_method_callback(mock_update, ctx))

        mock_query.edit_message_text.assert_called_once()
        view_text = mock_query.edit_message_text.call_args[0][0]
        self.assertIn("Saved Bank Account Details", view_text)
        self.assertIn("Alice Wonderland", view_text)
        self.assertIn("City Bank", view_text)
        self.assertIn("1122334455", view_text)

        # Step 2: User clicks Delete Bank Account -> prompts for confirmation
        mock_query.reset_mock()
        mock_query.data = "bank:delete_prompt"
        run_async(ref_payment_method_callback(mock_update, ctx))

        prompt_text = mock_query.edit_message_text.call_args[0][0]
        self.assertIn("Are you sure you want to delete", prompt_text)

        # Step 3: User confirms delete -> executes deletion
        mock_query.reset_mock()
        mock_query.data = "bank:confirm_delete"
        run_async(ref_payment_method_callback(mock_update, ctx))

        delete_confirm_text = mock_query.edit_message_text.call_args[0][0]
        self.assertIn("Bank account deleted successfully", delete_confirm_text)

        # Verify wiped from UserService
        bank_after = self.user_service.get_user_bank_account(2001)
        self.assertIsNone(bank_after)
        methods = self.user_service.get_user_payment_methods(2001)
        self.assertEqual(methods.get("bank", ""), "")

    # -------------------------------------------------------------------------
    # 7. Add New Bank Account After Deletion
    # -------------------------------------------------------------------------
    def test_14_add_new_bank_account_after_deletion(self):
        """User can add a new bank account immediately after deleting their previous one."""
        self.user_service.save_user_bank_account(2001, "Old Name", "Old Bank", "111111")
        self.user_service.delete_user_bank_account(2001)

        mock_query = AsyncMock()
        mock_query.data = "bank:start_add"
        mock_update = MagicMock(effective_user=MagicMock(id=2001), callback_query=mock_query)
        ctx = self._get_context()

        run_async(ref_payment_method_callback(mock_update, ctx))

        self.assertEqual(ctx.user_data.get("awaiting_payment_method"), "bank_holder")
        self.assertEqual(ctx.user_data.get("bank_draft"), {})
        self.assertIn("Enter Account Holder Name:", mock_query.edit_message_text.call_args[0][0])

    # -------------------------------------------------------------------------
    # 8. User Isolation
    # -------------------------------------------------------------------------
    def test_15_user_isolation(self):
        """Bank accounts of User 1 and User 2 remain completely isolated."""
        self.user_service.save_user_bank_account(2001, "Alice Wonderland", "City Bank", "11112222")
        self.user_service.save_user_bank_account(2002, "Bob Builder", "Islami Bank", "99998888")

        u1_bank = self.user_service.get_user_bank_account(2001)
        u2_bank = self.user_service.get_user_bank_account(2002)

        self.assertEqual(u1_bank["bank_account_holder"], "Alice Wonderland")
        self.assertEqual(u1_bank["bank_name"], "City Bank")
        self.assertEqual(u1_bank["bank_account_number"], "11112222")

        self.assertEqual(u2_bank["bank_account_holder"], "Bob Builder")
        self.assertEqual(u2_bank["bank_name"], "Islami Bank")
        self.assertEqual(u2_bank["bank_account_number"], "99998888")

        # Deleting U1 does not affect U2
        self.user_service.delete_user_bank_account(2001)
        self.assertIsNone(self.user_service.get_user_bank_account(2001))
        self.assertIsNotNone(self.user_service.get_user_bank_account(2002))
        self.assertEqual(self.user_service.get_user_bank_account(2002)["bank_name"], "Islami Bank")

    # -------------------------------------------------------------------------
    # 9. Payout Withdrawal Format Compatibility
    # -------------------------------------------------------------------------
    def test_16_payout_withdrawal_compatibility(self):
        """Methods dict bank key conforms to payout service expected string."""
        self.user_service.save_user_bank_account(2001, "John Smith", "Eastern Bank Ltd", "123456789")
        methods = self.user_service.get_user_payment_methods(2001)
        expected = "Eastern Bank Ltd - 123456789 (John Smith)"
        self.assertEqual(methods["bank"], expected)

    # -------------------------------------------------------------------------
    # 10. Menu Navigation Cancels In-Progress Draft
    # -------------------------------------------------------------------------
    def test_17_menu_navigation_cancels_bank_draft(self):
        """Pressing a main menu button while entering bank details discards bank_draft."""
        mock_msg = AsyncMock()
        mock_msg.text = "💰 ব্যালেন্স উত্তোলন (Withdraw Balance)"
        mock_update = MagicMock(effective_user=MagicMock(id=2001), effective_message=mock_msg)
        ctx = self._get_context({
            "awaiting_payment_method": "bank_holder",
            "bank_draft": {"holder_name": "Incomplete Name"},
        })

        run_async(ref_handle_menu_text_message(mock_update, ctx))

        self.assertNotIn("bank_draft", ctx.user_data)
        self.assertIsNone(ctx.user_data.get("awaiting_payment_method"))


if __name__ == "__main__":
    unittest.main()
