"""
Unit and integration test suite for Telegram Mini App cryptographic authentication (Phase 2).

Covers all 20 required verification scenarios:
1. Valid Telegram signature.
2. Invalid signature.
3. Missing hash.
4. Tampered user data.
5. Incorrect Bot Token.
6. Valid Admin identity.
7. Valid non-Admin identity.
8. Missing user object.
9. Malformed user JSON.
10. Missing Telegram ID.
11. Invalid Telegram ID.
12. Missing auth_date.
13. Expired initData.
14. Future auth_date beyond 30 seconds.
15. Future auth_date within allowed clock skew.
16. Malformed auth_date.
17. Missing Bot Token.
18. Missing Admin configuration.
19. Malformed URL-encoded payload.
20. Ensure raw initData and Bot Token are not written to logs.

Plus UTF-8 handling, multiple hash detection, and HTTP API integration.
"""

import hashlib
import hmac
import json
import logging
import os
import time
import unittest
from unittest.mock import patch
import urllib.parse

from app.handlers.admin_api import (
    ConfigurationError,
    MAX_FUTURE_CLOCK_SKEW_SECONDS,
    MAX_INIT_DATA_AGE_SECONDS,
    TelegramAuthError,
    TelegramForbiddenError,
    TelegramPayloadError,
    TelegramSignatureError,
    TelegramTimestampError,
    VerifiedTelegramAuth,
    handle_admin_api_request,
    is_authorized_admin,
    verify_telegram_webapp_init_data,
)
from app.webhook import handle_webhook_request


def create_signed_init_data(
    bot_token: str,
    user_dict: dict | None = None,
    auth_date: int | None = None,
    extra_params: dict | None = None,
    tamper_hash: bool = False,
    tamper_user: bool = False,
    omit_hash: bool = False,
    omit_user: bool = False,
    omit_auth_date: bool = False,
    duplicate_hash: bool = False,
) -> str:
    """Helper to generate signed Telegram.WebApp.initData query strings."""
    params: dict[str, str] = {}

    if extra_params:
        for k, v in extra_params.items():
            params[str(k)] = str(v)

    if not omit_auth_date:
        params["auth_date"] = str(auth_date if auth_date is not None else int(time.time()))

    if not omit_user:
        user_val = user_dict if user_dict is not None else {"id": 12345678, "first_name": "Admin"}
        params["user"] = json.dumps(user_val, separators=(",", ":"))

    # Construct data_check_string
    sorted_pairs = sorted(params.items(), key=lambda item: item[0])
    data_check_string = "\n".join(f"{k}={v}" for k, v in sorted_pairs)

    # Derive secret key: HMAC_SHA256(b"WebAppData", BOT_TOKEN)
    secret_key = hmac.new(b"WebAppData", bot_token.encode("utf-8"), hashlib.sha256).digest()
    computed_hash = hmac.new(secret_key, data_check_string.encode("utf-8"), hashlib.sha256).hexdigest()

    if tamper_hash:
        # Alter last character of hash
        computed_hash = computed_hash[:-1] + ("0" if computed_hash[-1] != "0" else "1")

    if tamper_user and "user" in params:
        # Replace user content after hash was computed
        tampered_user = {"id": 99999999, "first_name": "Attacker"}
        params["user"] = json.dumps(tampered_user, separators=(",", ":"))

    if not omit_hash:
        params["hash"] = computed_hash

    # URL-encode query string
    qs = urllib.parse.urlencode(params)
    if duplicate_hash:
        qs += f"&hash={computed_hash}"

    return qs


class TestTelegramMiniAppAuth(unittest.TestCase):
    """Test suite covering all cryptographic and authorization requirements for TMA initData."""

    def setUp(self):
        self.bot_token = "123456789:ABCdefGHIjklMNOpqrSTUvwxYZ_test_tok"
        self.admin_id = 987654321
        self.non_admin_id = 1122334455
        self.fixed_now = 1700000000.0

        self.env_patcher = patch.dict(
            os.environ,
            {
                "TELEGRAM_BOT_TOKEN": self.bot_token,
                "TELEGRAM_ADMIN_IDS": str(self.admin_id),
            },
        )
        self.env_patcher.start()

    def tearDown(self):
        self.env_patcher.stop()

    # -------------------------------------------------------------------------
    # 1. Valid Telegram signature
    # -------------------------------------------------------------------------
    def test_01_valid_telegram_signature(self):
        """Valid initData returns VerifiedTelegramAuth with correct user and timestamps."""
        init_data = create_signed_init_data(
            bot_token=self.bot_token,
            user_dict={"id": self.admin_id, "first_name": "Super", "username": "admin_user"},
            auth_date=int(self.fixed_now) - 60,
        )
        result = verify_telegram_webapp_init_data(init_data, now_ts=self.fixed_now)
        self.assertIsInstance(result, VerifiedTelegramAuth)
        self.assertEqual(result.user_id, self.admin_id)
        self.assertEqual(result.user["first_name"], "Super")
        self.assertEqual(result.auth_date, int(self.fixed_now) - 60)
        self.assertEqual(len(result.received_hash), 64)

    # -------------------------------------------------------------------------
    # 2. Invalid signature
    # -------------------------------------------------------------------------
    def test_02_invalid_signature(self):
        """Tampered signature hash raises TelegramSignatureError with 401."""
        init_data = create_signed_init_data(
            bot_token=self.bot_token,
            user_dict={"id": self.admin_id},
            auth_date=int(self.fixed_now),
            tamper_hash=True,
        )
        with self.assertRaises(TelegramSignatureError) as ctx:
            verify_telegram_webapp_init_data(init_data, now_ts=self.fixed_now)
        self.assertEqual(ctx.exception.status_code, 401)
        self.assertEqual(ctx.exception.error_code, "invalid_signature")

    # -------------------------------------------------------------------------
    # 3. Missing hash
    # -------------------------------------------------------------------------
    def test_03_missing_hash(self):
        """initData without hash parameter raises TelegramSignatureError."""
        init_data = create_signed_init_data(
            bot_token=self.bot_token,
            user_dict={"id": self.admin_id},
            auth_date=int(self.fixed_now),
            omit_hash=True,
        )
        with self.assertRaises(TelegramSignatureError) as ctx:
            verify_telegram_webapp_init_data(init_data, now_ts=self.fixed_now)
        self.assertEqual(ctx.exception.status_code, 401)

    # -------------------------------------------------------------------------
    # 4. Tampered user data
    # -------------------------------------------------------------------------
    def test_04_tampered_user_data(self):
        """Altering user data after signing breaks HMAC and raises TelegramSignatureError."""
        init_data = create_signed_init_data(
            bot_token=self.bot_token,
            user_dict={"id": self.admin_id},
            auth_date=int(self.fixed_now),
            tamper_user=True,
        )
        with self.assertRaises(TelegramSignatureError) as ctx:
            verify_telegram_webapp_init_data(init_data, now_ts=self.fixed_now)
        self.assertEqual(ctx.exception.status_code, 401)

    # -------------------------------------------------------------------------
    # 5. Incorrect Bot Token
    # -------------------------------------------------------------------------
    def test_05_incorrect_bot_token(self):
        """initData signed with another token is rejected by the server."""
        attacker_token = "999999999:AttackerBogusToken_xyz123"
        init_data = create_signed_init_data(
            bot_token=attacker_token,
            user_dict={"id": self.admin_id},
            auth_date=int(self.fixed_now),
        )
        with self.assertRaises(TelegramSignatureError) as ctx:
            verify_telegram_webapp_init_data(init_data, now_ts=self.fixed_now)
        self.assertEqual(ctx.exception.status_code, 401)

    # -------------------------------------------------------------------------
    # 6. Valid Admin identity
    # -------------------------------------------------------------------------
    def test_06_valid_admin_identity(self):
        """User ID present in TELEGRAM_ADMIN_IDS passes authorization."""
        self.assertTrue(is_authorized_admin(self.admin_id))
        init_data = create_signed_init_data(
            bot_token=self.bot_token,
            user_dict={"id": self.admin_id, "first_name": "Primary Admin"},
            auth_date=int(self.fixed_now),
        )
        res = verify_telegram_webapp_init_data(init_data, now_ts=self.fixed_now)
        self.assertEqual(res.user_id, self.admin_id)

    # -------------------------------------------------------------------------
    # 7. Valid non-Admin identity
    # -------------------------------------------------------------------------
    def test_07_valid_non_admin_identity(self):
        """Validly signed user not in TELEGRAM_ADMIN_IDS raises TelegramForbiddenError with 403."""
        self.assertFalse(is_authorized_admin(self.non_admin_id))
        init_data = create_signed_init_data(
            bot_token=self.bot_token,
            user_dict={"id": self.non_admin_id, "first_name": "Regular User"},
            auth_date=int(self.fixed_now),
        )
        with self.assertRaises(TelegramForbiddenError) as ctx:
            verify_telegram_webapp_init_data(init_data, now_ts=self.fixed_now)
        self.assertEqual(ctx.exception.status_code, 403)
        self.assertEqual(ctx.exception.error_code, "forbidden")

    # -------------------------------------------------------------------------
    # 8. Missing user object
    # -------------------------------------------------------------------------
    def test_08_missing_user_object(self):
        """initData missing 'user' parameter raises TelegramPayloadError."""
        init_data = create_signed_init_data(
            bot_token=self.bot_token,
            auth_date=int(self.fixed_now),
            omit_user=True,
        )
        with self.assertRaises(TelegramPayloadError) as ctx:
            verify_telegram_webapp_init_data(init_data, now_ts=self.fixed_now)
        self.assertEqual(ctx.exception.status_code, 401)
        self.assertEqual(ctx.exception.error_code, "malformed_payload")

    # -------------------------------------------------------------------------
    # 9. Malformed user JSON
    # -------------------------------------------------------------------------
    def test_09_malformed_user_json(self):
        """initData with unparseable user JSON raises TelegramPayloadError."""
        init_data = create_signed_init_data(
            bot_token=self.bot_token,
            extra_params={"user": "{not_valid_json:"},
            omit_user=True,
            auth_date=int(self.fixed_now),
        )
        with self.assertRaises(TelegramPayloadError) as ctx:
            verify_telegram_webapp_init_data(init_data, now_ts=self.fixed_now)
        self.assertEqual(ctx.exception.status_code, 401)

    # -------------------------------------------------------------------------
    # 10. Missing Telegram ID
    # -------------------------------------------------------------------------
    def test_10_missing_telegram_id(self):
        """User object without 'id' field raises TelegramPayloadError."""
        init_data = create_signed_init_data(
            bot_token=self.bot_token,
            user_dict={"first_name": "Nameless"},
            auth_date=int(self.fixed_now),
        )
        with self.assertRaises(TelegramPayloadError) as ctx:
            verify_telegram_webapp_init_data(init_data, now_ts=self.fixed_now)
        self.assertEqual(ctx.exception.status_code, 401)

    # -------------------------------------------------------------------------
    # 11. Invalid Telegram ID
    # -------------------------------------------------------------------------
    def test_11_invalid_telegram_id(self):
        """Non-numeric, negative, or boolean user IDs raise TelegramPayloadError."""
        for bad_id in (-500, 0, "not_an_id", True, False, []):
            init_data = create_signed_init_data(
                bot_token=self.bot_token,
                user_dict={"id": bad_id},
                auth_date=int(self.fixed_now),
            )
            with self.assertRaises(TelegramPayloadError, msg=f"Failed on bad_id={bad_id}") as ctx:
                verify_telegram_webapp_init_data(init_data, now_ts=self.fixed_now)
            self.assertEqual(ctx.exception.status_code, 401)

    # -------------------------------------------------------------------------
    # 12. Missing auth_date
    # -------------------------------------------------------------------------
    def test_12_missing_auth_date(self):
        """initData without 'auth_date' raises TelegramTimestampError."""
        init_data = create_signed_init_data(
            bot_token=self.bot_token,
            user_dict={"id": self.admin_id},
            omit_auth_date=True,
        )
        with self.assertRaises(TelegramTimestampError) as ctx:
            verify_telegram_webapp_init_data(init_data, now_ts=self.fixed_now)
        self.assertEqual(ctx.exception.status_code, 401)

    # -------------------------------------------------------------------------
    # 13. Expired initData
    # -------------------------------------------------------------------------
    def test_13_expired_init_data(self):
        """auth_date older than 300 seconds raises TelegramTimestampError."""
        # 301 seconds old -> rejected
        expired_date = int(self.fixed_now) - 301
        init_data = create_signed_init_data(
            bot_token=self.bot_token,
            user_dict={"id": self.admin_id},
            auth_date=expired_date,
        )
        with self.assertRaises(TelegramTimestampError) as ctx:
            verify_telegram_webapp_init_data(init_data, now_ts=self.fixed_now)
        self.assertEqual(ctx.exception.status_code, 401)

        # 300 seconds old -> accepted (boundary)
        valid_boundary = int(self.fixed_now) - 300
        boundary_init_data = create_signed_init_data(
            bot_token=self.bot_token,
            user_dict={"id": self.admin_id},
            auth_date=valid_boundary,
        )
        res = verify_telegram_webapp_init_data(boundary_init_data, now_ts=self.fixed_now)
        self.assertEqual(res.auth_date, valid_boundary)

    # -------------------------------------------------------------------------
    # 14. Future auth_date beyond 30 seconds
    # -------------------------------------------------------------------------
    def test_14_future_auth_date_beyond_30_seconds(self):
        """auth_date more than 30 seconds into the future raises TelegramTimestampError."""
        future_date = int(self.fixed_now) + 31
        init_data = create_signed_init_data(
            bot_token=self.bot_token,
            user_dict={"id": self.admin_id},
            auth_date=future_date,
        )
        with self.assertRaises(TelegramTimestampError) as ctx:
            verify_telegram_webapp_init_data(init_data, now_ts=self.fixed_now)
        self.assertEqual(ctx.exception.status_code, 401)

    # -------------------------------------------------------------------------
    # 15. Future auth_date within allowed clock skew
    # -------------------------------------------------------------------------
    def test_15_future_auth_date_within_allowed_skew(self):
        """auth_date up to 30 seconds into future passes due to NTP clock jitter allowance."""
        skew_date = int(self.fixed_now) + 15
        init_data = create_signed_init_data(
            bot_token=self.bot_token,
            user_dict={"id": self.admin_id},
            auth_date=skew_date,
        )
        res = verify_telegram_webapp_init_data(init_data, now_ts=self.fixed_now)
        self.assertEqual(res.auth_date, skew_date)

    # -------------------------------------------------------------------------
    # 16. Malformed auth_date
    # -------------------------------------------------------------------------
    def test_16_malformed_auth_date(self):
        """Non-numeric or negative auth_date raises TelegramTimestampError."""
        for bad_date in ("not_a_number", "-100", "0", "12.34"):
            init_data = create_signed_init_data(
                bot_token=self.bot_token,
                user_dict={"id": self.admin_id},
                extra_params={"auth_date": bad_date},
                omit_auth_date=True,
            )
            with self.assertRaises(TelegramTimestampError, msg=f"Failed on bad_date={bad_date}") as ctx:
                verify_telegram_webapp_init_data(init_data, now_ts=self.fixed_now)
            self.assertEqual(ctx.exception.status_code, 401)

    # -------------------------------------------------------------------------
    # 17. Missing Bot Token
    # -------------------------------------------------------------------------
    def test_17_missing_bot_token_fails_closed(self):
        """Server fails closed (raises ConfigurationError 500) if TELEGRAM_BOT_TOKEN is missing."""
        init_data = create_signed_init_data(
            bot_token=self.bot_token,
            user_dict={"id": self.admin_id},
            auth_date=int(self.fixed_now),
        )
        with patch.dict(os.environ, {"TELEGRAM_BOT_TOKEN": ""}):
            with self.assertRaises(ConfigurationError) as ctx:
                verify_telegram_webapp_init_data(init_data, now_ts=self.fixed_now)
            self.assertEqual(ctx.exception.status_code, 500)

    # -------------------------------------------------------------------------
    # 18. Missing Admin configuration
    # -------------------------------------------------------------------------
    def test_18_missing_admin_config_fails_closed(self):
        """Server fails closed (raises TelegramForbiddenError 403) if admin IDs list is empty."""
        init_data = create_signed_init_data(
            bot_token=self.bot_token,
            user_dict={"id": self.admin_id},
            auth_date=int(self.fixed_now),
        )
        with patch.dict(os.environ, {"TELEGRAM_ADMIN_IDS": "", "ADMIN_IDS": ""}):
            with self.assertRaises(TelegramForbiddenError) as ctx:
                verify_telegram_webapp_init_data(init_data, now_ts=self.fixed_now)
            self.assertEqual(ctx.exception.status_code, 403)

    # -------------------------------------------------------------------------
    # 19. Malformed URL-encoded payload
    # -------------------------------------------------------------------------
    def test_19_malformed_url_encoded_payload(self):
        """Malformed or empty payload strings raise TelegramAuthError (401) without crashing."""
        for bad_payload in ("", "   ", "====", "&;&;&;", None):
            with self.assertRaises(TelegramAuthError) as ctx:
                verify_telegram_webapp_init_data(bad_payload, now_ts=self.fixed_now)  # type: ignore
            self.assertEqual(ctx.exception.status_code, 401)

    # -------------------------------------------------------------------------
    # 20. Ensure raw initData and Bot Token are not logged
    # -------------------------------------------------------------------------
    def test_20_secrets_never_logged(self):
        """Verifies that raw initData and Bot Token never appear in application logs."""
        secret_token = "TOP_SECRET_BOT_TOKEN_NEVER_LEAK"
        with patch.dict(os.environ, {"TELEGRAM_BOT_TOKEN": secret_token}):
            init_data = create_signed_init_data(
                bot_token=secret_token,
                user_dict={"id": self.admin_id},
                auth_date=int(self.fixed_now),
                tamper_hash=True,  # trigger failure logging
            )
            logger = logging.getLogger("PlayOrderBot.AdminAPI")
            with self.assertLogs(logger, level="WARNING") as log_capture:
                try:
                    verify_telegram_webapp_init_data(init_data, now_ts=self.fixed_now)
                except TelegramAuthError:
                    pass

                log_text = " ".join(log_capture.output)
                self.assertNotIn(secret_token, log_text, "Bot Token was leaked to logs!")
                self.assertNotIn(init_data, log_text, "Raw initData was leaked to logs!")

    # -------------------------------------------------------------------------
    # 21. UTF-8 characters and emojis in user JSON
    # -------------------------------------------------------------------------
    def test_21_utf8_and_emojis_in_user_data(self):
        """Supports Unicode Bangla text and emojis in user payload seamlessly."""
        unicode_user = {
            "id": self.admin_id,
            "first_name": "ইউজার অ্যাডমিন 🚀",
            "last_name": "বাংলা",
            "username": "admin_bd",
        }
        init_data = create_signed_init_data(
            bot_token=self.bot_token,
            user_dict=unicode_user,
            auth_date=int(self.fixed_now),
        )
        res = verify_telegram_webapp_init_data(init_data, now_ts=self.fixed_now)
        self.assertEqual(res.user["first_name"], "ইউজার অ্যাডমিন 🚀")
        self.assertEqual(res.user["last_name"], "বাংলা")

    # -------------------------------------------------------------------------
    # 22. Multiple hash parameters detected
    # -------------------------------------------------------------------------
    def test_22_multiple_hash_parameters_rejected(self):
        """Multiple hash query parameters are rejected with TelegramSignatureError."""
        init_data = create_signed_init_data(
            bot_token=self.bot_token,
            user_dict={"id": self.admin_id},
            auth_date=int(self.fixed_now),
            duplicate_hash=True,
        )
        with self.assertRaises(TelegramSignatureError):
            verify_telegram_webapp_init_data(init_data, now_ts=self.fixed_now)

    # -------------------------------------------------------------------------
    # 23. API Integration via handle_admin_api_request and handle_webhook_request
    # -------------------------------------------------------------------------
    def test_23_api_integration_valid_admin(self):
        """POST /api/admin/auth/session with valid admin initData returns 200 OK."""
        init_data = create_signed_init_data(
            bot_token=self.bot_token,
            user_dict={"id": self.admin_id, "first_name": "Admin Chief"},
            auth_date=int(time.time()),
        )
        body = json.dumps({"initData": init_data}).encode("utf-8")
        status, headers, raw_resp = handle_webhook_request(
            "POST",
            "/api/admin/auth/session",
            {"Content-Type": "application/json"},
            body,
        )
        self.assertEqual(status, 200)
        self.assertEqual(headers["Content-Type"], "application/json; charset=utf-8")
        resp = json.loads(raw_resp.decode("utf-8"))
        self.assertTrue(resp["ok"])
        self.assertTrue(resp["authenticated"])
        self.assertEqual(resp["user_id"], self.admin_id)

    def test_24_api_integration_non_admin_returns_403(self):
        """POST /api/admin/auth/session with non-admin initData returns 403 Forbidden."""
        init_data = create_signed_init_data(
            bot_token=self.bot_token,
            user_dict={"id": self.non_admin_id, "first_name": "Regular User"},
            auth_date=int(time.time()),
        )
        body = json.dumps({"initData": init_data}).encode("utf-8")
        status, headers, raw_resp = handle_webhook_request(
            "POST",
            "/api/admin/auth/session",
            {"Content-Type": "application/json"},
            body,
        )
        self.assertEqual(status, 403)
        resp = json.loads(raw_resp.decode("utf-8"))
        self.assertFalse(resp["ok"])
        self.assertEqual(resp["error"], "forbidden")

    def test_25_api_integration_missing_init_data_returns_400(self):
        """POST /api/admin/auth/session with missing initData in body returns 400 Bad Request."""
        body = json.dumps({"unrelated": "payload"}).encode("utf-8")
        status, _, raw_resp = handle_webhook_request(
            "POST",
            "/api/admin/auth/session",
            {"Content-Type": "application/json"},
            body,
        )
        self.assertEqual(status, 400)
        resp = json.loads(raw_resp.decode("utf-8"))
        self.assertEqual(resp["error"], "missing_init_data")

    def test_26_api_integration_via_header(self):
        """initData sent via X-Telegram-Init-Data header is accepted."""
        init_data = create_signed_init_data(
            bot_token=self.bot_token,
            user_dict={"id": self.admin_id},
            auth_date=int(time.time()),
        )
        status, _, raw_resp = handle_webhook_request(
            "POST",
            "/api/admin/auth/session",
            {"X-Telegram-Init-Data": init_data},
            b"{}",
        )
        self.assertEqual(status, 200)
        resp = json.loads(raw_resp.decode("utf-8"))
        self.assertTrue(resp["authenticated"])

    # -------------------------------------------------------------------------
    # 27-35. Strict duplicate parameter rejection tests
    # -------------------------------------------------------------------------
    def test_27_duplicate_user_rejected(self):
        """initData with multiple 'user' parameters is rejected with 401."""
        base_qs = create_signed_init_data(
            bot_token=self.bot_token,
            user_dict={"id": self.admin_id},
            auth_date=int(self.fixed_now),
        )
        # Append duplicate user parameter
        tampered_qs = base_qs + "&user=" + urllib.parse.quote('{"id": 11111}')
        with self.assertRaises(TelegramPayloadError) as ctx:
            verify_telegram_webapp_init_data(tampered_qs, now_ts=self.fixed_now)
        self.assertEqual(ctx.exception.status_code, 401)
        self.assertIn("user", ctx.exception.message)

    def test_28_duplicate_auth_date_rejected(self):
        """initData with multiple 'auth_date' parameters is rejected with 401."""
        base_qs = create_signed_init_data(
            bot_token=self.bot_token,
            user_dict={"id": self.admin_id},
            auth_date=int(self.fixed_now),
        )
        tampered_qs = base_qs + f"&auth_date={int(self.fixed_now) - 10}"
        with self.assertRaises(TelegramPayloadError) as ctx:
            verify_telegram_webapp_init_data(tampered_qs, now_ts=self.fixed_now)
        self.assertEqual(ctx.exception.status_code, 401)
        self.assertIn("auth_date", ctx.exception.message)

    def test_29_duplicate_query_id_rejected(self):
        """initData with multiple 'query_id' parameters is rejected with 401."""
        init_data = create_signed_init_data(
            bot_token=self.bot_token,
            user_dict={"id": self.admin_id},
            auth_date=int(self.fixed_now),
            extra_params={"query_id": "qid_1"},
        )
        tampered_qs = init_data + "&query_id=qid_2"
        with self.assertRaises(TelegramPayloadError) as ctx:
            verify_telegram_webapp_init_data(tampered_qs, now_ts=self.fixed_now)
        self.assertEqual(ctx.exception.status_code, 401)
        self.assertIn("query_id", ctx.exception.message)

    def test_30_duplicate_unknown_parameter_rejected(self):
        """initData with multiple unknown or custom parameters is rejected."""
        init_data = create_signed_init_data(
            bot_token=self.bot_token,
            user_dict={"id": self.admin_id},
            auth_date=int(self.fixed_now),
            extra_params={"custom_field": "val1"},
        )
        tampered_qs = init_data + "&custom_field=val2"
        with self.assertRaises(TelegramPayloadError) as ctx:
            verify_telegram_webapp_init_data(tampered_qs, now_ts=self.fixed_now)
        self.assertEqual(ctx.exception.status_code, 401)
        self.assertIn("custom_field", ctx.exception.message)

    def test_31_url_encoded_duplicate_keys_rejected(self):
        """Differently encoded representations of the same key (e.g. user and %75%73er) are rejected."""
        base_qs = create_signed_init_data(
            bot_token=self.bot_token,
            user_dict={"id": self.admin_id},
            auth_date=int(self.fixed_now),
        )
        # %75%73er decodes to 'user'
        tampered_qs = base_qs + "&%75%73er=" + urllib.parse.quote('{"id": 11111}')
        with self.assertRaises(TelegramPayloadError) as ctx:
            verify_telegram_webapp_init_data(tampered_qs, now_ts=self.fixed_now)
        self.assertEqual(ctx.exception.status_code, 401)
        self.assertIn("user", ctx.exception.message)

    def test_32_duplicate_parameters_with_otherwise_valid_hmac_rejected(self):
        """Even if an attacker calculates an HMAC over duplicate keys, it is rejected."""
        u1 = json.dumps({"id": 11111}, separators=(",", ":"))
        u2 = json.dumps({"id": self.admin_id}, separators=(",", ":"))
        params = [
            ("auth_date", str(int(self.fixed_now))),
            ("user", u1),
            ("user", u2),
        ]
        sorted_p = sorted(params, key=lambda x: x[0])
        check_str = "\n".join(f"{k}={v}" for k, v in sorted_p)
        secret = hmac.new(b"WebAppData", self.bot_token.encode("utf-8"), hashlib.sha256).digest()
        calc_hash = hmac.new(secret, check_str.encode("utf-8"), hashlib.sha256).hexdigest()

        # Build query string with duplicate keys and mathematically matching HMAC
        qs = urllib.parse.urlencode(params) + "&hash=" + calc_hash
        with self.assertRaises(TelegramPayloadError) as ctx:
            verify_telegram_webapp_init_data(qs, now_ts=self.fixed_now)
        self.assertEqual(ctx.exception.status_code, 401)
        self.assertIn("user", ctx.exception.message)

    def test_33_duplicate_param_http_integration_returns_401(self):
        """POST /api/admin/auth/session with duplicate parameters returns HTTP 401."""
        base_qs = create_signed_init_data(
            bot_token=self.bot_token,
            user_dict={"id": self.admin_id},
            auth_date=int(time.time()),
        )
        tampered_qs = base_qs + "&auth_date=" + str(int(time.time()) - 5)
        body = json.dumps({"initData": tampered_qs}).encode("utf-8")
        status, _, raw_resp = handle_webhook_request(
            "POST",
            "/api/admin/auth/session",
            {"Content-Type": "application/json"},
            body,
        )
        self.assertEqual(status, 401)
        resp = json.loads(raw_resp.decode("utf-8"))
        self.assertFalse(resp["ok"])
        self.assertEqual(resp["error"], "malformed_payload")
        self.assertIn("Duplicate parameter", resp["message"])

    def test_34_no_admin_authorization_after_duplicate_detected(self):
        """Asserts is_authorized_admin is never invoked when duplicate parameters exist."""
        base_qs = create_signed_init_data(
            bot_token=self.bot_token,
            user_dict={"id": self.admin_id},
            auth_date=int(self.fixed_now),
        )
        tampered_qs = base_qs + "&query_id=dup1&query_id=dup2"
        with patch("app.handlers.admin_api.is_authorized_admin") as mock_admin_check:
            with self.assertRaises(TelegramPayloadError):
                verify_telegram_webapp_init_data(tampered_qs, now_ts=self.fixed_now)
            mock_admin_check.assert_not_called()


if __name__ == "__main__":
    unittest.main()
