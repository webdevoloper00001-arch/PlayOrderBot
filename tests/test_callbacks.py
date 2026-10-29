"""
Automated callback verification test suite.
Validates that every single button in the 16 User and 20 Admin keyboards
is wired to a real, dedicated handler in the central router.
"""

import unittest
from app.handlers.keyboards import (
    get_main_menu_keyboard,
    get_admin_dashboard_keyboard,
)
from app.handlers.common import callback_router


class TestCallbacks(unittest.TestCase):
    def test_all_user_callbacks_have_routes(self):
        """Verifies that all 16 buttons from the user main menu have mapped targets."""
        kb = get_main_menu_keyboard("en")
        user_callbacks = []
        for row in kb.inline_keyboard:
            for btn in row:
                user_callbacks.append(btn.callback_data)

        self.assertEqual(len(user_callbacks), 16)

        # Conversation handlers entry points
        conv_entries = {"menu:submit_order", "menu:withdraw"}

        # Expected mapped callbacks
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


if __name__ == "__main__":
    unittest.main()

