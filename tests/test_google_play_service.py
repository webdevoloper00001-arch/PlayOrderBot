"""
Unit test suite for GooglePlayService.
Validates authoritative purchase verification, package allowlisting,
typed error classification, token hashing, and error recovery using mocks.
"""

from pathlib import Path
import socket
import unittest
from unittest.mock import MagicMock
from googleapiclient.errors import HttpError
import httplib2

from app.services.google_play_service import (
    GooglePlayService,
    VerificationResult,
    VerificationStatus,
    hash_token,
    mask_token,
)


class TestGooglePlayService(unittest.TestCase):
    def setUp(self):
        self.owned_packages = {"com.imagefiletoolkit.image_file_toolkit"}
        self.allowed_skus = {"toolkit_pro_lifetime", "toolkit_pro_monthly"}
        self.dummy_key_path = Path("secrets/google-service-account.json")
        self.mock_client = MagicMock()
        self.service = GooglePlayService(
            service_account_path=self.dummy_key_path,
            owned_packages=self.owned_packages,
            allowed_skus=self.allowed_skus,
            service_client=self.mock_client,
        )

    def test_token_hashing_and_masking(self):
        tok = "inapp:com.imagefiletoolkit:purchase_token_1234567890_abcdef"
        h1 = hash_token(tok)
        h2 = hash_token(tok)
        self.assertEqual(h1, h2)
        self.assertEqual(len(h1), 64)  # SHA-256 hex length
        self.assertEqual(hash_token(""), "")

        masked = mask_token(tok)
        self.assertTrue(masked.startswith("inapp:"))
        self.assertTrue(masked.endswith("cdef"))
        self.assertNotIn("purchase_token_1234567890", masked)

    def test_package_not_in_owned_allowlist_fails_closed(self):
        """Third-party or unowned packages must be rejected with UNSUPPORTED_PRODUCT."""
        res = self.service.verify_product_purchase(
            package_name="com.otherdeveloper.game",
            product_id="gems_100",
            purchase_token="some_token",
        )
        self.assertEqual(res.status, VerificationStatus.UNSUPPORTED_PRODUCT)
        self.assertIn("not registered in the owner's Google Play Console allowlist", res.message)
        # Verify no external API call was made
        self.mock_client.purchases().products().get.assert_not_called()

    def test_sku_not_in_allowed_list_fails_closed(self):
        """Unapproved SKUs under an owned package must return UNSUPPORTED_PRODUCT."""
        res = self.service.verify_product_purchase(
            package_name="com.imagefiletoolkit.image_file_toolkit",
            product_id="unauthorized_sku_xyz",
            purchase_token="some_token",
        )
        self.assertEqual(res.status, VerificationStatus.UNSUPPORTED_PRODUCT)
        self.assertIn("not authorized for automatic verification", res.message)
        self.mock_client.purchases().products().get.assert_not_called()

    def test_missing_purchase_token(self):
        res = self.service.verify_product_purchase(
            package_name="com.imagefiletoolkit.image_file_toolkit",
            product_id="toolkit_pro_lifetime",
            purchase_token="",
        )
        self.assertEqual(res.status, VerificationStatus.INVALID_PURCHASE)

    def test_successful_purchase_verification(self):
        """purchaseState=0 must return VERIFIED with authoritative metadata."""
        mock_get = self.mock_client.purchases().products().get
        mock_get.return_value.execute.return_value = {
            "orderId": "GPA.1234-5678-9012-34567",
            "purchaseState": 0,
            "consumptionState": 0,
            "acknowledgementState": 1,
            "purchaseTimeMillis": "1729000000000",
            "regionCode": "BD",
        }

        res = self.service.verify_product_purchase(
            package_name="com.imagefiletoolkit.image_file_toolkit",
            product_id="toolkit_pro_lifetime",
            purchase_token="valid_token_xyz",
            expected_order_id="GPA.1234-5678-9012-34567",
        )

        self.assertEqual(res.status, VerificationStatus.VERIFIED)
        self.assertEqual(res.order_id, "GPA.1234-5678-9012-34567")
        self.assertEqual(res.purchase_state, 0)
        self.assertIsNotNone(res.sanitized_details)

    def test_order_id_mismatch_fails_verification(self):
        """If user enters GPA-A but token belongs to GPA-B, must return INVALID_PURCHASE."""
        mock_get = self.mock_client.purchases().products().get
        mock_get.return_value.execute.return_value = {
            "orderId": "GPA.9999-9999-9999-99999",  # Real token belongs to this
            "purchaseState": 0,
        }

        res = self.service.verify_product_purchase(
            package_name="com.imagefiletoolkit.image_file_toolkit",
            product_id="toolkit_pro_lifetime",
            purchase_token="valid_token_xyz",
            expected_order_id="GPA.1111-2222-3333-44444",  # User claimed this
        )

        self.assertEqual(res.status, VerificationStatus.INVALID_PURCHASE)
        self.assertIn("mismatch", res.message.lower())

    def test_canceled_purchase_state(self):
        """purchaseState=1 must return PURCHASE_CANCELED."""
        mock_get = self.mock_client.purchases().products().get
        mock_get.return_value.execute.return_value = {
            "orderId": "GPA.1234-5678-9012-34567",
            "purchaseState": 1,
        }

        res = self.service.verify_product_purchase(
            package_name="com.imagefiletoolkit.image_file_toolkit",
            product_id="toolkit_pro_lifetime",
            purchase_token="canceled_token",
        )
        self.assertEqual(res.status, VerificationStatus.PURCHASE_CANCELED)

    def test_pending_purchase_state(self):
        """purchaseState=2 must return PURCHASE_PENDING."""
        mock_get = self.mock_client.purchases().products().get
        mock_get.return_value.execute.return_value = {
            "orderId": "GPA.1234-5678-9012-34567",
            "purchaseState": 2,
        }

        res = self.service.verify_product_purchase(
            package_name="com.imagefiletoolkit.image_file_toolkit",
            product_id="toolkit_pro_lifetime",
            purchase_token="pending_token",
        )
        self.assertEqual(res.status, VerificationStatus.PURCHASE_PENDING)

    def test_invalid_token_http_404_or_400(self):
        """HttpError 404/400 indicates invalid/expired token -> INVALID_PURCHASE."""
        for code in (400, 404):
            mock_resp = httplib2.Response({"status": code, "reason": "Not Found / Bad Request"})
            self.mock_client.purchases().products().get.return_value.execute.side_effect = HttpError(
                resp=mock_resp, content=b'{"error": {"message": "Invalid token"}}'
            )

            res = self.service.verify_product_purchase(
                package_name="com.imagefiletoolkit.image_file_toolkit",
                product_id="toolkit_pro_lifetime",
                purchase_token="invalid_token",
            )
            self.assertEqual(res.status, VerificationStatus.INVALID_PURCHASE)

    def test_api_permission_denied_http_403(self):
        """HttpError 401/403 must return CONFIGURATION_ERROR (not false fraud accusation)."""
        mock_resp = httplib2.Response({"status": 403, "reason": "Forbidden"})
        self.mock_client.purchases().products().get.return_value.execute.side_effect = HttpError(
            resp=mock_resp, content=b'{"error": {"message": "Permission denied"}}'
        )

        res = self.service.verify_product_purchase(
            package_name="com.imagefiletoolkit.image_file_toolkit",
            product_id="toolkit_pro_lifetime",
            purchase_token="some_token",
        )
        self.assertEqual(res.status, VerificationStatus.CONFIGURATION_ERROR)
        self.assertIn("lacks Google Play Console permissions", res.message)

    def test_api_timeout_returns_retryable_error(self):
        """Socket timeout must return RETRYABLE_ERROR without rejecting the purchase."""
        self.mock_client.purchases().products().get.return_value.execute.side_effect = socket.timeout("Timed out")

        res = self.service.verify_product_purchase(
            package_name="com.imagefiletoolkit.image_file_toolkit",
            product_id="toolkit_pro_lifetime",
            purchase_token="some_token",
        )
        self.assertEqual(res.status, VerificationStatus.RETRYABLE_ERROR)

    def test_api_http_500_returns_retryable_error(self):
        """Google HTTP 500/503 must return RETRYABLE_ERROR."""
        mock_resp = httplib2.Response({"status": 503, "reason": "Service Unavailable"})
        self.mock_client.purchases().products().get.return_value.execute.side_effect = HttpError(
            resp=mock_resp, content=b'{"error": {"message": "Internal error"}}'
        )

        res = self.service.verify_product_purchase(
            package_name="com.imagefiletoolkit.image_file_toolkit",
            product_id="toolkit_pro_lifetime",
            purchase_token="some_token",
        )
        self.assertEqual(res.status, VerificationStatus.RETRYABLE_ERROR)

    def test_missing_credentials_file(self):
        """If service account JSON does not exist, return CONFIGURATION_ERROR."""
        svc = GooglePlayService(
            service_account_path=Path("non_existent_secrets_file.json"),
            owned_packages={"com.imagefiletoolkit.image_file_toolkit"},
            service_client=None,  # Force client creation
        )
        res = svc.verify_product_purchase(
            package_name="com.imagefiletoolkit.image_file_toolkit",
            product_id="toolkit_pro_lifetime",
            purchase_token="some_token",
        )
        self.assertEqual(res.status, VerificationStatus.CONFIGURATION_ERROR)


if __name__ == "__main__":
    unittest.main()

