"""
Unit tests for localization module and bilingual dictionaries.
"""

import unittest
from app.localization.messages import MESSAGES, get_message
from app.handlers.keyboards import (
    get_main_menu_keyboard,
    get_admin_dashboard_keyboard,
    get_language_keyboard,
    get_back_to_menu_keyboard,
)


class TestLocalization(unittest.TestCase):
    """Test suite for localization dictionary completeness and interpolation."""

    def test_key_parity_between_bn_and_en(self):
        """Ensure all keys in Bengali dictionary exist in English and vice versa."""
        bn_keys = set(MESSAGES["bn"].keys())
        en_keys = set(MESSAGES["en"].keys())

        missing_in_en = bn_keys - en_keys
        missing_in_bn = en_keys - bn_keys

        self.assertEqual(
            missing_in_en, set(),
            f"Keys missing in English localization: {missing_in_en}"
        )
        self.assertEqual(
            missing_in_bn, set(),
            f"Keys missing in Bengali localization: {missing_in_bn}"
        )

    def test_get_message_direct(self):
        msg_bn = get_message("btn_cancel", "bn")
        msg_en = get_message("btn_cancel", "en")

        self.assertIn("বাতিল", msg_bn)
        self.assertIn("Cancel", msg_en)

    def test_get_message_interpolation(self):
        msg_bn = get_message("welcome", "bn", name="Rahim")
        msg_en = get_message("welcome", "en", name="Rahim")

        self.assertIn("Rahim", msg_bn)
        self.assertIn("Rahim", msg_en)

    def test_get_message_fallback_for_unknown_key(self):
        msg = get_message("non_existent_key_12345", "bn")
        self.assertEqual(msg, "[non_existent_key_12345]")

    def test_main_menu_keyboard_structure(self):
        """Verifies that all 16 required User buttons are present."""
        for lang in ("bn", "en"):
            kb = get_main_menu_keyboard(lang)
            total_buttons = sum(len(row) for row in kb.inline_keyboard)
            self.assertEqual(total_buttons, 16)

    def test_admin_dashboard_keyboard_structure(self):
        """Verifies that all 20 required Admin buttons + Exit button are present."""
        for lang in ("bn", "en"):
            kb = get_admin_dashboard_keyboard(lang)
            total_buttons = sum(len(row) for row in kb.inline_keyboard)
            self.assertEqual(total_buttons, 21)  # 20 operational buttons + 1 exit button

    def test_language_keyboard_structure(self):
        for lang in ("bn", "en"):
            kb = get_language_keyboard(lang)
            self.assertEqual(len(kb.inline_keyboard), 2)


if __name__ == "__main__":
    unittest.main()
