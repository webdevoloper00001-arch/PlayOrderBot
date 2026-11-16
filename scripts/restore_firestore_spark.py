"""
Spark Free Plan Application-Level Snapshot Restore Utility for PlayOrderBot.
Validates SHA-256 checksums from manifest.json before restoring,
clears or overwrites target collections, batches document writes (<= 450 per batch),
and confirms 100% document count match post-restore.
"""

from datetime import datetime, timezone
import hashlib
import json
import logging
import os
from pathlib import Path
import sys
import time
from typing import Any, Dict, List, Optional, Tuple

# Add project root to path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from scripts.backup_firestore_spark import sha256_of_file

logger = logging.getLogger("PlayOrderBot.Restore")


def verify_snapshot_integrity(snapshot_dir: Path) -> Tuple[Dict[str, Any], bool, List[str]]:
    """
    Verifies that all files in the snapshot directory match the SHA-256 hashes in manifest.json.
    Returns (manifest_dict, is_valid, list_of_errors).
    """
    snapshot_path = Path(snapshot_dir)
    manifest_file = snapshot_path / "manifest.json"
    errors = []

    if not manifest_file.is_file():
        return {}, False, [f"manifest.json not found in {snapshot_dir}"]

    try:
        with open(manifest_file, "r", encoding="utf-8") as f:
            manifest = json.load(f)
    except Exception as exc:
        return {}, False, [f"Failed to parse manifest.json: {exc}"]

    collections = manifest.get("collections", {})
    agg_hasher = hashlib.sha256()

    for col_name in sorted(collections.keys()):
        meta = collections[col_name]
        col_file = snapshot_path / meta.get("filename", f"{col_name}.jsonl")
        if not col_file.is_file():
            errors.append(f"Missing file for collection {col_name}: {col_file.name}")
            continue

        calculated_sha = sha256_of_file(col_file)
        expected_sha = meta.get("sha256")
        if calculated_sha != expected_sha:
            errors.append(
                f"Checksum mismatch for {col_name}: expected {expected_sha}, got {calculated_sha}"
            )
        agg_hasher.update(calculated_sha.encode("utf-8"))

    expected_agg = manifest.get("manifest_integrity_sha256")
    if expected_agg and agg_hasher.hexdigest() != expected_agg:
        errors.append(
            f"Aggregate manifest integrity mismatch: expected {expected_agg}, got {agg_hasher.hexdigest()}"
        )

    return manifest, len(errors) == 0, errors


def restore_snapshot(
    firestore_client: Any,
    snapshot_dir: Path,
    clear_existing: bool = True,
    batch_size: int = 450,
) -> Dict[str, Any]:
    """
    Restores documents from snapshot_dir into the provided firestore_client (mock or real/emulator).
    Validates hashes prior to restore.
    """
    start_time = time.time()
    snapshot_path = Path(snapshot_dir)

    manifest, is_valid, errors = verify_snapshot_integrity(snapshot_path)
    if not is_valid:
        raise ValueError(f"Snapshot integrity verification failed: {'; '.join(errors)}")

    collections = manifest.get("collections", {})
    restore_summary: Dict[str, Any] = {
        "status": "PASSED",
        "snapshot_timestamp": manifest.get("timestamp_utc"),
        "collections_restored": {},
        "total_restored_documents": 0,
        "elapsed_seconds": 0.0,
    }

    total_restored = 0

    for col_name, meta in collections.items():
        col_file = snapshot_path / meta.get("filename", f"{col_name}.jsonl")
        doc_count = 0

        # Parse records from JSONL
        records: List[Dict[str, Any]] = []
        if col_file.is_file():
            with open(col_file, "r", encoding="utf-8") as f:
                for line in f:
                    line = line.strip()
                    if line:
                        records.append(json.loads(line))

        # Restore to target
        if hasattr(firestore_client, "_mock_data"):
            # Mock repository
            if clear_existing:
                firestore_client._mock_data[col_name] = {}
            for rec in records:
                doc_id = str(rec["_doc_id"])
                firestore_client._mock_data[col_name][doc_id] = rec["_data"]
                doc_count += 1
        elif hasattr(firestore_client, "batch") and hasattr(firestore_client, "collection"):
            # Real Firestore Client or Emulator
            col_ref = firestore_client.collection(col_name)

            if clear_existing:
                # Delete existing documents in batches
                docs_to_delete = list(col_ref.list_documents())
                for i in range(0, len(docs_to_delete), batch_size):
                    batch = firestore_client.batch()
                    for d in docs_to_delete[i : i + batch_size]:
                        batch.delete(d)
                    batch.commit()

            # Insert snapshot documents in batches
            for i in range(0, len(records), batch_size):
                batch = firestore_client.batch()
                chunk = records[i : i + batch_size]
                for rec in chunk:
                    doc_id = str(rec["_doc_id"])
                    doc_ref = col_ref.document(doc_id)
                    batch.set(doc_ref, rec["_data"])
                batch.commit()
                doc_count += len(chunk)
        else:
            raise TypeError("Unsupported Firestore client type for restore")

        expected_count = meta.get("document_count", 0)
        if doc_count != expected_count:
            raise RuntimeError(
                f"Restore count mismatch for {col_name}: expected {expected_count}, restored {doc_count}"
            )

        restore_summary["collections_restored"][col_name] = doc_count
        total_restored += doc_count

    elapsed = time.time() - start_time
    restore_summary["total_restored_documents"] = total_restored
    restore_summary["elapsed_seconds"] = round(elapsed, 3)

    logger.info(
        "Restore completed successfully from %s: %d documents in %.2fs",
        snapshot_dir,
        total_restored,
        elapsed,
    )
    return restore_summary


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    print("Snapshot Restore Module loaded.")
