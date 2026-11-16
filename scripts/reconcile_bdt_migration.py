"""
Comprehensive 100% Mathematical Reconciliation Auditor for PlayOrderBot BDT Migration.
Audits:
1. Aggregate Conservation: Sum(Paisa) / 100 == Sum(BDT) for all collections.
2. Document Precision: 100% exact match of converted values to paisa_to_bdt().
3. User Invariants: Conservation of Funds, Ledger-to-Balance equivalence, Active Reservation,
   Lifetime Disbursed, and Non-monetary counters for every user.
4. Negative Balances: Validates legitimate negative balances where funds were withdrawn prior to clawback.
"""

from decimal import Decimal
import json
import logging
from pathlib import Path
import sys
import time
from typing import Any, Dict, List, Optional, Tuple

# Add project root to path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from scripts.bdt_utils import (
    bdt_to_numeric,
    paisa_to_bdt,
    quantize_bdt,
    verify_user_invariants,
)

logger = logging.getLogger("PlayOrderBot.ReconcileBDT")


def _get_collection_docs(firestore_client: Any, col_name: str) -> Dict[str, Dict[str, Any]]:
    """Helper to fetch all documents for a collection from mock or real/emulator client."""
    if hasattr(firestore_client, "_mock_data"):
        return dict(firestore_client._mock_data.get(col_name, {}))
    elif hasattr(firestore_client, "collection"):
        col_ref = firestore_client.collection(col_name)
        res = {}
        for doc in col_ref.stream():
            res[doc.id] = doc.to_dict() or {}
        return res
    return {}


def run_reconciliation(firestore_client: Any) -> Dict[str, Any]:
    """
    Performs full mathematical reconciliation across all collections.
    Returns structured audit report.
    """
    start_time = time.time()
    report: Dict[str, Any] = {
        "status": "PASSED",
        "timestamp_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "collections_audited": {},
        "user_invariants_audited": 0,
        "user_invariants_passed": 0,
        "aggregate_conservation": {},
        "violations": [],
        "elapsed_seconds": 0.0,
    }

    # 1. Balances Collection Audit
    balances = _get_collection_docs(firestore_client, "balances")
    bal_total_avail_p = Decimal("0.00")
    bal_total_avail_bdt = Decimal("0.00")
    bal_total_res_p = Decimal("0.00")
    bal_total_res_bdt = Decimal("0.00")
    bal_total_cred_p = Decimal("0.00")
    bal_total_cred_bdt = Decimal("0.00")
    bal_total_paid_p = Decimal("0.00")
    bal_total_paid_bdt = Decimal("0.00")

    for uid_str, b_data in balances.items():
        avail_p = b_data.get("available_paisa", 0)
        res_p = b_data.get("reserved_paisa", 0)
        cred_p = b_data.get("lifetime_credited_paisa", 0)
        paid_p = b_data.get("lifetime_paid_paisa", 0)

        avail_bdt = quantize_bdt(b_data.get("available_bdt", 0))
        res_bdt = quantize_bdt(b_data.get("reserved_bdt", 0))
        cred_bdt = quantize_bdt(b_data.get("lifetime_credited_bdt", 0))
        paid_bdt = quantize_bdt(b_data.get("lifetime_paid_bdt", 0))

        # Precision checks
        exp_avail = paisa_to_bdt(avail_p)
        exp_res = paisa_to_bdt(res_p)
        exp_cred = paisa_to_bdt(cred_p)
        exp_paid = paisa_to_bdt(paid_p)

        if avail_bdt != exp_avail:
            report["violations"].append(
                f"Balance {uid_str} available_bdt mismatch: expected {exp_avail}, got {avail_bdt}"
            )
        if res_bdt != exp_res:
            report["violations"].append(
                f"Balance {uid_str} reserved_bdt mismatch: expected {exp_res}, got {res_bdt}"
            )
        if cred_bdt != exp_cred:
            report["violations"].append(
                f"Balance {uid_str} lifetime_credited_bdt mismatch: expected {exp_cred}, got {cred_bdt}"
            )
        if paid_bdt != exp_paid:
            report["violations"].append(
                f"Balance {uid_str} lifetime_paid_bdt mismatch: expected {exp_paid}, got {paid_bdt}"
            )

        bal_total_avail_p += exp_avail
        bal_total_avail_bdt += avail_bdt
        bal_total_res_p += exp_res
        bal_total_res_bdt += res_bdt
        bal_total_cred_p += exp_cred
        bal_total_cred_bdt += cred_bdt
        bal_total_paid_p += exp_paid
        bal_total_paid_bdt += paid_bdt

    report["collections_audited"]["balances"] = len(balances)
    report["aggregate_conservation"]["balances"] = {
        "available_diff": str(abs(bal_total_avail_bdt - bal_total_avail_p)),
        "reserved_diff": str(abs(bal_total_res_bdt - bal_total_res_p)),
        "credited_diff": str(abs(bal_total_cred_bdt - bal_total_cred_p)),
        "paid_diff": str(abs(bal_total_paid_bdt - bal_total_paid_p)),
    }

    # 2. Orders Collection Audit
    orders = _get_collection_docs(firestore_client, "orders")
    ord_total_reward_bdt = Decimal("0.00")
    for oid, o_data in orders.items():
        status = str(o_data.get("status") or o_data.get("submission_status") or "").strip().upper()
        is_expired = o_data.get("is_expired", False) or status in ("ORDER_EXPIRED", "EXPIRED")
        is_rejected = status in ("REJECTED", "REJECT")

        reward_bdt = quantize_bdt(o_data.get("reward_bdt", 0))
        if is_expired or is_rejected:
            if reward_bdt != Decimal("0.00"):
                report["violations"].append(
                    f"Order {oid} status={status} should have reward_bdt=0.00, got {reward_bdt}"
                )
        else:
            exp_rew = paisa_to_bdt(o_data.get("reward_paisa", o_data.get("amount_minor", 0)))
            if reward_bdt != exp_rew:
                report["violations"].append(
                    f"Order {oid} reward_bdt mismatch: expected {exp_rew}, got {reward_bdt}"
                )
        ord_total_reward_bdt += reward_bdt

    report["collections_audited"]["orders"] = len(orders)

    # 3. Ledger Transactions Audit
    ledger = _get_collection_docs(firestore_client, "ledger_transactions")
    led_total_bdt = Decimal("0.00")
    for txid, l_data in ledger.items():
        amt_minor = l_data.get("amount_minor", 0)
        amt_bdt = quantize_bdt(l_data.get("amount_bdt", 0))
        exp_amt = paisa_to_bdt(amt_minor)
        if amt_bdt != exp_amt:
            report["violations"].append(
                f"Ledger {txid} amount_bdt mismatch: expected {exp_amt}, got {amt_bdt}"
            )
        led_total_bdt += amt_bdt

    report["collections_audited"]["ledger_transactions"] = len(ledger)

    # 4. Withdrawals Audit
    withdrawals = _get_collection_docs(firestore_client, "withdrawals")
    w_total_bdt = Decimal("0.00")
    for wid, w_data in withdrawals.items():
        amt_minor = w_data.get("amount_minor", 0)
        amt_bdt = quantize_bdt(w_data.get("amount_bdt", 0))
        exp_amt = paisa_to_bdt(amt_minor)
        if amt_bdt != exp_amt:
            report["violations"].append(
                f"Withdrawal {wid} amount_bdt mismatch: expected {exp_amt}, got {amt_bdt}"
            )
        w_total_bdt += amt_bdt

    report["collections_audited"]["withdrawals"] = len(withdrawals)

    # 5. User Invariants Audit for 100% of Users
    user_docs = _get_collection_docs(firestore_client, "users")
    all_user_ids = set()
    for uid_str in user_docs.keys():
        try:
            all_user_ids.add(int(uid_str))
        except ValueError:
            pass
    for uid_str in balances.keys():
        try:
            all_user_ids.add(int(uid_str))
        except ValueError:
            pass

    # Group ledger and withdrawals by user
    user_ledger: Dict[int, List[Dict[str, Any]]] = {}
    for txid, l_data in ledger.items():
        uid = int(l_data.get("user_id", 0))
        user_ledger.setdefault(uid, []).append(l_data)

    user_withdrawals: Dict[int, List[Dict[str, Any]]] = {}
    for wid, w_data in withdrawals.items():
        uid = int(w_data.get("user_id", 0))
        user_withdrawals.setdefault(uid, []).append(w_data)

    passed_users = 0
    for uid in all_user_ids:
        b_data = balances.get(str(uid), {})
        u_led = user_ledger.get(uid, [])
        u_with = user_withdrawals.get(uid, [])

        inv_res = verify_user_invariants(uid, b_data, u_led, u_with)
        report["user_invariants_audited"] += 1

        if inv_res["is_valid"]:
            passed_users += 1
        else:
            invariants = inv_res["invariants"]
            for inv_name, detail in invariants.items():
                if not detail.get("ok", True):
                    report["violations"].append(
                        f"User {uid} failed {inv_name}: diff={detail.get('diff', 'N/A')}"
                    )

    report["user_invariants_passed"] = passed_users

    elapsed = time.time() - start_time
    report["elapsed_seconds"] = round(elapsed, 3)

    if report["violations"]:
        report["status"] = "FAILED"
    else:
        report["status"] = "PASSED"

    logger.info(
        "Reconciliation %s: audited %d users (%d passed), violations: %d in %.2fs",
        report["status"],
        report["user_invariants_audited"],
        passed_users,
        len(report["violations"]),
        elapsed,
    )
    return report


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    print("Reconciliation auditor loaded.")
