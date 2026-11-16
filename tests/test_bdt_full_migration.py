"""
Comprehensive Unit & Integration Test Suite for PlayOrderBot BDT Migration (Stage 1).
Tests:
1. Exact Decimal Arithmetic & Rounding (scripts.bdt_utils)
2. Paisa-to-BDT Conversion Precision & Standard Benchmarks
3. Negative Balance Handling & Clawback Non-clamping
4. Strict Preservation of Non-Monetary Counters
5. Minimum Withdrawal Threshold Conversion (300.00 BDT)
6. Expired & Rejected Order Reward Zeroing with Original Reward Retention
7. Migration Idempotency (repeated runs do not corrupt data)
8. Cold Snapshot Extraction & Manifest SHA-256 Verification
9. Tamper Detection & Restore Security Guards
10. Mathematical Invariant Verification & Violation Detection
"""

from decimal import Decimal
import json
from pathlib import Path
import shutil
import tempfile
import unittest

from app.database.firestore_repo import FirestoreRepository
from scripts.backup_firestore_spark import backup_collections, sha256_of_file
from scripts.bdt_utils import (
    bdt_to_numeric,
    format_bdt,
    is_valid_monetary_amount,
    paisa_to_bdt,
    quantize_bdt,
    verify_user_invariants,
)
from scripts.migrate_paisa_to_bdt import (
    SCHEMA_VERSION,
    convert_balance_doc,
    convert_order_doc,
    convert_ledger_doc,
    convert_withdrawal_doc,
    run_migration,
)
from scripts.reconcile_bdt_migration import run_reconciliation
from scripts.rehearse_bdt_migration import execute_full_rehearsal, seed_synthetic_dataset
from scripts.restore_firestore_spark import restore_snapshot, verify_snapshot_integrity


class TestBDTFullMigration(unittest.TestCase):
    def setUp(self):
        self.repo = FirestoreRepository(use_mock=True)

    def test_01_quantize_and_decimal_arithmetic(self):
        """Validates exact Decimal arithmetic, 2-decimal quantization, and HALF_UP rounding."""
        self.assertEqual(quantize_bdt(295), Decimal("295.00"))
        self.assertEqual(quantize_bdt("295.005"), Decimal("295.01"))
        self.assertEqual(quantize_bdt("295.004"), Decimal("295.00"))
        self.assertEqual(quantize_bdt(Decimal("85.00")), Decimal("85.00"))
        self.assertEqual(quantize_bdt(0), Decimal("0.00"))
        self.assertEqual(quantize_bdt(None), Decimal("0.00"))
        self.assertEqual(quantize_bdt("-85.50"), Decimal("-85.50"))

        # Rejects NaN, Inf
        with self.assertRaises(ValueError):
            quantize_bdt("NaN")
        with self.assertRaises(ValueError):
            quantize_bdt("Infinity")

    def test_02_paisa_to_bdt_conversion_benchmarks(self):
        """Validates conversion on owner-specified monetary benchmarks."""
        self.assertEqual(paisa_to_bdt(29500), Decimal("295.00"))
        self.assertEqual(paisa_to_bdt(8500), Decimal("85.00"))
        self.assertEqual(paisa_to_bdt(15000), Decimal("150.00"))
        self.assertEqual(paisa_to_bdt(30000), Decimal("300.00"))
        self.assertEqual(paisa_to_bdt(0), Decimal("0.00"))
        self.assertEqual(paisa_to_bdt(-8500), Decimal("-85.00"))

        self.assertEqual(format_bdt(paisa_to_bdt(29500)), "295.00")
        self.assertEqual(bdt_to_numeric(paisa_to_bdt(29500)), 295.0)

    def test_03_negative_balance_support(self):
        """Verifies that negative balances are fully supported and not clamped to 0."""
        balance_doc = {
            "user_id": 999,
            "available_paisa": -8500,
            "reserved_paisa": 0,
            "lifetime_credited_paisa": 0,
            "lifetime_paid_paisa": 8500,
            "available_gpc": 0,
            "refunded_gpc": 1,
        }
        updated, modified = convert_balance_doc(balance_doc)
        self.assertTrue(modified)
        self.assertEqual(updated["available_bdt"], -85.0)
        self.assertEqual(updated["reserved_bdt"], 0.0)
        self.assertEqual(updated["lifetime_paid_bdt"], 85.0)

        # Monetary validator accepts negative when allow_negative=True
        valid, err = is_valid_monetary_amount(updated["available_bdt"], allow_negative=True)
        self.assertTrue(valid)
        self.assertIsNone(err)

        # Fails when allow_negative=False
        valid, err = is_valid_monetary_amount(updated["available_bdt"], allow_negative=False)
        self.assertFalse(valid)
        self.assertIn("Negative value", err)

    def test_04_preservation_of_non_monetary_counters(self):
        """Ensures non-monetary counters (GPC/Coupon counts) are completely preserved."""
        balance_doc = {
            "user_id": 1234,
            "available_paisa": 17000,
            "reserved_paisa": 0,
            "lifetime_credited_paisa": 17000,
            "lifetime_paid_paisa": 0,
            "available_gpc": 2,
            "available_coupon": 5,
            "refunded_gpc": 1,
            "refunded_coupon": 0,
        }
        updated, _ = convert_balance_doc(balance_doc)
        self.assertEqual(updated["available_gpc"], 2)
        self.assertEqual(updated["available_coupon"], 5)
        self.assertEqual(updated["refunded_gpc"], 1)
        self.assertEqual(updated["refunded_coupon"], 0)
        self.assertEqual(updated["user_id"], 1234)

    def test_05_expired_and_rejected_orders_reward_zeroing(self):
        """Verifies expired and rejected orders receive reward_bdt=0.00 while preserving original reward."""
        expired_order = {
            "order_code": "EXP-1",
            "status": "ORDER_EXPIRED",
            "is_expired": True,
            "amount_minor": 0,
            "reward_paisa": 0,
            "original_reward_paisa": 8500,
        }
        up_exp, _ = convert_order_doc(expired_order)
        self.assertEqual(up_exp["reward_bdt"], 0.0)
        self.assertEqual(up_exp["original_reward_bdt"], 85.0)

        rejected_order = {
            "order_code": "REJ-1",
            "status": "REJECTED",
            "amount_minor": 0,
            "reward_paisa": 0,
            "original_reward_paisa": 7500,
        }
        up_rej, _ = convert_order_doc(rejected_order)
        self.assertEqual(up_rej["reward_bdt"], 0.0)
        self.assertEqual(up_rej["original_reward_bdt"], 75.0)

    def test_06_minimum_withdrawal_conversion(self):
        """Verifies 30000 paisa minimum withdrawal becomes exactly 300.00 BDT."""
        setting_doc = {"min_withdrawal_minor": 30000}
        from scripts.migrate_paisa_to_bdt import convert_settings_doc

        up_set, _ = convert_settings_doc(setting_doc)
        self.assertEqual(up_set["min_withdrawal_bdt"], 300.0)

    def test_07_migration_idempotency(self):
        """Running the migration twice must produce identical results without double-converting."""
        seed_synthetic_dataset(self.repo)

        # Run 1
        res1 = run_migration(self.repo, dry_run=False)
        self.assertEqual(res1["status"], "COMPLETED")
        self.assertGreater(res1["total_documents_modified"], 0)

        # Snapshot state after Run 1
        state_after_run1 = json.loads(json.dumps(self.repo._mock_data))

        # Run 2
        res2 = run_migration(self.repo, dry_run=False)
        self.assertEqual(res2["status"], "COMPLETED")
        self.assertEqual(res2["total_documents_modified"], 0)

        # Database state after Run 2 must be identical to Run 1
        self.assertEqual(self.repo._mock_data, state_after_run1)

    def test_08_cold_snapshot_and_restore_round_trip(self):
        """Validates that backup and restore produce an identical database state."""
        seed_synthetic_dataset(self.repo)
        original_state = json.loads(json.dumps(self.repo._mock_data))

        temp_dir = Path(tempfile.mkdtemp(prefix="test_backup_"))
        try:
            snapshot_dir = temp_dir / "snapshot"
            manifest = backup_collections(self.repo, output_dir=snapshot_dir)
            self.assertGreater(manifest["total_documents"], 0)
            self.assertTrue((snapshot_dir / "manifest.json").is_file())

            # Corrupt repository
            self.repo._mock_data["balances"] = {}
            self.assertEqual(len(self.repo._mock_data["balances"]), 0)

            # Restore
            res = restore_snapshot(self.repo, snapshot_dir=snapshot_dir)
            self.assertEqual(res["status"], "PASSED")
            self.assertEqual(self.repo._mock_data, original_state)
        finally:
            shutil.rmtree(temp_dir, ignore_errors=True)

    def test_09_tamper_detection_in_snapshot(self):
        """Snapshot restore must fail and abort if any file has been modified or corrupted."""
        seed_synthetic_dataset(self.repo)
        temp_dir = Path(tempfile.mkdtemp(prefix="test_tamper_"))
        try:
            snapshot_dir = temp_dir / "snapshot"
            backup_collections(self.repo, output_dir=snapshot_dir)

            # Tamper with balances.jsonl by appending garbage
            balances_file = snapshot_dir / "balances.jsonl"
            with open(balances_file, "a", encoding="utf-8") as f:
                f.write('{"tampered": true}\n')

            # Verify integrity detection
            manifest, is_valid, errors = verify_snapshot_integrity(snapshot_dir)
            self.assertFalse(is_valid)
            self.assertTrue(any("Checksum mismatch" in e for e in errors))

            # Attempting restore must raise ValueError
            with self.assertRaises(ValueError):
                restore_snapshot(self.repo, snapshot_dir=snapshot_dir)
        finally:
            shutil.rmtree(temp_dir, ignore_errors=True)

    def test_10_reconciliation_detects_violations(self):
        """Reconciliation auditor must catch artificial ledger and balance discrepancies."""
        seed_synthetic_dataset(self.repo)
        run_migration(self.repo, dry_run=False)

        # Baseline: clean reconciliation passes
        clean_res = run_reconciliation(self.repo)
        self.assertEqual(clean_res["status"], "PASSED")
        self.assertEqual(len(clean_res["violations"]), 0)

        # Tamper user 1001 available_bdt by +10.00 BDT
        self.repo._mock_data["balances"]["1001"]["available_bdt"] += 10.00

        tampered_res = run_reconciliation(self.repo)
        self.assertEqual(tampered_res["status"], "FAILED")
        self.assertGreater(len(tampered_res["violations"]), 0)

    def test_11_full_end_to_end_rehearsal_success(self):
        """Validates that execute_full_rehearsal() completes all 8 phases with SUCCESS verdict."""
        rehearsal_out = execute_full_rehearsal()
        self.assertEqual(rehearsal_out["verdict"], "SUCCESS")
        for phase_name, p_info in rehearsal_out["phases"].items():
            self.assertIn(p_info.get("status"), ("PASSED", "SUCCESS"), f"{phase_name} failed")


if __name__ == "__main__":
    unittest.main()
