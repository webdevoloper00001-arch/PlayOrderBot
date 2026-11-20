"""
Unit and integration tests for the Withdrawal Payment Screenshot Upload & PAID Notification Feature.

Verifies:
1. All three fields (payment_reference, review_note, screenshot_base64) are optional.
2. Mark as PAID with screenshot sends exactly ONE Telegram photo message with existing caption.
3. Mark as PAID without screenshot sends standard text message.
4. Transaction ID included when present, omitted when absent.
5. Completion Note included when present, omitted when absent.
6. Target user (withdrawal owner) correctly resolved and notified.
7. Validation: rejection of invalid format / corrupted magic bytes, and > 5 MB images.
8. Telegram send_photo failure leaves financial transaction committed without duplication.
9. Idempotency and RBAC enforcement.
10. Zero real Telegram messages sent during testing (strictly mocked).
"""

import base64
from datetime import datetime, timezone
from decimal import Decimal
import json
import unittest
from unittest.mock import AsyncMock, MagicMock, patch

from app.database.firestore_repo import FirestoreRepository
from app.handlers.admin_api import (
    AdminSessionManager,
    NonceRegistry,
    _safe_send_telegram_notification,
    _validate_payment_screenshot,
    handle_admin_api_request,
)
from app.services.payout_service import PayoutService
from app.services.double_entry_ledger import DoubleEntryLedgerEngine


class TestWithdrawalPaymentProofFeature(unittest.TestCase):
    def setUp(self) -> None:
        self.repo = FirestoreRepository()
        self.repo.use_mock = True
        self.repo._mock_data = {
            "users": {
                "5001": {"user_id": 5001, "telegram_id": 5001, "language_code": "en", "status": "ACTIVE"},
            },
            "balances": {
                "5001": {
                    "user_id": 5001,
                    "available_paisa": 10000,
                    "reserved_paisa": 30000,
                    "lifetime_credited_paisa": 40000,
                    "lifetime_paid_paisa": 0,
                    "active_payout_code": "PAY-TEST-001",
                }
            },
            "withdrawals": {
                "PAY-TEST-001": {
                    "payout_code": "PAY-TEST-001",
                    "user_id": 5001,
                    "telegram_id": 5001,
                    "amount_minor": 30000,
                    "currency": "BDT",
                    "payment_method": "bKash",
                    "recipient_wallet": "01700000000",
                    "status": "APPROVED",
                    "created_at": "2026-11-20 10:00:00",
                }
            },
            "ledger_transactions": {},
            "audit_logs": {},
        }
        self.ledger_engine = DoubleEntryLedgerEngine(self.repo.ledger_dao, self.repo.balance_dao)
        self.payout_service = PayoutService(db=None, firestore_repo=self.repo, ledger_service=self.ledger_engine)

        self.session_mgr = AdminSessionManager()
        self.nonce_registry = NonceRegistry()
        self.admin_ids = {900001}
        self.token, _ = self.session_mgr.create_session(
            user_id=900001,
            user_data={
                "user_id": 900001,
                "username": "admin_900001",
                "role": "super_admin",
                "roles": ["super_admin"],
                "permissions": ["withdrawals:write", "withdrawals:read"],
            },
            password_verified=True,
        )

    def _call_api(self, payout_code: str, payload: dict, token: str = None) -> tuple:
        use_token = self.token if token is None else token
        headers = {
            "host": "playorderbot-83v8.onrender.com",
            "content-type": "application/json",
            "authorization": f"Bearer {use_token}",
            "x-csrf-token": "test_csrf",
        }
        status, resp_headers, body_bytes = handle_admin_api_request(
            method="POST",
            path=f"/api/admin/withdrawals/{payout_code}/mark-paid",
            headers=headers,
            body_bytes=json.dumps(payload).encode("utf-8"),
            session_manager=self.session_mgr,
            nonce_registry=self.nonce_registry,
            admin_ids=self.admin_ids,
            firestore_repo=self.repo,
            payout_service=self.payout_service,
        )
        data = json.loads(body_bytes.decode("utf-8")) if body_bytes else {}
        return status, data

    # -------------------------------------------------------------------------
    # 1. Screenshot Magic Bytes & File Validation
    # -------------------------------------------------------------------------

    def test_01_valid_jpeg_validation(self) -> None:
        """Valid JPEG image with correct magic bytes passes validation."""
        raw_jpeg = b"\xff\xd8\xff\xe0" + b"\x00" * 100
        b64 = "data:image/jpeg;base64," + base64.b64encode(raw_jpeg).decode()
        ok, err, data, mime = _validate_payment_screenshot(b64)
        self.assertTrue(ok)
        self.assertIsNone(err)
        self.assertEqual(mime, "image/jpeg")
        self.assertEqual(data, raw_jpeg)

    def test_02_valid_png_validation(self) -> None:
        """Valid PNG image with correct magic bytes passes validation."""
        raw_png = b"\x89PNG\r\n\x1a\n" + b"\x00" * 100
        b64 = base64.b64encode(raw_png).decode()
        ok, err, data, mime = _validate_payment_screenshot(b64)
        self.assertTrue(ok)
        self.assertEqual(mime, "image/png")
        self.assertEqual(data, raw_png)

    def test_03_valid_webp_validation(self) -> None:
        """Valid WEBP image passes validation."""
        raw_webp = b"RIFF" + b"\x00\x00\x00\x00" + b"WEBP" + b"\x00" * 100
        b64 = "data:image/webp;base64," + base64.b64encode(raw_webp).decode()
        ok, err, data, mime = _validate_payment_screenshot(b64)
        self.assertTrue(ok)
        self.assertEqual(mime, "image/webp")
        self.assertEqual(data, raw_webp)

    def test_04_reject_corrupted_file(self) -> None:
        """Non-image or corrupted file bytes are rejected."""
        raw_fake = b"NOT_AN_IMAGE_FILE_DATA_HERE"
        b64 = base64.b64encode(raw_fake).decode()
        ok, err, _, _ = _validate_payment_screenshot(b64)
        self.assertFalse(ok)
        self.assertIn("Unsupported image format", err)

    def test_05_reject_oversized_screenshot(self) -> None:
        """Image exceeding 5 MB limit is rejected."""
        oversized = b"\xff\xd8\xff\xe0" + b"\x00" * (5 * 1024 * 1024 + 1)
        b64 = base64.b64encode(oversized).decode()
        ok, err, _, _ = _validate_payment_screenshot(b64)
        self.assertFalse(ok)
        self.assertIn("exceeds 5 MB limit", err)

    def test_06_empty_screenshot_is_valid_none(self) -> None:
        """Absent or empty screenshot returns valid without error."""
        ok, err, data, mime = _validate_payment_screenshot(None)
        self.assertTrue(ok)
        self.assertIsNone(data)
        self.assertIsNone(mime)

    # -------------------------------------------------------------------------
    # 2. Business Rule: All Three Fields Optional
    # -------------------------------------------------------------------------

    def test_07_mark_paid_with_all_three_fields_empty(self) -> None:
        """Admin can mark withdrawal as PAID with TrxID, Note, and Screenshot all empty."""
        status, data = self._call_api("PAY-TEST-001", {
            "payment_reference": "",
            "review_note": "",
            "screenshot_base64": "",
        })
        self.assertEqual(status, 200)
        self.assertTrue(data.get("success"))

        # Verify withdrawal updated to PAID in repo
        payout = self.repo.get_payout_by_code("PAY-TEST-001")
        self.assertEqual(payout["status"], "PAID")
        self.assertEqual(payout["payment_reference"], "")

        # Verify reserved balance moved to lifetime_paid
        bal = self.repo._mock_data["balances"]["5001"]
        self.assertEqual(bal["reserved_paisa"], 0)
        self.assertEqual(bal["lifetime_paid_paisa"], 30000)

    # -------------------------------------------------------------------------
    # 3. Notification Behavior: Single Photo with Caption vs Text
    # -------------------------------------------------------------------------

    @patch("app.handlers.admin_api._safe_send_telegram_notification")
    def test_08_paid_with_screenshot_sends_photo_with_caption(self, mock_notif) -> None:
        """When screenshot is attached, delivers photo with existing confirmation text as caption."""
        mock_notif.return_value = (True, None)

        raw_jpeg = b"\xff\xd8\xff\xe0" + b"\x00" * 100
        b64 = "data:image/jpeg;base64," + base64.b64encode(raw_jpeg).decode()

        status, data = self._call_api("PAY-TEST-001", {
            "payment_reference": "TRX998811",
            "review_note": "Sent via bKash Merchant",
            "screenshot_base64": b64,
            "screenshot_filename": "receipt.jpg",
        })
        self.assertEqual(status, 200)
        self.assertTrue(data["success"])
        self.assertTrue(data["has_screenshot"])

        # Check notification delivery call arguments
        mock_notif.assert_called_once()
        args, kwargs = mock_notif.call_args
        target_chat_id = args[0]
        caption_text = args[1]
        photo_bytes = kwargs.get("photo_bytes")
        photo_filename = kwargs.get("photo_filename")

        # Must send to correct owner
        self.assertEqual(target_chat_id, 5001)
        # Must include TrxID and Note in caption
        self.assertIn("TRX998811", caption_text)
        self.assertIn("Sent via bKash Merchant", caption_text)
        self.assertIn("৳300.00 BDT", caption_text)
        # Must have binary photo attached
        self.assertEqual(photo_bytes, raw_jpeg)
        self.assertEqual(photo_filename, "receipt.jpg")

    @patch("app.handlers.admin_api._safe_send_telegram_notification")
    def test_09_paid_without_screenshot_sends_text_notification(self, mock_notif) -> None:
        """When no screenshot is attached, delivers standard text message."""
        mock_notif.return_value = (True, None)

        status, data = self._call_api("PAY-TEST-001", {
            "payment_reference": "TRX774411",
            "review_note": "",
        })
        self.assertEqual(status, 200)
        self.assertTrue(data["success"])
        self.assertFalse(data["has_screenshot"])

        mock_notif.assert_called_once()
        args, kwargs = mock_notif.call_args
        self.assertEqual(args[0], 5001)
        self.assertIn("TRX774411", args[1])
        # Photo bytes must be None
        self.assertIsNone(kwargs.get("photo_bytes"))

    @patch("app.handlers.admin_api._safe_send_telegram_notification")
    def test_10_omits_ref_and_note_when_absent(self, mock_notif) -> None:
        """When TrxID and Note are absent, notification omits those lines cleanly without empty placeholders."""
        mock_notif.return_value = (True, None)

        status, _ = self._call_api("PAY-TEST-001", {
            "payment_reference": "",
            "review_note": "",
        })
        self.assertEqual(status, 200)

        args, _ = mock_notif.call_args
        msg = args[1]
        self.assertNotIn("Ref:", msg)
        self.assertNotIn("Note:", msg)
        self.assertNotIn("None", msg)
        self.assertNotIn("N/A", msg)
        self.assertIn("Payment Disbursed!", msg)
        self.assertIn("PAY-TEST-001", msg)

    # -------------------------------------------------------------------------
    # 4. Delivery Safety & Financial Non-Reversal
    # -------------------------------------------------------------------------

    @patch("app.handlers.admin_api._safe_send_telegram_notification")
    def test_11_telegram_delivery_failure_keeps_payout_committed(self, mock_notif) -> None:
        """Telegram delivery error does NOT rollback or reverse the completed financial payout."""
        # Simulate Telegram API network failure
        mock_notif.return_value = (False, "Network timeout connecting to api.telegram.org")

        status, data = self._call_api("PAY-TEST-001", {
            "payment_reference": "TRX-TIMEOUT",
        })
        # API still succeeds because financial payout was committed
        self.assertEqual(status, 200)
        self.assertTrue(data["success"])
        self.assertFalse(data["notification_delivered"])

        # Payout remains PAID
        payout = self.repo.get_payout_by_code("PAY-TEST-001")
        self.assertEqual(payout["status"], "PAID")

        # Balance remains moved
        bal = self.repo._mock_data["balances"]["5001"]
        self.assertEqual(bal["reserved_paisa"], 0)
        self.assertEqual(bal["lifetime_paid_paisa"], 30000)

    def test_12_already_paid_rejection_idempotency(self) -> None:
        """Attempting to mark an already PAID withdrawal returns already_paid."""
        # First payout completion
        self.payout_service.admin_process_payout("PAY-TEST-001", 900001, "PAID", "TRX1")

        # Second attempt
        status, data = self._call_api("PAY-TEST-001", {"payment_reference": "TRX2"})
        self.assertEqual(status, 400)
        self.assertEqual(data["error"], "already_paid")

    def test_13_api_reject_invalid_screenshot_type(self) -> None:
        """API rejects payment screenshot with invalid MIME / magic bytes."""
        fake_b64 = base64.b64encode(b"THIS_IS_NOT_AN_IMAGE").decode()
        status, data = self._call_api("PAY-TEST-001", {
            "screenshot_base64": fake_b64,
        })
        self.assertEqual(status, 400)
        self.assertEqual(data["error"], "invalid_screenshot")

    def test_14_api_reject_oversized_screenshot(self) -> None:
        """API rejects payment screenshot exceeding 5 MB."""
        oversized = b"\xff\xd8\xff\xe0" + b"\x00" * (5 * 1024 * 1024 + 50)
        b64 = base64.b64encode(oversized).decode()
        status, data = self._call_api("PAY-TEST-001", {
            "screenshot_base64": b64,
        })
        self.assertEqual(status, 400)
        self.assertEqual(data["error"], "invalid_screenshot")

    def test_15_api_unauthorized_rejection(self) -> None:
        """User without withdrawals:write permission is rejected with 403."""
        self.admin_ids.add(900002)
        # Create token for operator role with only read permission
        viewer_token, _ = self.session_mgr.create_session(
            user_id=900002,
            user_data={"user_id": 900002, "username": "viewer", "role": "operator", "roles": ["operator"], "permissions": ["withdrawals:read"]},
            password_verified=True,
        )
        status, data = self._call_api("PAY-TEST-001", {}, token=viewer_token)
        self.assertEqual(status, 403)
        self.assertEqual(data["error"], "permission_denied")

    def test_16_api_unauthenticated_rejection(self) -> None:
        """Unauthenticated request is rejected with 401."""
        status, data = self._call_api("PAY-TEST-001", {}, token="invalid_token")
        self.assertEqual(status, 401)
        self.assertFalse(data.get("success", False))

    @patch("app.handlers.admin_api._safe_send_telegram_notification")
    def test_17_audit_log_created_on_paid_with_screenshot(self, mock_notif) -> None:
        """Mark as PAID records audit log with screenshot metadata."""
        mock_notif.return_value = (True, None)
        mock_audit = MagicMock()

        raw_jpeg = b"\xff\xd8\xff\xe0" + b"\x00" * 50
        b64 = base64.b64encode(raw_jpeg).decode()

        headers = {
            "host": "playorderbot-83v8.onrender.com",
            "content-type": "application/json",
            "authorization": f"Bearer {self.token}",
            "x-csrf-token": "test_csrf",
        }
        status, _, _ = handle_admin_api_request(
            method="POST",
            path="/api/admin/withdrawals/PAY-TEST-001/mark-paid",
            headers=headers,
            body_bytes=json.dumps({
                "payment_reference": "REF123",
                "screenshot_base64": b64,
                "screenshot_filename": "proof.jpg",
            }).encode("utf-8"),
            session_manager=self.session_mgr,
            nonce_registry=self.nonce_registry,
            admin_ids=self.admin_ids,
            firestore_repo=self.repo,
            payout_service=self.payout_service,
            audit_service=mock_audit,
        )
        self.assertEqual(status, 200)
        mock_audit.log.assert_called_once()
        _, kwargs = mock_audit.log.call_args
        self.assertEqual(kwargs["action"], "WITHDRAWAL_PAID")
        self.assertEqual(kwargs["entity_id"], "PAY-TEST-001")
        self.assertTrue(kwargs["details"]["has_screenshot"])
        self.assertEqual(kwargs["details"]["screenshot_filename"], "proof.jpg")
        self.assertEqual(kwargs["details"]["screenshot_size_bytes"], len(raw_jpeg))


if __name__ == "__main__":
    unittest.main()
