"""
GPC and Coupon automatic detection, rounding, and reward calculation service.
Enforces:
1. Strict Decimal arithmetic for all currency and financial computations.
2. Configurable detection threshold (owner-approved default: 0.20 USD) to classify GPC vs Coupon:
   - abs(List Price - Total) <= 0.20 USD -> GPC
   - abs(List Price - Total) > 0.20 USD -> Coupon
3. List Price rounding to nearest 0.50 increment using floor((list_price * 2) + 0.5) / 2.
4. Category reward calculation: reward_bdt = rounded_amount * category_rate.
5. User balance tracking (Available GPC, Available Coupon, Refunded GPC, Refunded Coupon).
6. Safe failure handling on missing or invalid price data.
"""

from decimal import Decimal, ROUND_FLOOR, InvalidOperation
import logging
import re
from typing import Any, Dict, Optional, Tuple
from app.services.settings_service import SettingsService

logger = logging.getLogger("PlayOrderBot.Services.GpcCoupon")

DEFAULT_THRESHOLD_USD = Decimal("0.20")
DEFAULT_GPC_RATE = Decimal("85.0")
DEFAULT_COUPON_RATE = Decimal("75.0")


class GpcCouponService:
    """Service handling in-memory GPC/Coupon classification, price rounding, and reward calculations."""

    def __init__(self, settings_service: Optional[SettingsService] = None) -> None:
        self.settings_service = settings_service

    def get_threshold(self) -> Decimal:
        """
        Returns the configurable detection threshold (owner-approved default: 0.20 USD).
        If the setting is missing, empty, or invalid, safely falls back to DEFAULT_THRESHOLD_USD (0.20).
        """
        if self.settings_service:
            raw = self.settings_service.get("gpc_coupon_threshold_usd", "")
            if raw and str(raw).strip():
                try:
                    val = Decimal(str(raw).strip())
                    if val >= Decimal("0"):
                        return val
                    logger.warning("Configured threshold %s is negative; using default %s", val, DEFAULT_THRESHOLD_USD)
                except (InvalidOperation, ValueError):
                    logger.warning(
                        "Invalid threshold setting %s; falling back to default %s",
                        raw,
                        DEFAULT_THRESHOLD_USD,
                    )
        return DEFAULT_THRESHOLD_USD

    def get_category_rate(self, category: str) -> Decimal:
        """Returns the configurable BDT rate per unit for GPC or Coupon."""
        cat = (category or "").strip().upper()
        if self.settings_service:
            if cat == "GPC":
                val = self.settings_service.get(
                    "rate_gpc_bdt",
                    self.settings_service.get("profile_rate_gpc_bdt", "85"),
                )
            elif cat == "COUPON":
                val = self.settings_service.get(
                    "rate_coupon_bdt",
                    self.settings_service.get("profile_rate_coupon_bdt", "75"),
                )
            else:
                val = "0"
            try:
                return Decimal(str(val))
            except (InvalidOperation, ValueError):
                pass

        return DEFAULT_GPC_RATE if cat == "GPC" else DEFAULT_COUPON_RATE

    @staticmethod
    def parse_price(val: Any) -> Optional[Decimal]:
        """Safely parses raw price representations (Decimal, int, float, str, dict) into Decimal."""
        if val is None:
            return None
        if isinstance(val, Decimal):
            return val
        if isinstance(val, (int, float)):
            return Decimal(str(val))
        if isinstance(val, str):
            clean = re.sub(r"[^\d.-]", "", val.strip())
            if not clean:
                return None
            try:
                return Decimal(clean)
            except (InvalidOperation, ValueError):
                return None
        if isinstance(val, dict):
            # Check Google Play priceMicros or priceAmountMicros
            for micro_key in ("priceMicros", "priceAmountMicros"):
                if micro_key in val and val[micro_key] is not None:
                    try:
                        return (Decimal(str(val[micro_key])) / Decimal("1000000")).quantize(Decimal("0.01"))
                    except (InvalidOperation, ValueError):
                        pass
            for val_key in ("value", "amount", "price"):
                if val_key in val and val[val_key] is not None:
                    parsed = GpcCouponService.parse_price(val[val_key])
                    if parsed is not None:
                        return parsed
        return None

    def extract_order_prices(self, order_dict: Dict[str, Any]) -> Tuple[Optional[Decimal], Optional[Decimal]]:
        """
        Extracts list_price and total_price from a Google Play orders.get or purchases.products.get response dict.
        Returns (list_price: Decimal | None, total_price: Decimal | None).
        """
        if not order_dict or not isinstance(order_dict, dict):
            return None, None

        list_price: Optional[Decimal] = None
        total_price: Optional[Decimal] = None

        # 1. Check top-level fields
        for lp_key in ("list_price", "listPrice", "originalPrice", "original_price"):
            if lp_key in order_dict and order_dict[lp_key] is not None:
                list_price = self.parse_price(order_dict[lp_key])
                if list_price is not None:
                    break

        for tp_key in ("total_price", "totalPrice", "total", "chargedPrice", "charged_price"):
            if tp_key in order_dict and order_dict[tp_key] is not None:
                total_price = self.parse_price(order_dict[tp_key])
                if total_price is not None:
                    break

        # 2. Check lineItems array if list_price or total_price not found
        line_items = order_dict.get("lineItems")
        if isinstance(line_items, list) and line_items:
            first_item = line_items[0]
            if isinstance(first_item, dict):
                if list_price is None:
                    for lp_key in ("listPrice", "price", "originalPrice"):
                        if lp_key in first_item and first_item[lp_key] is not None:
                            list_price = self.parse_price(first_item[lp_key])
                            if list_price is not None:
                                break
                if total_price is None:
                    for tp_key in ("totalPrice", "chargedPrice", "price"):
                        if tp_key in first_item and first_item[tp_key] is not None:
                            total_price = self.parse_price(first_item[tp_key])
                            if total_price is not None:
                                break

        # 3. Fallback: if only top-level 'price' or 'priceAmountMicros' is present
        if list_price is None and "price" in order_dict:
            list_price = self.parse_price(order_dict["price"])
        if total_price is None and "price" in order_dict:
            total_price = self.parse_price(order_dict["price"])

        return list_price, total_price

    def detect_order_category(
        self,
        list_price: Optional[Any],
        total_price: Optional[Any],
        threshold: Optional[Decimal] = None,
    ) -> Tuple[Optional[str], Optional[Decimal]]:
        """
        Automatically classifies an order as GPC or Coupon by comparing List Price and Total.
        - GPC if abs(list_price - total_price) <= threshold
        - Coupon if abs(list_price - total_price) > threshold

        Returns: (category: str | None, difference: Decimal | None).
        Returns: (None, None) safely if either price is missing or invalid.
        """
        if list_price is None or total_price is None:
            return None, None

        lp = self.parse_price(list_price)
        tp = self.parse_price(total_price)

        if lp is None or tp is None:
            logger.warning(
                "Invalid price values provided for category detection: list_price=%s, total_price=%s",
                list_price,
                total_price,
            )
            return None, None

        thresh = threshold if threshold is not None else self.get_threshold()
        if thresh is None or thresh < Decimal("0"):
            logger.warning("Invalid detection threshold %s; auto-classification blocked.", thresh)
            return None, None

        diff = abs(lp - tp).quantize(Decimal("0.01"))

        if diff <= thresh:
            return "GPC", diff
        else:
            return "Coupon", diff

    @staticmethod
    def round_reward_amount(list_price: Any) -> Decimal:
        """
        Rounds List Price to the nearest 0.50 increment using exact formula:
        floor((list_price * 2) + 0.5) / 2
        """
        if list_price is None:
            raise ValueError("list_price cannot be None")

        lp = GpcCouponService.parse_price(list_price)
        if lp is None:
            raise ValueError(f"Invalid list_price: {list_price}")

        doubled = (lp * Decimal("2")) + Decimal("0.5")
        floored = doubled.quantize(Decimal("1"), rounding=ROUND_FLOOR)
        rounded = (floored / Decimal("2")).quantize(Decimal("0.01"))
        return rounded

    def calculate_reward_bdt(
        self,
        rounded_amount: Any,
        category: str,
        category_rate: Optional[Decimal] = None,
    ) -> Decimal:
        """
        Calculates final BDT reward:
        reward_bdt = rounded_amount * category_rate
        """
        amt = self.parse_price(rounded_amount)
        if amt is None:
            raise ValueError(f"Invalid rounded_amount: {rounded_amount}")

        rate = category_rate if category_rate is not None else self.get_category_rate(category)
        return (amt * rate).quantize(Decimal("0.01"))

