"""
Spark Free Plan Application-Level Snapshot Backup Utility for PlayOrderBot.
Extracts documents from Cloud Firestore collections via deterministic streaming,
validates collection counts via aggregation, serializes to NDJSON (.jsonl),
computes SHA-256 checksums per file, and generates a tamper-evident manifest.json.
"""

from datetime import datetime, timezone
import hashlib
import json
import logging
import os
from pathlib import Path
import sys
import time
from typing import Any, Dict, List, Optional

# Add project root to path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from scripts.bdt_utils import quantize_bdt

logger = logging.getLogger("PlayOrderBot.Backup")

DEFAULT_COLLECTIONS = [
    "users",
    "balances",
    "orders",
    "ledger_transactions",
    "withdrawals",
    "payment_methods",
    "settings",
    "support_records",
    "disputes",
    "audit_logs",
    "bot_state",
    "webhook_updates",
]


def _json_serializer(obj: Any) -> Any:
    """Helper to serialize datetime and complex types into JSON."""
    if isinstance(obj, datetime):
        return obj.isoformat()
    if hasattr(obj, "to_datetime"):
        return obj.to_datetime().isoformat()
    raise TypeError(f"Type {type(obj)} not serializable")


def sha256_of_file(filepath: Path) -> str:
    """Calculates SHA-256 checksum of a file."""
    hasher = hashlib.sha256()
    with open(filepath, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            hasher.update(chunk)
    return hasher.hexdigest()


def backup_collections(
    firestore_client: Any,
    output_dir: Optional[Path] = None,
    collections: Optional[List[str]] = None,
    environment_tag: str = "local_rehearsal",
) -> Dict[str, Any]:
    """
    Exports specified collections to an NDJSON snapshot with SHA-256 integrity verification.
    Works transparently with real Firestore Client, Emulator, or FirestoreRepository mock data.
    """
    start_time = time.time()
    timestamp_str = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")

    if output_dir is None:
        output_dir = Path("backups") / f"snapshot_{timestamp_str}"
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    target_collections = collections or DEFAULT_COLLECTIONS
    manifest: Dict[str, Any] = {
        "version": "1.0",
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "environment": environment_tag,
        "collections": {},
        "total_documents": 0,
        "total_bytes": 0,
        "elapsed_seconds": 0.0,
        "manifest_integrity_sha256": "",
    }

    total_docs = 0
    total_bytes = 0

    for col_name in target_collections:
        col_file = output_dir / f"{col_name}.jsonl"
        doc_count = 0
        file_bytes = 0

        # Check if using mock data or real Firestore client
        if hasattr(firestore_client, "_mock_data"):
            # Mock repo internal structure
            docs_map = firestore_client._mock_data.get(col_name, {})
            expected_count = len(docs_map)
            with open(col_file, "w", encoding="utf-8") as f:
                for doc_id, doc_data in docs_map.items():
                    record = {
                        "_doc_id": doc_id,
                        "_data": doc_data,
                    }
                    line = json.dumps(record, default=_json_serializer, sort_keys=True) + "\n"
                    f.write(line)
                    doc_count += 1
        elif hasattr(firestore_client, "collection"):
            # Real Firestore Client or Emulator
            col_ref = firestore_client.collection(col_name)

            # Get pre-stream expected count if aggregation count() is supported
            expected_count = None
            try:
                count_query = col_ref.count()
                count_snapshot = count_query.get()
                expected_count = count_snapshot[0][0].value
            except Exception:
                # Count aggregation might not be supported in older client libraries
                expected_count = None

            with open(col_file, "w", encoding="utf-8") as f:
                for doc in col_ref.stream():
                    record = {
                        "_doc_id": doc.id,
                        "_data": doc.to_dict(),
                    }
                    line = json.dumps(record, default=_json_serializer, sort_keys=True) + "\n"
                    f.write(line)
                    doc_count += 1

            if expected_count is not None and doc_count != expected_count:
                raise RuntimeError(
                    f"Backup count mismatch for {col_name}: expected {expected_count}, got {doc_count}"
                )
        else:
            raise TypeError("Unsupported Firestore client type for backup")

        file_bytes = os.path.getsize(col_file)
        file_sha256 = sha256_of_file(col_file)

        manifest["collections"][col_name] = {
            "document_count": doc_count,
            "file_bytes": file_bytes,
            "filename": col_file.name,
            "sha256": file_sha256,
        }
        total_docs += doc_count
        total_bytes += file_bytes

    elapsed = time.time() - start_time
    manifest["total_documents"] = total_docs
    manifest["total_bytes"] = total_bytes
    manifest["elapsed_seconds"] = round(elapsed, 3)

    # Compute aggregate integrity SHA-256 over all collection hashes
    agg_hasher = hashlib.sha256()
    for col_name in sorted(manifest["collections"].keys()):
        agg_hasher.update(manifest["collections"][col_name]["sha256"].encode("utf-8"))
    manifest["manifest_integrity_sha256"] = agg_hasher.hexdigest()

    # Write manifest.json
    manifest_file = output_dir / "manifest.json"
    with open(manifest_file, "w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=2, sort_keys=True)

    logger.info(
        "Backup completed successfully to %s: %d documents, %d bytes in %.2fs",
        output_dir,
        total_docs,
        total_bytes,
        elapsed,
    )
    return manifest


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    from app.database.firestore_repo import FirestoreRepository

    repo = FirestoreRepository(use_mock=True)
    manifest_res = backup_collections(repo)
    print(json.dumps(manifest_res, indent=2))
