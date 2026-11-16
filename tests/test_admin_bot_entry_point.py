"""
Tests for Phase 4: Bot Entry Point & Admin Guard.

Verifies:
1. Authorized admin sees the Admin Panel button.
2. Unauthorized user does not see the button.
3. Admin button launches the correct Mini App URL.
4. Missing URL is handled safely.
5. Invalid URL is handled safely.
6. Regular users cannot access protected Admin API endpoints.
7. Existing Telegram Mini App authentication remains functional.
8. Existing session authentication and revocation remain functional.
9. Existing Contact Admin button remains unaffected.
10. Old chat-based Admin Panel remains completely absent.
"""

import hmac
import hashlib
import json
import os
from pathlib import Path
import time
import unittest
from unittest.mock import AsyncMock, MagicMock, patch
import urllib.parse

from telegram import InlineKeyboardMarkup, KeyboardButton, ReplyKeyboardMarkup, Update, User, Chat, Message
from telegram.ext import ContextTypes

from config import AppConfig, load_config, validate_admin_webapp_url
from app.handlers.keyboards import (
    get_reference_reply_keyboard,
    get_main_menu_keyboard,
    get_admin_webapp_button,
    get_admin_control_center_inline_keyboard,
)
from app.handlers.common import start_handler, menu_handler, callback_router
from app.handlers.admin_api import (
    verify_telegram_webapp_init_data,
    TelegramSignatureError,
    AdminSessionManager,
    NonceRegistry,
    handle_admin_api_request,
)


def _generate_valid_init_data(bot_token: str, user_dict: dict, auth_date: int = None) -> str:
    """Helper to generate cryptographically valid Telegram WebApp initData."""
    if auth_date is None:
        auth_date = int(time.time())
    user_json = json.dumps(user_dict, separators=(",", ":"))
    pairs = [
        ("auth_date", str(auth_date)),
        ("query_id", "AAG_test_qid"),
        ("user", user_json),
    ]
    sorted_pairs = sorted(pairs, key=lambda p: p[0])
    data_check_string = "\n".join(f"{k}={v}" for k, v in sorted_pairs)
    secret_key = hmac.new(b"WebAppData", bot_token.encode("utf-8"), hashlib.sha256).digest()
    mac = hmac.new(secret_key, data_check_string.encode("utf-8"), hashlib.sha256).hexdigest()
    query_parts = [f"{k}={urllib.parse.quote(v)}" for k, v in pairs]
    query_parts.append(f"hash={mac}")
    return "&".join(query_parts)


class TestAdminBotEntryPoint(unittest.TestCase):
    """Unit tests for Phase 4 Admin Entry Point and Guard."""

    def setUp(self):
        self.bot_token = "123456789:ABCDefGhIJKlmNoPQRsTUVwxyZ"
        self.admin_id = 99887766
        self.non_admin_id = 11223344
        self.admin_url = "https://playorderbot-83v8.onrender.com/admin"
        self.cfg = AppConfig(
            bot_token=self.bot_token,
            admin_ids={self.admin_id},
            admin_webapp_url=self.admin_url,
            enable_admin_panel=True,
            enable_admin_api=True,
        )

    # 1. Authorized admin sees the Admin Panel button
    def test_01_authorized_admin_sees_admin_panel_button(self):
        """Verified admin receives the WebApp button in both reply and inline menus."""
        # A. Reply keyboard: Row 6 contains Admin Control Center
        reply_kb = get_reference_reply_keyboard(lang="en", config=self.cfg, user_id=self.admin_id)
        has_admin_btn = False
        for row in reply_kb.keyboard:
            for btn in row:
                if getattr(btn, "web_app", None) and btn.web_app.url == self.admin_url:
                    has_admin_btn = True
                    self.assertIn("Admin Control Center", btn.text)
        self.assertTrue(has_admin_btn, "Admin should see WebApp button in reference reply keyboard")

        # B. Inline main menu: top row contains Admin Control Center
        inline_kb = get_main_menu_keyboard(lang="en", config=self.cfg, user_id=self.admin_id)
        has_admin_inline = False
        for row in inline_kb.inline_keyboard:
            for btn in row:
                if getattr(btn, "web_app", None) and btn.web_app.url == self.admin_url:
                    has_admin_inline = True
                    self.assertIn("Admin Control Center", btn.text)
        self.assertTrue(has_admin_inline, "Admin should see WebApp button in main menu inline keyboard")

    # 2. Unauthorized user does not see the button
    def test_02_unauthorized_user_does_not_see_button(self):
        """Regular users never receive any admin WebApp button."""
        # A. Reply keyboard: zero WebApp buttons
        reply_kb = get_reference_reply_keyboard(lang="en", config=self.cfg, user_id=self.non_admin_id)
        for row in reply_kb.keyboard:
            for btn in row:
                self.assertIsNone(getattr(btn, "web_app", None))
                self.assertNotIn("Admin Control Center", btn.text)
        self.assertEqual(len(reply_kb.keyboard), 5, "Standard user reply keyboard must have exactly 5 rows")

        # B. Inline main menu: zero WebApp buttons
        inline_kb = get_main_menu_keyboard(lang="en", config=self.cfg, user_id=self.non_admin_id)
        for row in inline_kb.inline_keyboard:
            for btn in row:
                self.assertIsNone(getattr(btn, "web_app", None))
                self.assertNotIn("Admin Control Center", btn.text)

    # 3. Admin button launches the correct Mini App URL
    def test_03_admin_button_launches_correct_mini_app_url(self):
        """Button web_app attribute points to the exact validated configured URL."""
        btn = get_admin_webapp_button(self.admin_url, lang="en")
        self.assertIsNotNone(btn.web_app)
        self.assertEqual(btn.web_app.url, self.admin_url)
        self.assertEqual(btn.text, "📊 Admin Control Center")

        # Check Bengali localization
        btn_bn = get_admin_webapp_button(self.admin_url, lang="bn")
        self.assertIn("অ্যাডমিন কন্ট্রোল সেন্টার", btn_bn.text)
        self.assertEqual(btn_bn.web_app.url, self.admin_url)

    # 4. Missing URL is handled safely
    def test_04_missing_url_handled_safely(self):
        """When URL is empty, None, or whitespace, no button is shown and no crash occurs."""
        for empty_val in [None, "", "   "]:
            cfg_empty = AppConfig(
                bot_token=self.bot_token,
                admin_ids={self.admin_id},
                admin_webapp_url=empty_val,
            )
            self.assertIsNone(cfg_empty.get_admin_webapp_url())
            self.assertIsNone(get_admin_control_center_inline_keyboard(empty_val))

            # Reply keyboard: no button appended
            kb = get_reference_reply_keyboard(lang="en", config=cfg_empty, user_id=self.admin_id)
            self.assertEqual(len(kb.keyboard), 5)
            for row in kb.keyboard:
                for btn in row:
                    self.assertIsNone(getattr(btn, "web_app", None))

            # Inline keyboard: no button prepended
            ikb = get_main_menu_keyboard(lang="en", config=cfg_empty, user_id=self.admin_id)
            for row in ikb.inline_keyboard:
                for btn in row:
                    self.assertIsNone(getattr(btn, "web_app", None))

    # 5. Invalid URL is handled safely
    def test_05_invalid_url_handled_safely(self):
        """Malformed or dangerous URLs are rejected by validator and omitted from UI."""
        invalid_urls = [
            "javascript:alert(1)",
            "ftp://example.com/admin",
            "not-a-url",
            "https://",
            "https://user:password@malicious.com/admin",  # Reject userinfo
            "http://",
        ]
        for inv in invalid_urls:
            self.assertIsNone(validate_admin_webapp_url(inv), f"Should reject invalid URL: {inv}")
            self.assertIsNone(get_admin_control_center_inline_keyboard(inv))
            with self.assertRaises(ValueError):
                get_admin_webapp_button(inv)

    # 6. Regular users cannot access protected Admin API endpoints
    def test_06_regular_users_cannot_access_protected_admin_api_endpoints(self):
        """Non-admin initData or request is rejected by Admin API with 403 Forbidden."""
        non_admin_init_data = _generate_valid_init_data(
            self.bot_token,
            {"id": self.non_admin_id, "first_name": "NonAdmin"},
        )
        body = json.dumps({"init_data": non_admin_init_data}).encode("utf-8")
        headers = {
            "Content-Type": "application/json",
            "Content-Length": str(len(body)),
        }
        status, resp_headers, resp_body = handle_admin_api_request(
            method="POST",
            path="/api/admin/auth/session",
            headers=headers,
            body_bytes=body,
            bot_token=self.bot_token,
            admin_ids=self.cfg.admin_ids,
        )
        self.assertEqual(status, 403)
        data = json.loads(resp_body.decode("utf-8"))
        self.assertFalse(data.get("success"))
        self.assertIn("forbidden", data.get("error", "").lower())

    # 7. Existing Telegram Mini App authentication remains functional
    def test_07_existing_telegram_mini_app_authentication_remains_functional(self):
        """Authorized admin initData verifies correctly and rejects tampered data."""
        admin_init_data = _generate_valid_init_data(
            self.bot_token,
            {"id": self.admin_id, "first_name": "AdminUser"},
        )
        verified = verify_telegram_webapp_init_data(
            admin_init_data,
            bot_token=self.bot_token,
            admin_ids=self.cfg.admin_ids,
        )
        self.assertIsNotNone(verified)
        self.assertEqual(verified.user_id, self.admin_id)

        # Tampered initData must be rejected with TelegramSignatureError
        tampered = admin_init_data.replace("AdminUser", "HackerUser")
        with self.assertRaises(TelegramSignatureError):
            verify_telegram_webapp_init_data(
                tampered,
                bot_token=self.bot_token,
                admin_ids=self.cfg.admin_ids,
            )

    # 8. Existing session authentication and revocation remain functional
    def test_08_existing_session_authentication_and_revocation_remain_functional(self):
        """Admin can authenticate for session, make API calls, and revoke session."""
        mgr = AdminSessionManager()
        raw_token, session = mgr.create_session(self.admin_id, {"id": self.admin_id, "first_name": "Admin"})
        self.assertIsNotNone(raw_token)

        # Token validates successfully
        val_session = mgr.validate_session(raw_token)
        self.assertIsNotNone(val_session)
        self.assertEqual(val_session.user_id, self.admin_id)

        # Token works for POST /api/admin/auth/refresh
        headers = {"Authorization": f"Bearer {raw_token}"}
        status, _, resp_body = handle_admin_api_request(
            method="POST",
            path="/api/admin/auth/refresh",
            headers=headers,
            body_bytes=b"{}",
            bot_token=self.bot_token,
            admin_ids=self.cfg.admin_ids,
            session_manager=mgr,
        )
        self.assertEqual(status, 200)

        # Revocation makes token unusable immediately
        self.assertTrue(mgr.revoke_session(raw_token))
        self.assertIsNone(mgr.validate_session(raw_token))

        status_revoked, _, _ = handle_admin_api_request(
            method="POST",
            path="/api/admin/auth/refresh",
            headers=headers,
            body_bytes=b"{}",
            bot_token=self.bot_token,
            admin_ids=self.cfg.admin_ids,
            session_manager=mgr,
        )
        self.assertEqual(status_revoked, 401)

    # 9. Existing Contact Admin button remains unaffected
    def test_09_existing_contact_admin_button_remains_unaffected(self):
        """User support 'Contact Admin' button remains in Row 5 for all users."""
        for uid in [None, self.non_admin_id, self.admin_id]:
            kb = get_reference_reply_keyboard(lang="en", config=self.cfg, user_id=uid)
            row5_texts = [btn.text for btn in kb.keyboard[4]]
            self.assertTrue(
                any("Contact Admin" in t for t in row5_texts),
                f"Contact Admin must remain in Row 5 for user_id={uid}",
            )

    # 10. Old chat-based Admin Panel remains absent
    def test_10_old_chat_based_admin_panel_remains_absent(self):
        """bot.py must have zero admin commands, and admin_handlers module must not exist."""
        import bot

        self.assertFalse(hasattr(bot, "admin_handler"))
        self.assertFalse(hasattr(bot, "admin_command"))
        self.assertFalse(hasattr(bot, "show_admin_panel"))

        # Verify admin_handlers.py is not present on disk
        self.assertFalse(Path("app/handlers/admin_handlers.py").exists())
        self.assertFalse(Path("functions/app/handlers/admin_handlers.py").exists())


class TestAdminBotHandlers(unittest.IsolatedAsyncioTestCase):
    """Async handler tests for /start and /menu admin entry points."""

    def setUp(self):
        self.admin_id = 99887766
        self.non_admin_id = 11223344
        self.admin_url = "https://playorderbot-83v8.onrender.com/admin"
        self.cfg = AppConfig(
            bot_token="123456789:ABCDefGhIJKlmNoPQRsTUVwxyZ",
            admin_ids={self.admin_id},
            admin_webapp_url=self.admin_url,
            enable_admin_panel=True,
        )

    def _build_context(self):
        ctx = MagicMock(spec=ContextTypes.DEFAULT_TYPE)
        ctx.bot_data = {"config": self.cfg}
        ctx.user_data = {"lang": "en"}
        return ctx

    async def test_admin_menu_handler_sends_webapp_button(self):
        """Admin sending /menu receives inline WebApp button."""
        update = MagicMock()
        user = MagicMock()
        user.id = self.admin_id
        user.first_name = "Admin"
        update.effective_user = user
        msg = AsyncMock()
        update.effective_message = msg

        ctx = self._build_context()
        await menu_handler(update, ctx)

        # Message reply_text was called
        self.assertTrue(msg.reply_text.called)
        # Check that one of the calls included the admin inline WebApp button
        found_admin_button = False
        for call in msg.reply_text.call_args_list:
            markup = call.kwargs.get("reply_markup") or (call.args[1] if len(call.args) > 1 else None)
            if isinstance(markup, InlineKeyboardMarkup):
                for row in markup.inline_keyboard:
                    for btn in row:
                        if getattr(btn, "web_app", None) and btn.web_app.url == self.admin_url:
                            found_admin_button = True
        self.assertTrue(found_admin_button, "Admin should receive inline WebApp button on /menu")

    async def test_non_admin_menu_handler_never_sends_webapp_button(self):
        """Non-admin sending /menu receives standard menu with zero admin buttons."""
        update = MagicMock()
        user = MagicMock()
        user.id = self.non_admin_id
        user.first_name = "RegularUser"
        update.effective_user = user
        msg = AsyncMock()
        update.effective_message = msg

        ctx = self._build_context()
        await menu_handler(update, ctx)

        # Exactly 1 message sent
        self.assertEqual(msg.reply_text.call_count, 1)
        markup = msg.reply_text.call_args.kwargs.get("reply_markup")
        self.assertIsInstance(markup, ReplyKeyboardMarkup)
        for row in markup.keyboard:
            for btn in row:
                self.assertIsNone(getattr(btn, "web_app", None))
                self.assertNotIn("Admin Control Center", btn.text)


if __name__ == "__main__":
    unittest.main()
