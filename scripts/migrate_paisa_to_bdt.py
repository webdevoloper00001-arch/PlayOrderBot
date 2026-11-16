"""
Paisa-to-BDT Database Migration Engine for PlayOrderBot.
Converts integer Paisa/minor units into direct Numeric BDT with 2 decimal places.
Enforces exact Decimal arithmetic via scripts.bdt_utils.
Guarantees idempotency, preserves non-monetary counters, and supports negative balances.
"""

from datetime import datetime, timezone
from decimal import Decimal
import json
import logging
from pathlib import Path
import sys
import time
from typing import Any, Dict, List, Optional, Tuple

# Add project root to path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from scripts.bdt_utils import bdt_to_numeric, paisa_to_bdt, quantize_bdt

logger = logging.getLogger("PlayOrderBot.MigrateBDT")

SCHEMA_VERSION = "BDT_V1"


def convert_balance_doc(doc: Dict[str, Any]) -> Tuple[Dict[str, Any], bool]:
    """
    Converts a balance document from Paisa to BDT.
    Supports negative balances and preserves non-monetary counters.
    Returns (updated_doc, was_modified).
    """
    if doc.get("schema_version") == SCHEMA_VERSION and "available_bdt" in doc:
        return doc, False

    updated = dict(doc)
    avail_p = doc.get("available_paisa", 0)
    res_p = doc.get("reserved_paisa", 0)
    cred_p = doc.get("lifetime_credited_paisa", 0)
    paid_p = doc.get("lifetime_paid_paisa", 0)

    # Convert using exact Decimal arithmetic, supporting negative balances
    updated["available_bdt"] = bdt_to_numeric(paisa_to_bdt(avail_p))
    updated["reserved_bdt"] = bdt_to_numeric(paisa_to_bdt(res_p))
    updated["lifetime_credited_bdt"] = bdt_to_numeric(paisa_to_bdt(cred_p))
    updated["lifetime_paid_bdt"] = bdt_to_numeric(paisa_to_bdt(paid_p))

    # Preserve non-monetary counters identically
    updated["available_gpc"] = int(doc.get("available_gpc", 0))
    updated["available_coupon"] = int(doc.get("available_coupon", 0))
    updated["refunded_gpc"] = int(doc.get("refunded_gpc", 0))
    updated["refunded_coupon"] = int(doc.get("refunded_coupon", 0))

    updated["schema_version"] = SCHEMA_VERSION
    updated["migrated_at_utc"] = datetime.now(timezone.utc).isoformat()
    return updated, True


def convert_order_doc(doc: Dict[str, Any]) -> Tuple[Dict[str, Any], bool]:
    """
    Converts an order document from Paisa to BDT.
    Preserves status, categories, and non-monetary identifiers.
    Returns (updated_doc, was_modified).
    """
    if doc.get("schema_version") == SCHEMA_VERSION and "reward_bdt" in doc:
        return doc, False

    updated = dict(doc)
    status = str(doc.get("status") or doc.get("submission_status") or "").strip().upper()
    is_expired = doc.get("is_expired", False) or status in ("ORDER_EXPIRED", "EXPIRED")
    is_rejected = status in ("REJECTED", "REJECT")

    # Payment amount from customer/item
    amt_minor = doc.get("amount_minor", 0)
    updated["payment_amount_bdt"] = bdt_to_numeric(paisa_to_bdt(amt_minor))

    # Reward amount
    reward_p = doc.get("reward_paisa", doc.get("amount_minor", 0))
    orig_reward_p = doc.get("original_reward_paisa", reward_p)

    if is_expired or is_rejected:
        # Expired and rejected orders carry 0.00 BDT reward
        updated["reward_bdt"] = 0.0
    else:
        updated["reward_bdt"] = bdt_to_numeric(paisa_to_bdt(reward_p))

    updated["original_reward_bdt"] = bdt_to_numeric(paisa_to_bdt(orig_reward_p))

    updated["schema_version"] = SCHEMA_VERSION
    updated["migrated_at_utc"] = datetime.now(timezone.utc).isoformat()
    return updated, True


def convert_ledger_doc(doc: Dict[str, Any]) -> Tuple[Dict[str, Any], bool]:
    """
    Converts an immutable ledger document from minor units to BDT.
    Returns (updated_doc, was_modified).
    """
    if doc.get("schema_version") == SCHEMA_VERSION and "amount_bdt" in doc:
        return doc, False

    updated = dict(doc)
    amt_minor = doc.get("amount_minor", 0)
    updated["amount_bdt"] = bdt_to_numeric(paisa_to_bdt(amt_minor))

    if "balance_after_minor" in doc and doc["balance_after_minor"] is not None:
        updated["balance_after_bdt"] = bdt_to_numeric(paisa_to_bdt(doc["balance_after_minor"]))

    updated["schema_version"] = SCHEMA_VERSION
    updated["migrated_at_utc"] = datetime.now(timezone.utc).isoformat()
    return updated, True


def convert_withdrawal_doc(doc: Dict[str, Any]) -> Tuple[Dict[str, Any], bool]:
    """
    Converts a withdrawal document from minor units to BDT.
    Returns (updated_doc, was_modified).
    """
    if doc.get("schema_version") == SCHEMA_VERSION and "amount_bdt" in doc:
        return doc, False

    updated = dict(doc)
    amt_minor = doc.get("amount_minor", 0)
    updated["amount_bdt"] = bdt_to_numeric(paisa_to_bdt(amt_minor))

    if "fee_minor" in doc and doc["fee_minor"] is not None:
        updated["fee_bdt"] = bdt_to_numeric(paisa_to_bdt(doc["fee_minor"]))

    updated["schema_version"] = SCHEMA_VERSION
    updated["migrated_at_utc"] = datetime.now(timezone.utc).isoformat()
    return updated, True


def convert_payment_method_doc(doc: Dict[str, Any]) -> Tuple[Dict[str, Any], bool]:
    """Converts payment method threshold from minor units to BDT."""
    if doc.get("schema_version") == SCHEMA_VERSION and "min_withdrawal_bdt" in doc:
        return doc, False

    updated = dict(doc)
    min_minor = doc.get("min_withdrawal_minor", 30000)
    updated["min_withdrawal_bdt"] = bdt_to_numeric(paisa_to_bdt(min_minor))

    updated["schema_version"] = SCHEMA_VERSION
    updated["migrated_at_utc"] = datetime.now(timezone.utc).isoformat()
    return updated, True


def convert_settings_doc(doc: Dict[str, Any]) -> Tuple[Dict[str, Any], bool]:
    """Converts system settings monetary thresholds and rates to BDT."""
    if doc.get("schema_version") == SCHEMA_VERSION and "min_withdrawal_bdt" in doc:
        return doc, False

    updated = dict(doc)
    if "min_withdrawal_minor" in doc:
        updated["min_withdrawal_bdt"] = bdt_to_numeric(paisa_to_bdt(doc["min_withdrawal_minor"]))
    if "gpc_rate_paisa" in doc:
        updated["gpc_rate_bdt"] = bdt_to_numeric(paisa_to_bdt(doc["gpc_rate_paisa"]))
    if "coupon_rate_paisa" in doc:
        updated["coupon_rate_bdt"] = bdt_to_numeric(paisa_to_bdt(doc["coupon_rate_paisa"]))
    if "usdt_rate_paisa" in doc:
        updated["usdt_rate_bdt"] = bdt_to_numeric(paisa_to_bdt(doc["usdt_rate_paisa"]))

    updated["schema_version"] = SCHEMA_VERSION
    updated["migrated_at_utc"] = datetime.now(timezone.utc).isoformat()
    return updated, True


def convert_dispute_doc(doc: Dict[str, Any]) -> Tuple[Dict[str, Any], bool]:
    """Converts dispute monetary field to BDT."""
    if doc.get("schema_version") == SCHEMA_VERSION and "disputed_amount_bdt" in doc:
        return doc, False

    updated = dict(doc)
    if "disputed_amount_minor" in doc:
        updated["disputed_amount_bdt"] = bdt_to_numeric(paisa_to_bdt(doc["disputed_amount_minor"]))

    updated["schema_version"] = SCHEMA_VERSION
    updated["migrated_at_utc"] = datetime.now(timezone.utc).isoformat()
    return updated, True


COLLECTION_CONVERTERS = {
    "balances": convert_balance_doc,
    "orders": convert_order_doc,
    "ledger_transactions": convert_ledger_doc,
    "withdrawals": convert_withdrawal_doc,
    "payment_methods": convert_payment_method_doc,
    "settings": convert_settings_doc,
    "disputes": convert_dispute_doc,
}


def run_migration(
    firestore_client: Any,
    dry_run: bool = False,
    batch_size: int = 450,
) -> Dict[str, Any]:
    """
    Executes the Paisa-to-BDT database migration.
    Supports in-memory mock or real Firestore Client / Emulator.
    """
    start_time = time.time()
    telemetry: Dict[str, Any] = {
        "status": "COMPLETED" if not dry_run else "DRY_RUN",
        "started_at": datetime.now(timezone.utc).isoformat(),
        "dry_run": dry_run,
        "collections_migrated": {},
        "total_documents_scanned": 0,
        "total_documents_modified": 0,
        "elapsed_seconds": 0.0,
        "errors": [],
    }

    total_scanned = 0
    total_modified = 0

    for col_name, converter in COLLECTION_CONVERTERS.items():
        col_scanned = 0
        col_modified = 0

        if hasattr(firestore_client, "_mock_data"):
            # Mock repository data
            docs_map = firestore_client._mock_data.get(col_name, {})
            for doc_id, doc_data in list(docs_map.items()):
                col_scanned += 1
                try:
                    updated, was_modified = converter(doc_data)
                    if was_modified:
                        col_modified += 1
                        if not dry_run:
                            firestore_client._mock_data[col_name][doc_id] = updated
                except Exception as exc:
                    telemetry["errors"].append(f"{col_name}/{doc_id}: {exc}")
        elif hasattr(firestore_client, "batch") and hasattr(firestore_client, "collection"):
            # Real Firestore Client or Emulator
            col_ref = firestore_client.collection(col_name)
            docs = list(col_ref.stream())
            pending_updates: List[Tuple[Any, Dict[str, Any]]] = []

            for doc in docs:
                col_scanned += 1
                try:
                    data = doc.to_dict() or {}
                    updated, was_modified = converter(data)
                    if was_modified:
                        col_modified += 1
                        pending_updates.append((doc.reference, updated))
                except Exception as exc:
                    telemetry["errors"].append(f"{col_name}/{doc.id}: {exc}")

            if not dry_run and pending_updates:
                for i in range(0, len(pending_updates), batch_size):
                    batch = firestore_client.batch()
                    chunk = pending_updates[i : i + batch_size]
                    for doc_ref, up_data in chunk:
                        batch.set(doc_ref, up_data)
                    batch.commit()

        telemetry["collections_migrated"][col_name] = {
            "scanned": col_scanned,
            "modified": col_modified,
        }
        total_scanned += col_scanned
        total_modified += col_modified

    elapsed = time.time() - start_time
    telemetry["total_documents_scanned"] = total_scanned
    telemetry["total_documents_modified"] = total_modified
    telemetry["elapsed_seconds"] = round(elapsed, 3)

    if telemetry["errors"]:
        telemetry["status"] = "COMPLETED_WITH_ERRORS"

    logger.info(
        "Migration %s finished: %d scanned, %d modified in %.2fs (errors: %d)",
        "DRY RUN" if dry_run else "EXECUTION",
        total_scanned,
        total_modified,
        elapsed,
        len(telemetry["errors"]),
    )
    return telemetry


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    print("Migration engine loaded.")
