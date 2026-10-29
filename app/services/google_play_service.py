"""
Google Play Developer API Purchase Verification Service.
Enforces strict package allowlisting, official Android Publisher API v3 purchase verification,
typed error classification, token hashing, and secret protection.
"""

from dataclasses import dataclass
from enum import Enum
import hashlib
import logging
from pathlib import Path
import socket
from typing import Any, Dict, Optional, Set

from google.oauth2 import service_account
from googleapiclient.discovery import Resource, build
from googleapiclient.errors import HttpError

logger = logging.getLogger("PlayOrderBot.Services.GooglePlay")

SCOPES = ["https://www.googleapis.com/auth/androidpublisher"]


class VerificationStatus(str, Enum):
    VERIFIED = "VERIFIED"
    INVALID_PURCHASE = "INVALID_PURCHASE"
    PURCHASE_PENDING = "PURCHASE_PENDING"
    PURCHASE_CANCELED = "PURCHASE_CANCELED"
    RETRYABLE_ERROR = "RETRYABLE_ERROR"
    UNSUPPORTED_PRODUCT = "UNSUPPORTED_PRODUCT"
    CONFIGURATION_ERROR = "CONFIGURATION_ERROR"


@dataclass(frozen=True)
class VerificationResult:
    """Strongly typed result from Google Play purchase verification."""
    status: VerificationStatus
    message: str
    order_id: Optional[str] = None
    purchase_time_millis: Optional[str] = None
    purchase_state: Optional[int] = None
    consumption_state: Optional[int] = None
    acknowledgement_state: Optional[int] = None
    sanitized_details: Optional[Dict[str, Any]] = None


def hash_token(token: str) -> str:
    """Computes a SHA-256 hash of the purchase token for safe storage and replay protection."""
    if not token:
        return ""
    return hashlib.sha256(token.strip().encode("utf-8")).hexdigest()


def mask_token(token: str) -> str:
    """Masks purchase token to prevent credential leakage in logs."""
    cleaned = token.strip()
    if len(cleaned) <= 10:
        return "***"
    return f"{cleaned[:6]}...{cleaned[-4:]}"


class GooglePlayService:
    """Service wrapper for Google Play Developer API (Android Publisher v3)."""

    def __init__(
        self,
        service_account_path: Path,
        owned_packages: Set[str],
        allowed_skus: Optional[Set[str]] = None,
        service_client: Optional[Resource] = None,
    ) -> None:
        self.service_account_path = Path(service_account_path)
        self.owned_packages = {p.strip() for p in owned_packages if p.strip()}
        self.allowed_skus = {s.strip() for s in allowed_skus if s.strip()} if allowed_skus else set()
        self._client: Optional[Resource] = service_client

    def is_owned_package(self, package_name: str) -> bool:
        """Checks if a given package belongs to the verified owned-app allowlist."""
        if not package_name:
            return False
        return package_name.strip() in self.owned_packages

    def is_allowed_sku(self, sku: str) -> bool:
        """Checks if SKU is in the allowed SKU allowlist (if configured)."""
        if not self.allowed_skus:
            return True  # If no specific SKU list configured, any SKU under owned package is acceptable
        return sku.strip() in self.allowed_skus

    def _get_client(self) -> Resource:
        """Instantiates the Google Play API client safely using service account credentials."""
        if self._client is not None:
            return self._client

        if not self.service_account_path.exists():
            raise FileNotFoundError(
                f"Google service account key file not found at: {self.service_account_path}"
            )

        credentials = service_account.Credentials.from_service_account_file(
            str(self.service_account_path), scopes=SCOPES
        )
        self._client = build(
            "androidpublisher", "v3",
            credentials=credentials,
            cache_discovery=False,
        )
        return self._client

    def verify_product_purchase(
        self,
        package_name: str,
        product_id: str,
        purchase_token: str,
        expected_order_id: Optional[str] = None,
    ) -> VerificationResult:
        """
        Authoritatively verifies an in-app product purchase using Google Play Developer API.
        Enforces package ownership, valid purchase tokens, and state checking.
        """
        pkg = package_name.strip()
        sku = product_id.strip()
        tok = purchase_token.strip()

        # 1. Package Ownership Guard (Fail Closed)
        if not self.is_owned_package(pkg):
            logger.info("Package '%s' is not in the owned-app allowlist. Rejecting auto-verification.", pkg)
            return VerificationResult(
                status=VerificationStatus.UNSUPPORTED_PRODUCT,
                message=f"Package '{pkg}' is not registered in the owner's Google Play Console allowlist.",
            )

        # 2. SKU Guard (Fail Closed if allowlist active)
        if not self.is_allowed_sku(sku):
            logger.info("SKU '%s' is not in the approved SKU allowlist for package '%s'.", sku, pkg)
            return VerificationResult(
                status=VerificationStatus.UNSUPPORTED_PRODUCT,
                message=f"Product SKU '{sku}' is not authorized for automatic verification.",
            )

        # 3. Parameter Validation
        if not tok:
            return VerificationResult(
                status=VerificationStatus.INVALID_PURCHASE,
                message="Purchase token is missing or empty.",
            )

        # 4. Invoke Google Play API Client
        try:
            client = self._get_client()
        except FileNotFoundError as exc:
            logger.error("Configuration Error: Service account credentials missing: %s", exc)
            return VerificationResult(
                status=VerificationStatus.CONFIGURATION_ERROR,
                message="Google Play service account credentials not configured on server.",
            )
        except Exception as exc:
            logger.error("Configuration Error: Failed to initialize Google Play API client: %s", exc)
            return VerificationResult(
                status=VerificationStatus.CONFIGURATION_ERROR,
                message="Failed to initialize Google Play client.",
            )

        masked_tok = mask_token(tok)
        logger.info(
            "Calling Google Play purchases.products.get for package=%s, sku=%s, token=%s",
            pkg, sku, masked_tok,
        )

        try:
            response = client.purchases().products().get(
                packageName=pkg,
                productId=sku,
                token=tok,
            ).execute()
        except HttpError as err:
            status_code = err.resp.status
            logger.warning(
                "Google Play API HttpError [%s] for package=%s, sku=%s: %s",
                status_code, pkg, sku, err._get_reason(),
            )
            # 400 or 404: The token is not found or malformed for this package/SKU
            if status_code in (400, 404):
                return VerificationResult(
                    status=VerificationStatus.INVALID_PURCHASE,
                    message="Google Play reported this purchase token as invalid or not found.",
                )
            # 401 or 403: Service account permission denied (e.g. not linked in console or lacks financial access)
            elif status_code in (401, 403):
                return VerificationResult(
                    status=VerificationStatus.CONFIGURATION_ERROR,
                    message="Service account lacks Google Play Console permissions for this application.",
                )
            # 429 or 5xx: Rate limits or temporary Google outage
            elif status_code == 429 or status_code >= 500:
                return VerificationResult(
                    status=VerificationStatus.RETRYABLE_ERROR,
                    message=f"Temporary Google API issue (HTTP {status_code}). Please retry or await manual review.",
                )
            else:
                return VerificationResult(
                    status=VerificationStatus.RETRYABLE_ERROR,
                    message=f"Unexpected Google API response (HTTP {status_code}).",
                )
        except (socket.timeout, TimeoutError) as err:
            logger.warning("Google Play API timeout for package=%s, sku=%s: %s", pkg, sku, err)
            return VerificationResult(
                status=VerificationStatus.RETRYABLE_ERROR,
                message="Google Play API timed out. Purchase safely retained for retry.",
            )
        except Exception as err:
            logger.error("Unexpected error during Google Play verification: %s", err, exc_info=True)
            return VerificationResult(
                status=VerificationStatus.RETRYABLE_ERROR,
                message=f"Network or connection error connecting to Google Play: {type(err).__name__}",
            )

        # 5. Authoritative Response Evaluation
        api_order_id = response.get("orderId")
        purchase_state = response.get("purchaseState")  # 0: Purchased, 1: Canceled, 2: Pending
        consumption_state = response.get("consumptionState")  # 0: Yet to consume, 1: Consumed
        ack_state = response.get("acknowledgementState")  # 0: Yet to ack, 1: Acknowledged
        purchase_time = response.get("purchaseTimeMillis")

        sanitized_details = {
            "order_id": api_order_id,
            "purchase_state": purchase_state,
            "consumption_state": consumption_state,
            "acknowledgement_state": ack_state,
            "purchase_time_millis": purchase_time,
            "region_code": response.get("regionCode"),
            "purchase_type": response.get("purchaseType"),
        }

        # Check Order ID match if caller supplied expected GPA ID
        if expected_order_id and api_order_id:
            norm_expected = expected_order_id.strip().upper()
            norm_actual = api_order_id.strip().upper()
            if norm_expected != norm_actual:
                logger.warning(
                    "Order ID mismatch: expected=%s, authoritative=%s",
                    norm_expected, norm_actual,
                )
                return VerificationResult(
                    status=VerificationStatus.INVALID_PURCHASE,
                    message=f"Order ID mismatch: expected '{norm_expected}', but token belongs to '{norm_actual}'.",
                    order_id=api_order_id,
                    purchase_state=purchase_state,
                    sanitized_details=sanitized_details,
                )

        # Evaluate Purchase State
        if purchase_state == 0:
            logger.info("Purchase VERIFIED successfully: orderId=%s, state=%s", api_order_id, purchase_state)
            return VerificationResult(
                status=VerificationStatus.VERIFIED,
                message="Purchase successfully verified by Google Play Developer API.",
                order_id=api_order_id,
                purchase_time_millis=purchase_time,
                purchase_state=purchase_state,
                consumption_state=consumption_state,
                acknowledgement_state=ack_state,
                sanitized_details=sanitized_details,
            )
        elif purchase_state == 1:
            logger.warning("Purchase CANCELED on Google Play: orderId=%s", api_order_id)
            return VerificationResult(
                status=VerificationStatus.PURCHASE_CANCELED,
                message="Google Play reported this purchase as canceled.",
                order_id=api_order_id,
                purchase_state=purchase_state,
                sanitized_details=sanitized_details,
            )
        elif purchase_state == 2:
            logger.info("Purchase PENDING on Google Play: orderId=%s", api_order_id)
            return VerificationResult(
                status=VerificationStatus.PURCHASE_PENDING,
                message="Purchase is currently pending in Google Play (payment not finalized).",
                order_id=api_order_id,
                purchase_state=purchase_state,
                sanitized_details=sanitized_details,
            )
        else:
            logger.warning("Unknown purchase state '%s' from Google Play", purchase_state)
            return VerificationResult(
                status=VerificationStatus.INVALID_PURCHASE,
                message=f"Unknown purchase state '{purchase_state}' reported by Google Play.",
                order_id=api_order_id,
                purchase_state=purchase_state,
                sanitized_details=sanitized_details,
            )

    def acknowledge_purchase(
        self,
        package_name: str,
        product_id: str,
        purchase_token: str,
        developer_payload: Optional[str] = None,
    ) -> bool:
        """
        Explicit acknowledgement for non-consumable in-app products.
        Kept separate from auto-verification to avoid interfering with client app fulfillment.
        """
        if not self.is_owned_package(package_name):
            return False

        try:
            client = self._get_client()
            body: Dict[str, Any] = {}
            if developer_payload:
                body["developerPayload"] = developer_payload
            client.purchases().products().acknowledge(
                packageName=package_name.strip(),
                productId=product_id.strip(),
                token=purchase_token.strip(),
                body=body,
            ).execute()
            logger.info("Successfully acknowledged purchase for package=%s, sku=%s", package_name, product_id)
            return True
        except Exception as exc:
            logger.error("Failed to acknowledge purchase for package=%s, sku=%s: %s", package_name, product_id, exc)
            return False

    def consume_purchase(
        self,
        package_name: str,
        product_id: str,
        purchase_token: str,
    ) -> bool:
        """
        Explicit consumption for consumable in-app products.
        Kept separate from auto-verification to avoid premature consumption.
        """
        if not self.is_owned_package(package_name):
            return False

        try:
            client = self._get_client()
            client.purchases().products().consume(
                packageName=package_name.strip(),
                productId=product_id.strip(),
                token=purchase_token.strip(),
            ).execute()
            logger.info("Successfully consumed purchase for package=%s, sku=%s", package_name, product_id)
            return True
        except Exception as exc:
            logger.error("Failed to consume purchase for package=%s, sku=%s: %s", package_name, product_id, exc)
            return False

