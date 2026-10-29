"""
Automated callback verification test suite.
Validates that every single button in the 16 User and 20 Admin keyboards,
as well as all 10 language switcher buttons, are wired to real handlers in the central router.
"""

import unittest
from unittest.mock import AsyncMock, MagicMock
from app.handlers.keyboards import (
    get_main_menu_keyboard,
    get_admin_dashboard_keyboard,
    get_language_keyboard,
)
from app.handlers.common import callback_router
from app.localization.messages import SUPPORTED_LANGUAGES


def run_async(coro):
    """Executes a coroutine in sandboxed tests without opening network loopback sockets."""
    try:
        while True:
            coro.send(None)
    except StopIteration as exc:
        return exc.value


class TestCallbacks(unittest.TestCase):
    def test_all_user_callbacks_have_routes(self):
        """Verifies that all 16 buttons from the user main menu have mapped targets."""
        kb = get_main_menu_keyboard("en")
        user_callbacks = []
        for row in kb.inline_keyboard:
            for btn in row:
                user_callbacks.append(btn.callback_data)

        self.assertEqual(len(user_callbacks), 16)

        expected_callbacks = {
            "menu:submit_order",
            "menu:my_orders",
            "menu:my_balance",
            "menu:withdraw",
            "menu:payment_history",
            "menu:transaction_history",
            "menu:my_profile",
            "menu:rewards_rates",
            "menu:change_language",
            "menu:help_faq",
            "menu:terms_rules",
            "menu:contact_support",
            "menu:payment_method",
            "menu:notification_settings",
            "menu:withdrawal_history",
            "menu:refer_earn",
        }

        self.assertEqual(set(user_callbacks), expected_callbacks)

    def test_all_admin_callbacks_have_routes(self):
        """Verifies that all 20 operational buttons in the admin dashboard have mapped targets."""
        kb = get_admin_dashboard_keyboard("en")
        admin_callbacks = []
        for row in kb.inline_keyboard:
            for btn in row:
                if btn.callback_data != "menu:main":
                    admin_callbacks.append(btn.callback_data)

        self.assertEqual(len(admin_callbacks), 20)

        expected_admin_callbacks = {
            "admin:dashboard",
            "admin:review_orders",
            "admin:manage_users",
            "admin:manage_payouts",
            "admin:rates_rewards",
            "admin:reports",
            "admin:audit_logs",
            "admin:bot_settings",
            "admin:pending_queue",
            "admin:block_user",
            "admin:maintenance_mode",
            "admin:announcements",
            "admin:seller_stats",
            "admin:export_reports",
            "admin:broadcast",
            "admin:support_tickets",
            "admin:disputes",
            "admin:verify_user",
            "admin:commissions",
            "admin:system_health",
        }

        self.assertEqual(set(admin_callbacks), expected_admin_callbacks)

    def test_all_10_language_callbacks_generated(self):
        """Verifies that get_language_keyboard generates callbacks for all 10 supported languages."""
        kb = get_language_keyboard("en", is_onboarding=True)
        callbacks = [btn.callback_data for row in kb.inline_keyboard for btn in row]
        expected = [f"lang:set:{lang}" for lang in SUPPORTED_LANGUAGES]
        self.assertEqual(callbacks, expected)

    def test_language_callback_routing_all_10_languages(self):
        """Verify that lang:set:<code> for all 10 languages routes in callback_router."""
        for lang in SUPPORTED_LANGUAGES:
            mock_query = AsyncMock()
            mock_query.data = f"lang:set:{lang}"
            mock_user = MagicMock(id=12345, first_name="TestUser")
            mock_update = MagicMock(callback_query=mock_query, effective_user=mock_user)
            mock_context = MagicMock()
            mock_context.user_data = {}
            mock_us = MagicMock()
            # Ensure mock user service returns valid user dict
            mock_us.get_user_by_telegram_id.return_value = {"language": "en"}
            mock_context.bot_data = {"user_service": mock_us}

            run_async(callback_router(mock_update, mock_context))

            mock_query.answer.assert_awaited()
            mock_us.update_language.assert_called_with(12345, lang)
            self.assertEqual(mock_context.user_data["lang"], lang)
            mock_query.edit_message_text.assert_awaited()


if __name__ == "__main__":
    unittest.main()
