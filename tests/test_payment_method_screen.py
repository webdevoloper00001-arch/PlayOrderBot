"""
Unit tests verifying the Payment Method management screen keyboard layout.
Confirms:
1. '✏️ Edit CellFin' and '➕ Add CellFin' are no longer present on the Payment Method keyboard.
2. The remaining 4 buttons (bKash, Nagad, Bank, Binance) remain present and operational.
3. Both 'Edit' and 'Add' states for bKash, Nagad, Bank, and Binance render as expected.
4. CellFin backend logic, user service data, and payout methods remain intact.
"""

import asyncio
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import AsyncMock, MagicMock

from telegram import Update, User, Message, Chat
from app.handlers.keyboards import get_payment_method_keyboard
from app.handlers.user_handlers import ref_handle_payment_method
from app.database.connection import Database
from app.database.firestore_repo import FirestoreRepository
from app.services.user_service import UserService
from app.services.settings_service import SettingsService


class TestPaymentMethodScreenKeyboard(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.db_path = os.path.join(self.temp_dir.name, "test_pm.db")
        self.db = Database(Path(self.db_path))
        self.repo = FirestoreRepository(use_mock=True)
        self.user_service = UserService(db=self.db, firestore_repo=self.repo)
        self.settings_service = SettingsService(db=self.db, firestore_repo=self.repo)

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_01_cellfin_button_removed_when_user_has_cellfin(self):
        """Even when has_cellfin=True, no CellFin button is present on the keyboard."""
        kb = get_payment_method_keyboard(
            has_bkash=True,
            has_nagad=False,
            has_cellfin=True,
            has_bank=False,
        )
        all_buttons = [btn for row in kb.inline_keyboard for btn in row]
        button_texts = [btn.text for btn in all_buttons]
        callback_datas = [btn.callback_data for btn in all_buttons]

        # Confirm CellFin is removed
        for text in button_texts:
            self.assertNotIn("CellFin", text)
            self.assertNotIn("cellfin", text.lower())
        self.assertNotIn("pay_method:cellfin", callback_datas)

        # Confirm the other 4 expected buttons are present (Preferred Method button is removed)
        self.assertIn("✏️ Edit bKash", button_texts)
        self.assertIn("➕ Add Nagad", button_texts)
        self.assertIn("➕ Add Bank", button_texts)
        self.assertIn("✏️ Edit Binance", button_texts)
        self.assertNotIn("⭐ Choose preferred method", button_texts)
        self.assertNotIn("pay_pref:choose", callback_datas)
        self.assertEqual(len(all_buttons), 4)

    def test_02_cellfin_button_removed_when_user_has_no_cellfin(self):
        """When has_cellfin=False, no CellFin button is present on the keyboard."""
        kb = get_payment_method_keyboard(
            has_bkash=False,
            has_nagad=True,
            has_cellfin=False,
            has_bank=True,
        )
        all_buttons = [btn for row in kb.inline_keyboard for btn in row]
        button_texts = [btn.text for btn in all_buttons]
        callback_datas = [btn.callback_data for btn in all_buttons]

        # Confirm CellFin is removed
        for text in button_texts:
            self.assertNotIn("CellFin", text)
        self.assertNotIn("pay_method:cellfin", callback_datas)

        # Confirm the other 4 expected buttons in their alternate state
        self.assertIn("➕ Add bKash", button_texts)
        self.assertIn("✏️ Edit Nagad", button_texts)
        self.assertIn("✏️ Edit Bank", button_texts)
        self.assertIn("✏️ Edit Binance", button_texts)
        self.assertNotIn("⭐ Choose preferred method", button_texts)
        self.assertNotIn("pay_pref:choose", callback_datas)
        self.assertEqual(len(all_buttons), 4)

    def test_03_ref_handle_payment_method_screen_render(self):
        """Verify the full screen render uses the updated keyboard without CellFin or Preferred Method."""
        user_id = 888777
        self.user_service.get_or_create_user(telegram_id=user_id, username="pm_user", first_name="PM")
        self.user_service.set_user_payment_method(telegram_id=user_id, method_type="bkash", account_value="01712345678")

        update = MagicMock(spec=Update)
        tg_user = MagicMock(spec=User)
        tg_user.id = user_id
        tg_user.username = "pm_user"
        tg_user.first_name = "PM"
        update.effective_user = tg_user

        chat = MagicMock(spec=Chat)
        chat.id = user_id
        update.effective_chat = chat

        message = MagicMock(spec=Message)
        message.reply_text = AsyncMock()
        update.effective_message = message
        update.callback_query = None

        context = MagicMock()
        context.user_data = {}
        context.bot_data = {
            "db": self.db,
            "firestore_repo": self.repo,
            "user_service": self.user_service,
            "settings_service": self.settings_service,
        }

        asyncio.run(ref_handle_payment_method(update, context))

        update.effective_message.reply_text.assert_called_once()
        _, kwargs = update.effective_message.reply_text.call_args
        reply_markup = kwargs.get("reply_markup")
        self.assertIsNotNone(reply_markup)

        all_rendered_buttons = [btn for row in reply_markup.inline_keyboard for btn in row]
        button_texts = [btn.text for btn in all_rendered_buttons]
        callback_datas = [btn.callback_data for btn in all_rendered_buttons]

        # Verify CellFin button is NOT in the keyboard markup
        for text in button_texts:
            self.assertNotIn("CellFin", text)
        self.assertNotIn("pay_method:cellfin", callback_datas)

        # Verify the 4 active buttons without Choose preferred method
        self.assertIn("✏️ Edit bKash", button_texts)
        self.assertIn("➕ Add Nagad", button_texts)
        self.assertIn("➕ Add Bank", button_texts)
        self.assertIn("✏️ Edit Binance", button_texts)
        self.assertNotIn("⭐ Choose preferred method", button_texts)
        self.assertNotIn("pay_pref:choose", callback_datas)
        self.assertEqual(len(all_rendered_buttons), 4)

    def test_04_cellfin_backend_data_retrieval_preserved(self):
        """Verify that CellFin backend user data storage and retrieval is untouched for historical data."""
        user_id = 999888
        self.user_service.get_or_create_user(telegram_id=user_id, username="cellfin_user", first_name="CU")
        # Direct repository insertion simulating legacy / historical CellFin data
        self.repo.set_user_payment_method(user_id, "cellfin", "01511223344")
        self.user_service._runtime_payment_methods.pop(user_id, None)

        methods = self.user_service.get_user_payment_methods(user_id)
        self.assertEqual(methods.get("cellfin"), "01511223344")


if __name__ == "__main__":
    unittest.main()
