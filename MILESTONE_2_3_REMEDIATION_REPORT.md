# Milestone 2.3 Conditional Pass Remediation Report
**Project:** PlayOrderBot  
**Repository Path:** `C:\Users\UseR\PlayOrderBot`  
**Git Branch:** `main`  
**Role:** Senior Python Backend Engineer, Security Engineer, and Firestore Architect  
**Core Architecture Principle:** **BUILD ONCE, CONFIGURE ANYWHERE**  
**Remediation Date:** November 17, 2026  
**Final Remediation Verdict:** **PASS — ALL REQUIRED REMEDIATION COMPLETE**

---

## 1. Initial Git Status & Safety Verification

Prior to performing any remediation changes, the repository and branch were inspected and verified:
- **Repository:** `C:\Users\UseR\PlayOrderBot`
- **Branch:** `main` (up to date with `origin/main`)
- **Safety Boundary:** The separate Client Bot repository (`C:\Users\UseR\Sheikh-Ibrahim-PlayOrderBot-Client`) was never accessed or modified.
- **Preserved User Modifications:** Uncommitted user files (`app/handlers/user_handlers.py`, `app/localization/messages.py`, `web/src/pages/WithdrawalsPage.jsx`, `web/src/api/client.js`) were strictly preserved without modification.
- **Audit Basis:** Remediation was executed strictly against the findings in `MILESTONE_2_3_INDEPENDENT_AUDIT_REPORT.md`.

---

## 2. Finding 1: Canonical Identity and Mirror Divergence

### 2.1 Root Cause Analysis
During previous turns, a file-save discrepancy occurred on `app/services/audit_service.py` (LastWriteTime 9:06:47 PM vs `functions/app/services/audit_service.py` 9:01:09 PM).
In `app/services/audit_service.py`, `actor_telegram_id` was coerced using `numeric_tid or 0`. For non-Telegram actors (such as `"webadmin:alice"` or `"system"`), `numeric_tid` is `None`. Coercing `None` to `0` violated canonical identity requirements, causing:
1. `tests/test_canonical_identity.py` (line 59) to fail (`AssertionError: 0 is not None`).
2. `tests/test_mirror_parity.py` to fail due to SHA-256 divergence against `functions/app/services/audit_service.py`.

### 2.2 Technical Fix Applied
1. In `app/services/audit_service.py`:
   - Line 110: `numeric_tid = None` (fallback when non-numeric).
   - Line 127: `"actor_telegram_id": numeric_tid` (preserves `None` when absent).
   - Line 152: `actor_telegram_id=numeric_tid` (passes `None` to `record_audit`).
   - Line 171: Passes `numeric_tid` (stored as `NULL` in SQLite).
2. Synchronized `app/services/audit_service.py` -> `functions/app/services/audit_service.py`.
3. Verified 100% SHA-256 byte-for-byte mirror parity.

### 2.3 Verification
- `tests/test_canonical_identity.py`: **5 of 5 tests passed in 0.009s**.
- `tests/test_mirror_parity.py`: **Passed in 0.085s**.

---

## 3. Finding 2: PII Sanitizer Financial Account Key Coverage

### 3.1 Root Cause Analysis
In `app/common/pii_sanitizer.py`, `FINANCIAL_ACCOUNT_KEYS` used exact set membership (`norm_k in FINANCIAL_ACCOUNT_KEYS`) against only 7 fixed strings. As demonstrated in the audit, common industry variations (snake_case, camelCase, and provider-specific fields like `bank_account_number`, `default_wallet_number`, `bkash_account`, `nagad_account`, `rocket_account`, `upay_account`, and `bankAccountNumber`) bypassed masking and remained in plaintext.

### 3.2 Technical Fix Applied
1. **Engineered Sensitive Financial Classifier (`is_financial_account_key`):**
   - Implemented `is_financial_account_key(norm_k: str) -> bool` in `app/common/pii_sanitizer.py`.
   - Expanded explicit set `FINANCIAL_ACCOUNT_KEYS` to include: `bankaccountnumber`, `defaultwalletnumber`, `recipientwalletnumber`, `recipientaccount`, `recipientaccountnumber`, `bkashaccount`, `bkashnumber`, `nagadaccount`, `nagadnumber`, `rocketaccount`, `rocketnumber`, `upayaccount`, `upaynumber`, `cryptowallet`, `walletaddress`, `paymentaccount`, `paymentaccountnumber`.
   - **Provider-Aware Heuristics:** Automatically detects any key containing provider identifiers (`bkash`, `nagad`, `rocket`, `upay`) combined with account terms (`account`, `number`, `wallet`, `no`, `phone`).
   - **Suffix Matching:** Matches any key ending with `accountnumber`, `walletnumber`, `bankaccount`, `cardnumber`, `phonenumber`, `mobilenumber`, `walletaddress`, `cryptowallet`, `recipientwallet`, or `recipientaccount`.
   - **Non-Sensitive Field Guard:** Explicitly prevents false positives on operational metadata: `amount`, `amount_minor`, `amount_bdt`, `fee_minor`, `payment_method`, `method`, `channel`, `provider`, `transaction_type`, `payment_reference`, `reference`, `ref`, `order_code`, `payout_code`, `currency`, `status`, `financial_status`, `account_type`, `wallet_type`, `account_status`, `summary`, `note`, `date`, `count`. (Note: specifically avoided matching `"account"` when checking `"count"` suffixes).
2. **Integrated Masking:**
   - In `sanitize_audit_data()`, calls `is_financial_account_key(norm_k)`.
   - When matched, masks string/integer values using `mask_payment_account(v)` (e.g. `01712345678` -> `***5678`, `12345678901234` -> `***1234`).
   - Recursively sanitizes nested dictionaries, lists, and serialized JSON strings.
3. Synchronized `app/common/pii_sanitizer.py` -> `functions/app/common/pii_sanitizer.py`.

### 3.3 New Dedicated Unit Tests Added (`tests/test_pii_sanitizer.py`)
Added 3 comprehensive unit test suites covering:
- `test_financial_account_variants_masking`: Verifies `bank_account_number`, `bankAccountNumber`, `BankAccountNumber`, `default_wallet_number`, `defaultWalletNumber`, `bkash_account`, `bkashAccount`, `Bkash_Account`, `nagad_account`, `rocket_account`, `upay_account`, and nested structures.
- `test_safe_financial_metadata_preservation`: Verifies that `amount_minor`, `amount_bdt`, `fee_minor`, `reward_amount_minor`, `payment_method`, `method`, `channel`, `provider`, `transaction_type`, `payment_reference`, `reference`, `ref`, `order_code`, `payout_code`, `currency`, `status`, `financial_status`, `account_type`, and `wallet_type` remain completely intact.
- `test_audit_service_persistence_sanitization`: Verifies end-to-end PII sanitization via `AuditService.log()` through low-level `AuditDAO` mock storage.
- **Result:** **12 of 12 tests passed in `test_pii_sanitizer.py`**.

---

## 4. Finding 3: Firestore Index Preparation for Milestone 2.4

### 4.1 Index Definitions
In preparation for Milestone 2.4 (Audit REST APIs and Admin UI querying), composite index declarations were added to `firestore.indexes.json`:

```json
    {
      "collectionGroup": "audit_logs",
      "queryScope": "COLLECTION",
      "fields": [
        { "fieldPath": "category", "order": "ASCENDING" },
        { "fieldPath": "created_at", "order": "DESCENDING" }
      ]
    },
    {
      "collectionGroup": "audit_logs",
      "queryScope": "COLLECTION",
      "fields": [
        { "fieldPath": "actor_telegram_id", "order": "ASCENDING" },
        { "fieldPath": "created_at", "order": "DESCENDING" }
      ]
    },
    {
      "collectionGroup": "audit_logs",
      "queryScope": "COLLECTION",
      "fields": [
        { "fieldPath": "actor_id", "order": "ASCENDING" },
        { "fieldPath": "created_at", "order": "DESCENDING" }
      ]
    }
```

### 4.2 Duplicate & Syntax Validation
- Checked existing declarations: no duplicate or conflicting indexes existed.
- Validated JSON syntax via `json.load()`: **Valid JSON**.
- **Safety Boundary Enforced:** Production Firestore indexes were **NOT** deployed or modified. Declarations are purely stored in `firestore.indexes.json` for future deployment in Milestone 2.4.

---

## 5. Financial Audit Failure Handling Assessment

As documented in the audit report, PlayOrderBot's financial operations follow a **best-effort post-transaction logging model**:

1. **Actions Operating on Best-Effort Audit Logging:**
   - Order Approval (`ORDER_APPROVE`): Follows `atomic_credit_order()`.
   - Order Rejection (`ORDER_REJECT`): Follows `update_order()`.
   - Withdrawal Approval (`WITHDRAWAL_APPROVE`): Follows `update_payout()`.
   - Withdrawal Rejection (`WITHDRAWAL_REJECT`): Follows `atomic_reject_payout()`.
   - Withdrawal Settlement (`WITHDRAWAL_PAID`): Follows `atomic_settle_payout()`.
2. **Failure Detection & Handling:**
   - In `AuditService.log()`, lines 147-160 catch database exceptions with `except Exception as exc: logger.warning("AuditDAO append_log fallback: %s", exc)`.
   - The exception is suppressed from rolling back the already-committed financial transaction.
   - Financial balances, ledger entries, and order/withdrawal states remain strictly consistent.
3. **Observability & Recovery:**
   - Audit failures are observable in structured server warning logs (`PlayOrderBot.Services.Audit`).
   - If an audit record fails to write, the authoritative ledger transaction (`ledger_transactions` collection) retains the immutable double-entry record, allowing financial reconciliation to reconstruct the event.
4. **Future Recommended Improvement (Phase 3/4):**
   - Implementation of a **Transactional Outbox Pattern**: Writing an `audit_outbox` document within the same Firestore batch/transaction as the financial operation, processed asynchronously by an idempotent background worker. This avoids coupling external audit logging to transaction timeouts while guaranteeing at-least-once delivery.

---

## 6. Files Changed in this Remediation

| File Path | Nature of Changes | Parity Status |
| :--- | :--- | :---: |
| `app/services/audit_service.py` | Corrected canonical identity (`numeric_tid` as `Optional[int]`, not coerced to 0) | Mirrored (100% SHA-256) |
| `functions/app/services/audit_service.py` | Mirrored equivalent of `app/services/audit_service.py` | Mirrored (100% SHA-256) |
| `app/common/pii_sanitizer.py` | Added `is_financial_account_key` classifier, expanded `FINANCIAL_ACCOUNT_KEYS` | Mirrored (100% SHA-256) |
| `functions/app/common/pii_sanitizer.py` | Mirrored equivalent of `app/common/pii_sanitizer.py` | Mirrored (100% SHA-256) |
| `firestore.indexes.json` | Added 3 composite index definitions for `audit_logs` collection | Main repo configuration |
| `tests/test_pii_sanitizer.py` | Added 3 test suites for payment account variants, safe metadata, and DAO persistence | Tests |

---

## 7. Regression Test Results

All regression and unit test suites were executed against `.venv\Scripts\python.exe`:

| Test Suite | Command | Tests Run | Result | Exit Code |
| :--- | :--- | :---: | :---: | :---: |
| Canonical Identity | `python -m unittest tests/test_canonical_identity.py` | 5 | **5 passed in 0.009s** | 0 |
| PII Sanitizer Suite | `python -m unittest tests/test_pii_sanitizer.py` | 12 | **12 passed in 2.145s** | 0 |
| Audit Service & DAO | `python -m unittest tests/test_audit_service.py tests/test_audit_dao.py` | 10 | **10 passed in 0.006s** | 0 |
| Admin Auth & Password | `python -m unittest tests/test_admin_second_layer_password.py tests/test_session_security.py tests/test_unified_admin_auth.py` | 67 | **67 passed in 6.543s** | 0 |
| Milestone 2.2 Ledger | `python -m unittest tests/test_double_entry_ledger.py tests/test_reconciliation_service.py` | 15 | **15 passed in 0.003s** | 0 |
| DAO Foundation | `python -m unittest tests/test_daos.py` | 18 | **18 passed in 0.011s** | 0 |
| Mirror Parity Test | `python -m unittest tests/test_mirror_parity.py` | 1 | **1 passed in 0.085s** | 0 |
| Full Repository Suite | `python -m unittest discover -s tests -p "test_*.py"` | 727 | **727 passed, 0 failures, 0 errors, 2 skipped** | 0 |
| Frontend Build | `npm --prefix web run build` | 1,621 modules | **Built in 12.17s, 0 errors** | 0 |

*Note: 2 tests skipped in `test_emulator_integration.py` and `test_emulator_firestore_repo.py` due to offline local Firestore emulator, which is standard in development.*

---

## 8. Mirror Parity Confirmation

- Command: `.venv\Scripts\python.exe scripts/sync_functions_mirror.py --check`
- Output:
  ```
  [*] Verifying parity between C:\Users\UseR\PlayOrderBot\app and C:\Users\UseR\PlayOrderBot\functions\app ...
  [OK] 100% SHA-256 byte-for-byte mirror parity verified (41 files in app/ + config.py).
  ```

---

## 9. Final Git Status

Working tree status verified at completion of remediation:
- Branch: `main`
- No unintended modified files.
- Preserved user files (`user_handlers.py`, `messages.py`, `WithdrawalsPage.jsx`, `client.js`) remain untouched.
- No git commits, pushes, or resets performed.

---

## 10. Production Safety Confirmation

- **Main Repository Isolation:** All remediation executed strictly in `C:\Users\UseR\PlayOrderBot`.
- **Client Bot Segregation:** `C:\Users\UseR\Sheikh-Ibrahim-PlayOrderBot-Client` was never accessed.
- **Database Safety:** Zero production Firestore database mutations.
- **Index Deployment:** Zero production Firestore index deployments.
- **Hosting & Deployments:** Zero deployments to Render; zero environment variable mutations.
- **Milestone Discipline:** Milestone 2.4 was not started.

---

## 11. Final Verdict

**PASS — ALL REQUIRED REMEDIATION COMPLETE**

All three findings from the Milestone 2.3 Independent Audit Report have been resolved and verified with 100% test passing across all 727 tests in the repository and 100% mirror parity. The repository is fully ready for Milestone 2.4.
