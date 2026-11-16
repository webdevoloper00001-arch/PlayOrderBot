"""
BDT Monetary Utilities & Invariant Verification for PlayOrderBot.
Enforces strict Python Decimal arithmetic, explicit 2-decimal quantization,
and mathematical balance/ledger invariant assertions.
"""

from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
import logging
from typing import Any, Dict, List, Optional, Tuple

logger = logging.getLogger("PlayOrderBot.BDTUtils")

TWOPLACES = Decimal("0.01")


def quantize_bdt(val: Any) -> Decimal:
    """
    Strictly quantizes any numeric or string representation into a 2-decimal-place Decimal.
    Uses ROUND_HALF_UP rounding.
    Rejects NaN, Infinity, and non-numeric inputs.
    """
    if val is None:
        return Decimal("0.00")
    if isinstance(val, Decimal):
        dec = val
    elif isinstance(val, (int, float)):
        dec = Decimal(str(val))
    elif isinstance(val, str):
        clean = val.strip()
        if not clean:
            return Decimal("0.00")
        try:
            dec = Decimal(clean)
        except (InvalidOperation, ValueError) as exc:
            raise ValueError(f"Invalid monetary string: '{val}'") from exc
    else:
        raise TypeError(f"Unsupported monetary type: {type(val).__name__}")

    if not dec.is_finite():
        raise ValueError(f"Non-finite monetary value encountered: {dec}")

    return dec.quantize(TWOPLACES, rounding=ROUND_HALF_UP)


def paisa_to_bdt(paisa_val: Any) -> Decimal:
    """
    Deterministically converts integer minor units (Paisa) to direct Decimal BDT.
    Formula: BDT = quantize(Decimal(Paisa) / Decimal("100"))
    """
    if paisa_val is None:
        return Decimal("0.00")
    try:
        p_dec = Decimal(str(paisa_val))
    except (InvalidOperation, ValueError) as exc:
        raise ValueError(f"Invalid Paisa value: '{paisa_val}'") from exc

    if not p_dec.is_finite():
        raise ValueError(f"Non-finite Paisa value: {p_dec}")

    bdt_dec = p_dec / Decimal("100")
    return bdt_dec.quantize(TWOPLACES, rounding=ROUND_HALF_UP)


def bdt_to_numeric(val: Any) -> float:
    """Converts a quantized Decimal BDT value to a standard Python float for Firestore storage."""
    return float(quantize_bdt(val))


def format_bdt(val: Any) -> str:
    """Formats a monetary value as a standard BDT string with 2 decimal places (e.g. '295.00')."""
    return f"{quantize_bdt(val):.2f}"


def is_valid_monetary_amount(val: Any, allow_negative: bool = False) -> Tuple[bool, Optional[str]]:
    """
    Validates whether a value is a legitimate monetary amount.
    Returns (is_valid, error_reason).
    """
    try:
        dec = quantize_bdt(val)
    except Exception as exc:
        return False, str(exc)

    if not allow_negative and dec < Decimal("0.00"):
        return False, f"Negative value {dec} not permitted for this field"

    return True, None


def verify_user_invariants(
    user_id: int,
    balance: Dict[str, Any],
    ledger_entries: List[Dict[str, Any]],
    withdrawals: List[Dict[str, Any]],
) -> Dict[str, Any]:
    """
    Mathematically verifies all 5 balance and ledger invariants for a single user:
    1. Conservation of Funds: available + reserved + lifetime_paid == lifetime_credited + adjustments
    2. Ledger Balance Equivalence: available == sum(ledger.amount_bdt)
    3. Active Reservation Integrity: reserved == sum(active withdrawals)
    4. Lifetime Disbursed Integrity: lifetime_paid == sum(paid withdrawals)
    5. Non-monetary counters non-negative: available_gpc >= 0, available_coupon >= 0, etc.

    Returns a detailed validation summary dictionary.
    """
    uid = int(user_id)
    avail_bdt = quantize_bdt(balance.get("available_bdt", balance.get("available_paisa", 0) / 100.0))
    res_bdt = quantize_bdt(balance.get("reserved_bdt", balance.get("reserved_paisa", 0) / 100.0))
    cred_bdt = quantize_bdt(balance.get("lifetime_credited_bdt", balance.get("lifetime_credited_paisa", 0) / 100.0))
    paid_bdt = quantize_bdt(balance.get("lifetime_paid_bdt", balance.get("lifetime_paid_paisa", 0) / 100.0))

    # Sum ledger entries
    ledger_sum = Decimal("0.00")
    admin_adjustments = Decimal("0.00")
    for e in ledger_entries:
        amt = quantize_bdt(e.get("amount_bdt", e.get("amount_minor", 0) / 100.0))
        ledger_sum += amt
        etype = str(e.get("entry_type") or "").strip().upper()
        if etype == "ADMIN_ADJUSTMENT":
            admin_adjustments += amt

    # Sum withdrawals
    active_statuses = ("REQUESTED", "UNDER_REVIEW", "APPROVED", "PROCESSING")
    active_withdrawal_sum = Decimal("0.00")
    completed_withdrawal_sum = Decimal("0.00")
    for w in withdrawals:
        amt = quantize_bdt(w.get("amount_bdt", w.get("amount_minor", 0) / 100.0))
        status = str(w.get("status") or "").strip().upper()
        if status in active_statuses:
            active_withdrawal_sum += amt
        elif status == "PAID":
            completed_withdrawal_sum += amt

    # Invariant Checks
    # Invariant 1: Conservation of Funds
    # available + reserved + lifetime_paid == lifetime_credited + admin_adjustments
    left_hand = avail_bdt + res_bdt + paid_bdt
    right_hand = cred_bdt + admin_adjustments
    conservation_diff = abs(left_hand - right_hand)
    conservation_ok = conservation_diff == Decimal("0.00")

    # Invariant 2: Ledger Balance Equivalence
    # available == sum(ledger deltas)
    ledger_diff = abs(avail_bdt - ledger_sum)
    ledger_ok = ledger_diff == Decimal("0.00")

    # Invariant 3: Active Reservation Integrity
    # reserved == sum(active withdrawals)
    res_diff = abs(res_bdt - active_withdrawal_sum)
    reservation_ok = res_diff == Decimal("0.00")

    # Invariant 4: Lifetime Disbursed Integrity
    # lifetime_paid == sum(paid withdrawals)
    paid_diff = abs(paid_bdt - completed_withdrawal_sum)
    disbursed_ok = paid_diff == Decimal("0.00")

    # Invariant 5: Non-monetary counters >= 0
    counters_ok = (
        int(balance.get("available_gpc", 0)) >= 0
        and int(balance.get("available_coupon", 0)) >= 0
        and int(balance.get("refunded_gpc", 0)) >= 0
        and int(balance.get("refunded_coupon", 0)) >= 0
    )

    all_ok = conservation_ok and ledger_ok and reservation_ok and disbursed_ok and counters_ok

    return {
        "user_id": uid,
        "is_valid": all_ok,
        "invariants": {
            "conservation_of_funds": {
                "ok": conservation_ok,
                "available": str(avail_bdt),
                "reserved": str(res_bdt),
                "lifetime_paid": str(paid_bdt),
                "lifetime_credited": str(cred_bdt),
                "admin_adjustments": str(admin_adjustments),
                "diff": str(conservation_diff),
            },
            "ledger_equivalence": {
                "ok": ledger_ok,
                "available_bdt": str(avail_bdt),
                "ledger_sum": str(ledger_sum),
                "diff": str(ledger_diff),
            },
            "active_reservation": {
                "ok": reservation_ok,
                "reserved_bdt": str(res_bdt),
                "active_withdrawals_sum": str(active_withdrawal_sum),
                "diff": str(res_diff),
            },
            "lifetime_disbursed": {
                "ok": disbursed_ok,
                "lifetime_paid_bdt": str(paid_bdt),
                "completed_withdrawals_sum": str(completed_withdrawal_sum),
                "diff": str(paid_diff),
            },
            "non_monetary_counters": {
                "ok": counters_ok,
                "available_gpc": int(balance.get("available_gpc", 0)),
                "available_coupon": int(balance.get("available_coupon", 0)),
                "refunded_gpc": int(balance.get("refunded_gpc", 0)),
                "refunded_coupon": int(balance.get("refunded_coupon", 0)),
            },
        },
    }
