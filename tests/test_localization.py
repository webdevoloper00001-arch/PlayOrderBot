"""
Unit tests for localization module, multilingual dictionaries (10 languages),
and language selection keyboards.
"""

import unittest
from app.localization.messages import MESSAGES, SUPPORTED_LANGUAGES, get_message
from app.handlers.keyboards import (
    get_main_menu_keyboard,
    get_admin_dashboard_keyboard,
    get_language_keyboard,
    LANGUAGE_OPTIONS,
)


class TestLocalization(unittest.TestCase):
    """Test suite for localization dictionary completeness, fallbacks, and keyboards."""

    def test_supported_languages_list(self):
        """Verify all 10 languages are listed in SUPPORTED_LANGUAGES."""
        expected = ["bn", "en", "hi", "ar", "ur", "es", "fr", "pt", "ru", "zh"]
        self.assertEqual(SUPPORTED_LANGUAGES, expected)
        for lang in expected:
            self.assertIn(lang, MESSAGES)

    def test_key_parity_between_bn_en_zh(self):
        """Ensure core keys in Bengali, English, and Chinese dictionaries are fully synced."""
        bn_keys = set(MESSAGES["bn"].keys())
        en_keys = set(MESSAGES["en"].keys())
        zh_keys = set(MESSAGES["zh"].keys())

        missing_in_en = bn_keys - en_keys
        missing_in_bn = en_keys - bn_keys
        self.assertEqual(missing_in_en, set(), f"Keys missing in English: {missing_in_en}")
        self.assertEqual(missing_in_bn, set(), f"Keys missing in Bengali: {missing_in_bn}")

        # Chinese must contain all primary menu buttons and onboarding keys
        core_keys = {
            "btn_main_menu", "btn_change_language", "btn_submit_order", "btn_my_orders",
            "btn_my_balance", "btn_withdraw", "onboarding_welcome", "select_language",
            "language_changed", "welcome", "menu_header"
        }
        missing_in_zh = core_keys - zh_keys
        self.assertEqual(missing_in_zh, set(), f"Core keys missing in Chinese: {missing_in_zh}")

    def test_all_10_languages_have_onboarding_and_menu_keys(self):
        """Verify that every one of the 10 supported languages has onboarding and change keys."""
        required_keys = [
            "btn_main_menu",
            "btn_change_language",
            "onboarding_welcome",
            "select_language",
            "language_changed",
            "welcome",
            "menu_header",
        ]
        for lang in SUPPORTED_LANGUAGES:
            for key in required_keys:
                self.assertIn(
                    key,
                    MESSAGES[lang],
                    f"Language '{lang}' is missing required key '{key}'",
                )

    def test_get_message_direct_and_interpolation(self):
        msg_bn = get_message("welcome", "bn", name="Rahim")
        msg_en = get_message("welcome", "en", name="Rahim")
        msg_zh = get_message("welcome", "zh", name="Rahim")

        self.assertIn("Rahim", msg_bn)
        self.assertIn("Rahim", msg_en)
        self.assertIn("Rahim", msg_zh)

    def test_get_message_fallback_for_partial_languages(self):
        """
        Verify that a key missing in a partial language dictionary
        cleanly falls back to English, then Bengali.
        """
        # "admin_dashboard_text" might not be translated in Hindi/Urdu,
        # but calling get_message should not return raw bracket or raise KeyError.
        val = get_message("admin_dashboard_text", "hi", total_users=5, pending_orders=2,
                          pending_payouts=1, total_credited_bdt="100.00", total_paid_bdt="50.00",
                          maintenance="No")
        self.assertTrue(len(val) > 0)
        self.assertNotIn("[admin_dashboard_text]", val)

    def test_get_message_fallback_for_unknown_key(self):
        msg = get_message("non_existent_key_12345", "bn")
        self.assertEqual(msg, "[non_existent_key_12345]")

    def test_main_menu_keyboard_structure(self):
        """Verifies that all 11 approved User buttons with exact 6-row layout are present."""
        for lang in ("bn", "en", "zh"):
            kb = get_main_menu_keyboard(lang)
            self.assertEqual(len(kb.inline_keyboard), 6, "Main menu must have exactly 6 rows")
            # Row 1: Submit Order full-width (1 button)
            self.assertEqual(len(kb.inline_keyboard[0]), 1)
            self.assertEqual(kb.inline_keyboard[0][0].callback_data, "menu:submit_order")
            # Row 3: 3 buttons (Withdraw | Withdraw Methods | History), Rows 2, 4, 5, 6: 2 buttons
            self.assertEqual(len(kb.inline_keyboard[1]), 2)
            self.assertEqual(len(kb.inline_keyboard[2]), 3)
            self.assertEqual(len(kb.inline_keyboard[3]), 2)
            self.assertEqual(len(kb.inline_keyboard[4]), 2)
            self.assertEqual(len(kb.inline_keyboard[5]), 2)
            total_buttons = sum(len(row) for row in kb.inline_keyboard)
            self.assertEqual(total_buttons, 12)
            callbacks = [btn.callback_data for row in kb.inline_keyboard for btn in row]
            expected_callbacks = [
                "menu:submit_order",
                "menu:my_orders",
                "menu:my_balance",
                "menu:withdraw",
                "menu:withdraw_methods",
                "menu:history",
                "menu:rewards_rates",
                "menu:refer_earn",
                "menu:my_profile",
                "menu:change_language",
                "menu:contact_admin",
                "menu:help_rules",
            ]
            self.assertEqual(callbacks, expected_callbacks)

    def test_admin_dashboard_keyboard_structure(self):
        """Verifies that all 20 required Admin buttons + Exit button are present."""
        for lang in ("bn", "en", "zh"):
            kb = get_admin_dashboard_keyboard(lang)
            total_buttons = sum(len(row) for row in kb.inline_keyboard)
            self.assertEqual(total_buttons, 21)

    def test_language_keyboard_options_count(self):
        """Verify LANGUAGE_OPTIONS has all 10 languages."""
        self.assertEqual(len(LANGUAGE_OPTIONS), 10)
        codes = [code for code, _ in LANGUAGE_OPTIONS]
        self.assertEqual(codes, SUPPORTED_LANGUAGES)

    def test_language_keyboard_onboarding_mode(self):
        """Onboarding keyboard must have 10 buttons (5 rows of 2), without Main Menu button."""
        kb = get_language_keyboard(current_lang="en", is_onboarding=True)
        self.assertEqual(len(kb.inline_keyboard), 5)
        total_buttons = sum(len(row) for row in kb.inline_keyboard)
        self.assertEqual(total_buttons, 10)
        # Verify all buttons are lang:set:<code>
        for row in kb.inline_keyboard:
            for btn in row:
                self.assertTrue(btn.callback_data.startswith("lang:set:"))

    def test_language_keyboard_settings_mode(self):
        """Settings keyboard must have 5 rows of 2 + 1 Back to Main Menu button (total 11 buttons)."""
        kb = get_language_keyboard(current_lang="bn", is_onboarding=False)
        self.assertEqual(len(kb.inline_keyboard), 6)  # 5 rows for langs + 1 row for Back
        total_buttons = sum(len(row) for row in kb.inline_keyboard)
        self.assertEqual(total_buttons, 11)
        self.assertEqual(kb.inline_keyboard[-1][0].callback_data, "menu:main")


if __name__ == "__main__":
    unittest.main()
