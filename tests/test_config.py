"""
Unit tests for config.py.
"""

import os
import tempfile
import unittest
from pathlib import Path
from config import AppConfig, parse_admin_ids, load_config


class TestConfig(unittest.TestCase):
    """Test suite for configuration loading and validation."""

    def test_parse_admin_ids_valid(self):
        raw = "12345, 67890, 99999"
        parsed = parse_admin_ids(raw)
        self.assertEqual(parsed, {12345, 67890, 99999})

    def test_parse_admin_ids_empty(self):
        self.assertEqual(parse_admin_ids(""), set())
        self.assertEqual(parse_admin_ids("   "), set())

    def test_parse_admin_ids_with_invalid_entries(self):
        raw = "12345, invalid_id, 67890, "
        parsed = parse_admin_ids(raw)
        self.assertEqual(parsed, {12345, 67890})

    def test_is_admin(self):
        config = AppConfig(bot_token="dummy_token", admin_ids={111, 222})
        self.assertTrue(config.is_admin(111))
        self.assertTrue(config.is_admin(222))
        self.assertFalse(config.is_admin(333))

    def test_missing_token_raises_error(self):
        with tempfile.NamedTemporaryFile("w", delete=False) as tf:
            tf.write("DEFAULT_LANGUAGE=en\n")
            temp_path = Path(tf.name)

        old_val = os.environ.get("TELEGRAM_BOT_TOKEN")
        try:
            if "TELEGRAM_BOT_TOKEN" in os.environ:
                del os.environ["TELEGRAM_BOT_TOKEN"]
            with self.assertRaises(ValueError):
                load_config(env_path=temp_path)
        finally:
            if old_val is not None:
                os.environ["TELEGRAM_BOT_TOKEN"] = old_val
            try:
                temp_path.unlink()
            except OSError:
                pass

    def test_valid_custom_config(self):
        with tempfile.NamedTemporaryFile("w", delete=False) as tf:
            tf.write("TELEGRAM_BOT_TOKEN=test_token_123\n")
            tf.write("TELEGRAM_ADMIN_IDS=123,456\n")
            tf.write("DEFAULT_REWARD_BDT_PAISA=5000\n")
            tf.write("MIN_PAYOUT_BDT_PAISA=25000\n")
            tf.write("DEFAULT_LANGUAGE=en\n")
            temp_path = Path(tf.name)

        old_val = os.environ.get("TELEGRAM_BOT_TOKEN")
        try:
            cfg = load_config(env_path=temp_path)
            self.assertEqual(cfg.bot_token, "test_token_123")
            self.assertEqual(cfg.admin_ids, {123, 456})
            self.assertEqual(cfg.default_reward_bdt_paisa, 5000)
            self.assertEqual(cfg.min_payout_bdt_paisa, 25000)
            self.assertEqual(cfg.default_language, "en")
            self.assertEqual(cfg.port, 8080)
        finally:
            if old_val is not None:
                os.environ["TELEGRAM_BOT_TOKEN"] = old_val
            try:
                temp_path.unlink()
            except OSError:
                pass

    def test_port_configuration(self):
        old_port = os.environ.get("PORT")
        try:
            # 1. Custom valid port
            with tempfile.NamedTemporaryFile("w", delete=False) as tf:
                tf.write("TELEGRAM_BOT_TOKEN=test_token\nPORT=10000\n")
                p1 = Path(tf.name)
            try:
                cfg = load_config(env_path=p1)
                self.assertEqual(cfg.port, 10000)
            finally:
                p1.unlink(missing_ok=True)

            # 2. Invalid non-numeric port falls back to 8080
            with tempfile.NamedTemporaryFile("w", delete=False) as tf:
                tf.write("TELEGRAM_BOT_TOKEN=test_token\nPORT=not_a_number\n")
                p2 = Path(tf.name)
            try:
                cfg = load_config(env_path=p2)
                self.assertEqual(cfg.port, 8080)
            finally:
                p2.unlink(missing_ok=True)

            # 3. Out-of-range port falls back to 8080
            with tempfile.NamedTemporaryFile("w", delete=False) as tf:
                tf.write("TELEGRAM_BOT_TOKEN=test_token\nPORT=999999\n")
                p3 = Path(tf.name)
            try:
                cfg = load_config(env_path=p3)
                self.assertEqual(cfg.port, 8080)
            finally:
                p3.unlink(missing_ok=True)
        finally:
            if old_port is not None:
                os.environ["PORT"] = old_port
            elif "PORT" in os.environ:
                del os.environ["PORT"]


if __name__ == "__main__":
    unittest.main()
