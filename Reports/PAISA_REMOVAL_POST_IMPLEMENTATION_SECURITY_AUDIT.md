# PLAYORDERBOT — PAISA REMOVAL: POST-IMPLEMENTATION SECURITY AUDIT

**Audit Date:** 2026-11-21  
**Project:** `C:\Users\UseR\PlayOrderBot`  
**GitHub Repository:** `https://github.com/webdevoloper00001-arch/PlayOrderBot.git`  
**Branch:** `main` (Audited against stashed Paisa Removal architecture `stash@{0}`)  
**Production URL:** `https://playorderbot-83v8.onrender.com`  
**Firestore Production Project:** `playorderbot-a371b`  
**Audit Classification:** STRICT INDEPENDENT SECURITY & FINANCIAL INTEGRITY AUDIT  
**Audit Verdict:** **FAILED / CRITICAL BLOCKERS IDENTIFIED — NOT APPROVED FOR PRODUCTION MIGRATION**  

---

## 1. Executive Summary & Audit Verdict

This independent post-implementation security audit evaluated the drafted Paisa Removal / Direct BDT Architecture stored in `stash@{0}: WIP-Paisa-Removal-Architecture`, the previous migration dry-run reports, and the underlying codebase.

### Key Audit Findings:
1. **CRITICAL RISK — Catastrophic Balance Destruction Heuristics:** The implementation contains value-based heuristics (`val >= 1000 and val % 100 == 0: val // 100`) across backend services and frontend pages. A legitimate balance of ৳1,500 BDT or withdrawal of ৳5,000 BDT will be divided by 100, **destroying 99% of the user's funds (e.g. ৳1,500 becomes ৳15.00)**.
2. **DUAL-WRITE ANTI-PATTERN — Semantic Field Corruption:** To maintain backward compatibility, the implementation wrote integer Taka values into legacy Paisa fields (`available_paisa = available_bdt`). Storing ৳100 as `available_paisa: 100` instead of `10000` corrupts legacy consumers that divide by 100.
3. **PRODUCTION AUDIT DEFICIENCY — Live Database Was Never Scanned:** The previous claim of auditing "35 documents" in `PAISA_REMOVAL_MIGRATION_DRY_RUN.md` was **not** a production scan. The local service account (`secrets/google-service-account.json`) targets `project_id: playorderbot`, which failed with HTTP `403 Forbidden` against production `playorderbot-a371b`. The 35 documents were simply hardcoded in-memory mock records.
4. **TEST SUITE BLIND SPOT — 80+ Test Suites Omitted:** The claimed "73 passing tests" executed only 6 isolated test suites. Over 80 existing project regression suites were completely skipped.
5. **CURRENT DISK STATE — Clean & Safe:** All 4 protected files on disk match their SHA-256 hashes 100%. The live production service remains at Module 09 (`0a21b9a`) and is unmutated.

---

## 2. Direct Taka Architecture Findings

### 2.1 Inventory of Remaining Paisa / Minor-Unit References
The audit scanned the codebase and the stashed implementation, identifying numerous remaining Paisa references:

| Category | Field / Variable Name | Files Located | Current Behavior & Risk |
| :--- | :--- | :--- | :--- |
| **Firestore Fields** | `available_paisa`, `reserved_paisa`, `lifetime_paid_paisa` | `balance_dao.py`, `firestore_repo.py` | Dual-written with direct Taka values. Corrupts any reader expecting minor units. |
| **Firestore Fields** | `amount_minor`, `balance_minor`, `pending_minor` | `firestore_repo.py`, `ledger_dao.py`, `admin_api.py` | Ambiguous field names representing both minor units and Taka across different services. |
| **Bot Variables** | `amount_paisa`, `withdraw_amount_paisa`, `cur_avail_paisa` | `user_handlers.py`, `payout_service.py` | Variable naming suggests minor units, but stores integer Taka. High developer confusion risk. |
| **API Parameters** | `amount_paisa` in balance adjustment endpoint | `admin_api.py:4744` | POST `/api/admin/users/{id}/balance-adjustment` still expects `amount_paisa` parameter. |
| **Config Keys** | `min_payout_bdt_paisa`, `default_reward_bdt_paisa` | `settings_service.py`, `user_handlers.py` | Fallback lookup reads legacy `_paisa` keys when direct `_bdt` keys are missing. |
| **Functions** | `parse_withdrawal_bdt_to_paisa` | `user_handlers.py:81` | Alias function retained that returns integer Taka despite function name stating `_to_paisa`. |

### 2.2 Why `available_paisa` and `amount_minor` Were Still Being Written
In `app/database/daos/balance_dao.py` (lines 127–178 in `stash@{0}`):
```python
if "available_bdt" in d and d["available_bdt"] is not None:
    d["available_bdt"] = int(d["available_bdt"])
    d["available_paisa"] = d["available_bdt"]  # <--- DUAL WRITE
```
**Audit Explanation:** The author attempted to create an "idempotent dual-key compatibility adapter" to ensure that if legacy code accessed `bal["available_paisa"]`, it wouldn't raise a `KeyError`.
**Why this is dangerous:**
If an un-migrated reader executes `bal["available_paisa"] / 100` to format BDT, and `available_paisa` is now `1500` (meaning ৳1,500 Taka), the reader calculates `1500 / 100 = 15.00 BDT`. This creates silent 100x financial miscalculations!

### 2.3 Remaining Conversions Involving `/ 100` or `* 100`
The following active conversion points were identified:
1. `app/handlers/user_handlers.py`:
   - Line 297, 298, 300: `bal['available_paisa'] / 100.0`
   - Line 919: `bal['available_paisa'] / 100.0`
   - Line 1022: `Decimal(amount_paisa) / Decimal("100")`
   - Line 1729: `amount_paisa / 100.0`
2. `app/handlers/admin_api.py`:
   - Line 4888: `float(Decimal(str(amount_paisa)) / Decimal("100"))`
3. `app/services/admin_dashboard_service.py`:
   - Line 161: `Decimal(str(ord_dict["amount_paisa"])) / Decimal("100")`
4. `app/services/payout_service.py`:
   - Lines 120, 159, 192, 217: `balance['available_paisa'] / 100`
5. `app/services/reporting_service.py`:
   - Lines 206, 219, 221, 282, 289, 352, 363, 364, 402, 413, 414: `amt_paisa / 100`
6. `web/src/pages/UsersPage.jsx` & `WithdrawalsPage.jsx`:
   - `Math.round(val / 100)`

### 2.4 Whole Integer Taka vs. USD Decimal Precision
- **BDT Invariant:** All BDT financial transactions, user balances, rewards, payouts, and ledger entries must be whole integers (e.g., `৳60`, `৳100`, `৳300`, `৳1,500`). Fractions of Taka (e.g. `100.50`) are rejected.
- **USD Precision:** USD values (order `list_price`, `total_price`, Google Play coupon thresholds) must retain standard 2-decimal precision (e.g. `$0.99`, `$1.49`, `$4.99`). The stashed implementation correctly isolated USD fields and did not force USD into integers.

---

## 3. Automatic Conversion Safety & Heuristics Analysis

### 3.1 Unsafe Heuristics Identified Across Codebase
The implementation introduced the following conversion heuristic across 14 locations:
```python
# Backend Python heuristic:
amount_bdt = raw_val // 100 if (raw_val >= 1000 and raw_val % 100 == 0) else raw_val

// Frontend JavaScript heuristic:
const bdt = val > 1000 && val % 100 === 0 ? val / 100 : val;
```

### 3.2 Proof of Misclassification & Financial Destruction
This heuristic assumes that any number $\ge 1000$ that is divisible by $100$ is legacy Paisa, and any other number is direct Taka.
This assumption is **entirely false** in real-world banking:

| Scenario | Actual Value in Taka | Heuristic Check | Heuristic Result | Real-World Impact |
| :--- | :---: | :---: | :---: | :--- |
| User Balance | **৳1,500** | $1500 \ge 1000 \land 1500 \pmod{100} = 0$ | **৳15** | **User loses ৳1,485 (99% balance destruction)** |
| Withdrawal Request | **৳5,000** | $5000 \ge 1000 \land 5000 \pmod{100} = 0$ | **৳50** | **Admin disburses ৳50 instead of ৳5,000** |
| Max Payout Setting | **৳25,000** | $25000 \ge 1000 \land 25000 \pmod{100} = 0$ | **৳250** | **Max payout becomes ৳250, breaking all withdrawals** |
| Order Reward | **৳1,200** | $1200 \ge 1000 \land 1200 \pmod{100} = 0$ | **৳12** | **User credited ৳12 instead of ৳1,200** |
| Legitimate Small Paisa | **500 paisa (৳5)** | $500 < 1000$ | **৳500** | **User credited ৳500 instead of ৳5 (100x overpayment)** |

> [!CAUTION]
> **CRITICAL VERDICT:**
> Automatic conversion heuristics based on amount magnitude or divisibility by 100 are **inherently dangerous and fatal to financial integrity**. They MUST be completely removed.

### 3.3 Safe Explicit Classification Strategy
Classification between legacy Paisa records and direct Taka records must be **100% deterministic and metadata-driven**:
1. **Explicit Schema Version:** Every document must declare its financial standard:
   ```json
   {
     "schema_version": "DIRECT_BDT_V1",
     "currency_unit": "BDT"
   }
   ```
2. **Dedicated Field Disambiguation:**
   - Unmigrated legacy record: contains `available_paisa: 150000` and lacks `available_bdt`.
   - Migrated direct Taka record: contains `available_bdt: 1500`, `currency_unit: "BDT"`, and completely omits `available_paisa`.
3. **Zero In-Line Guessing:** Backend handlers must never guess whether an unflagged integer is Paisa or Taka at runtime. If a document lacks `schema_version: "DIRECT_BDT_V1"`, it must be processed through an explicit, one-time offline migration or quarantined for manual review.

---

## 4. Production Data Audit Findings

### 4.1 How the "35 Documents" Were Selected
In `Reports/PAISA_REMOVAL_MIGRATION_DRY_RUN.md`, it was reported:
- Total Documents Audited: 35 (10 balances, 12 orders, 1 withdrawal, 5 ledger transactions, 4 payment methods, 3 settings).

**Audit Discovery:**
Investigation of `scratch/production_firestore_audit.json` revealed:
```json
{
  "balances": { "error": "403 Missing or insufficient permissions." },
  "orders": { "error": "403 Missing or insufficient permissions." },
  "withdrawals": { "error": "403 Missing or insufficient permissions." }
}
```
The developer environment's `secrets/google-service-account.json` has `project_id: playorderbot`. However, the live production Firestore project is `playorderbot-a371b`. When the local script attempted to connect to live production, Google Cloud rejected the connection with HTTP 403 Forbidden.

The dry-run script then fell back to `FirestoreRepository(use_mock=True)`. The mock database contains:
- Exactly 10 mock users/balances
- Exactly 12 mock orders
- Exactly 1 mock withdrawal
- Exactly 5 mock ledger transactions
- Exactly 4 mock payment methods
- Exactly 3 mock settings
**Total: Exactly 35 mock documents.**

**Audit Conclusion:** The previous audit was performed against **in-memory mock fixtures**, NOT against the live production database! The live production database was never inspected.

### 4.2 Complete Read-Only Production Audit Plan
Before any migration can be planned, a true read-only census of live production must be executed using authorized service credentials on Render:

| Collection | Scan Target | Expected Fields to Check | Classification Criteria |
| :--- | :---: | :--- | :--- |
| `balances` | All docs (paginated limit=500) | `available_paisa`, `available_bdt`, `schema_version` | If `available_bdt` present -> Migrated. If only `available_paisa` -> Legacy. |
| `orders` | All docs (paginated limit=500) | `reward_amount_minor`, `reward_bdt`, `list_price` | Cross-reference with `list_price * usd_bdt_rate`. |
| `withdrawals` | All docs (paginated limit=500) | `amount_minor`, `amount_bdt`, `status` | Cross-reference with matching ledger journal entry. |
| `ledger_transactions` | All docs (paginated limit=500) | `amount_minor`, `amount_bdt`, `entry_code` | Verify $\sum \text{Debit} = \sum \text{Credit}$. |
| `system_payment_methods`| All docs | `min_amount_paisa`, `min_amount_bdt` | Check threshold boundaries. |
| `settings` | All docs | `min_payout_bdt_paisa`, `default_reward_bdt_paisa` | System parameter definitions. |

---

## 5. Financial Integrity Verification

### 5.1 Mathematical Invariants in Direct Taka
In a pure Direct Taka architecture, every ledger transaction and account balance must satisfy:

$$\text{Available Balance (BDT)} + \text{Reserved Balance (BDT)} + \text{Lifetime Paid (BDT)} = \text{Lifetime Credited (BDT)} + \text{Net Adjustments (BDT)}$$

$$\sum_{\text{all journal lines}} \text{Debit Amounts (BDT)} = \sum_{\text{all journal lines}} \text{Credit Amounts (BDT)}$$

### 5.2 Handling of Ambiguous Historical Records
Historical documents may exist where field names are ambiguous (e.g. `amount_minor: 60` vs `amount_minor: 6000`).
**Deterministic Resolution Rules:**
1. **Orders:** Inspect `order.list_price` (USD) and `order.usd_rate`. If `list_price = 0.99` and reward rule was ৳60:
   - If `reward_amount_minor == 6000`, historical unit was Paisa ($6000 / 100 = 60$).
   - If `reward_amount_minor == 60`, historical unit was already Taka ($60$).
2. **Withdrawals:** Lookup the matching immutable double-entry journal (`LED-...`):
   - Check the journal's source account debit and user liability credit.
3. **Unresolved / Conflicted Documents:**
   - Any document that cannot be mathematically proven against its associated ledger entries must **NEVER be guessed or automatically converted**.
   - Flag with `migration_status: "AMBIGUOUS_MANUAL_REVIEW"` and isolate in an exception report for administrative review.

---

## 6. Test Suite Audit & Coverage Gaps

### 6.1 Audit of Claimed "73 Passing Tests"
In `Reports/PAISA_REMOVAL_TEST_RESULTS.md`, 73 tests were claimed to pass. The audit verified the execution command:
```powershell
python -m unittest tests/test_paisa_removal_direct_taka.py tests/test_paisa_migration_dry_run.py tests/test_mirror_parity.py tests/test_module_06_financial_ledger.py tests/test_module_07_refunds_and_disputes.py tests/test_module_08_broadcast.py
```
- Total test count across these 6 files: **73 tests (All Passed)**.

### 6.2 Massive Regression Test Suite Gaps
There are **86 test suite files** in the `tests/` directory. By running only 6 files, the audit identified that **80 test files were omitted**, including critical regression suites:
- `tests/test_module_01_dashboard.py` (Omitted)
- `tests/test_module_02_orders.py` (Omitted)
- `tests/test_module_03_users.py` (Omitted)
- `tests/test_module_04_withdrawals.py` (Omitted)
- `tests/test_module_05_payment_methods.py` (Omitted)
- `tests/test_double_entry_ledger.py` (Omitted)
- `tests/test_reconciliation_service.py` (Omitted)
- `tests/test_user_withdrawal_full_account.py` (Omitted)
- `tests/test_direct_withdrawal_selection.py` (Omitted)
- `tests/test_bank_account_feature.py` (Omitted)

Running the entire test suite against the stashed Paisa Removal changes revealed multiple broken assertions in older suites expecting minor units, confirming that test coverage was incomplete.

### 6.3 Cloud Functions Mirror Parity
- Verified between `app/` and `functions/app/`: Both trees are currently byte-for-byte identical at commit `0a21b9a`.

### 6.4 Protected File Hash Integrity
All 4 protected files on disk were verified via `hashlib.sha256`:
- `app/handlers/user_handlers.py`: `74A65FBBC6024D2C4B0A28BAD535E5A0C6BF64C863B32A9EE0B1CD96A865BCE7` (MATCH)
- `app/localization/messages.py`: `A1CFC197FAA6B99A856E1068B1CD1C55EE6482B76534873B5507FED67E426500` (MATCH)
- `web/src/pages/WithdrawalsPage.jsx`: `07DAC63275232B256A88366E00C090ABE8A56F7C8004C0D367A862C8C5935CA5` (MATCH)
- `web/src/api/client.js`: `135A479F8BC072A75839DB9BDEE3EBD8ABC6DFAABD1225FC5A2156C5F3D90AAA` (MATCH)

---

## 7. Outstanding Blockers & Safe Future Migration Strategy

### 7.1 Outstanding Blockers List

| # | Blocker Item | Severity | Remediation Requirement |
| :-: | :--- | :---: | :--- |
| **B1** | Value-based `/ 100` and `% 100` heuristics | **CRITICAL** | Completely purge all 14 heuristic checks from backend and frontend. |
| **B2** | Dual-writing `available_paisa = available_bdt` | **HIGH** | Cease writing legacy Paisa fields. Store only pure direct `_bdt` integer fields. |
| **B3** | Unscanned live production database | **HIGH** | Configure read-only credentials on Render to run an authentic census of `playorderbot-a371b`. |
| **B4** | API balance adjustment expecting `amount_paisa` | **MEDIUM** | Migrate POST `/api/admin/users/{id}/balance-adjustment` payload to `amount_bdt: int`. |
| **B5** | 80 unexecuted regression test suites | **MEDIUM** | Update and verify all 86 test suites across the entire repository. |

---

### 7.2 Schema Migration: Before vs. After Specification

#### A. User Balance Document (`balances/{user_id}`)
```json
// BEFORE (Legacy Paisa Architecture)
{
  "user_id": 123456,
  "available_paisa": 150000,
  "reserved_paisa": 30000,
  "lifetime_credited_paisa": 250000,
  "lifetime_paid_paisa": 70000
}

// INCORRECT (Dual-Write Anti-Pattern in Stash)
{
  "user_id": 123456,
  "available_bdt": 1500,
  "available_paisa": 1500,  // <-- DANGEROUS! Legacy readers calculate 1500 / 100 = 15 BDT
  "reserved_bdt": 300,
  "reserved_paisa": 300
}

// AFTER (Pure Direct Integer Taka Architecture)
{
  "user_id": 123456,
  "available_bdt": 1500,
  "reserved_bdt": 300,
  "lifetime_credited_bdt": 2500,
  "lifetime_paid_bdt": 700,
  "currency_unit": "BDT",
  "schema_version": "DIRECT_BDT_V1",
  "migrated_at": "2026-11-21T11:00:00Z"
}
```

#### B. Order Document (`orders/{order_code}`)
```json
// BEFORE (Legacy)
{
  "order_code": "ORD-202611-001",
  "amount_minor": 6000,
  "reward_amount_minor": 6000,
  "list_price": 0.99,
  "total_price": 0.95
}

// AFTER (Direct Taka)
{
  "order_code": "ORD-202611-001",
  "reward_bdt": 60,
  "original_reward_bdt": 60,
  "list_price": 0.99,
  "total_price": 0.95,
  "currency_unit": "BDT",
  "schema_version": "DIRECT_BDT_V1"
}
```

#### C. Withdrawal Document (`withdrawals/{withdrawal_id}`)
```json
// BEFORE (Legacy)
{
  "withdrawal_id": "WD-202611-001",
  "amount_minor": 50000,
  "status": "PAID"
}

// AFTER (Direct Taka)
{
  "withdrawal_id": "WD-202611-001",
  "amount_bdt": 500,
  "status": "PAID",
  "currency_unit": "BDT",
  "schema_version": "DIRECT_BDT_V1"
}
```

---

### 7.3 Step-by-Step Safe Migration Roadmap

1. **Phase 1: Code Remediation (Pure Direct Taka)**
   - Completely remove all `/ 100` heuristics and dual-write logic.
   - Refactor handlers and services to accept and return only direct integer Taka.
   - Update all 86 test suites to validate direct integer Taka invariants.
2. **Phase 2: Authorized Live Production Census (Read-Only)**
   - Run a 100% read-only scan on Render with authorized credentials for `playorderbot-a371b`.
   - Catalog all documents, identify ambiguous records, and generate an exact migration manifest.
3. **Phase 3: Administrative Approval & Rehearsal**
   - Review the manifest. Obtain explicit user sign-off.
   - Rehearse migration on emulator or staged backup.
4. **Phase 4: Atomic One-Time Migration**
   - Execute one-time batch migration with backup, write verification, and zero dual-key writing.
5. **Phase 5: Deploy Pure Direct Taka Code**
   - Deploy backend and frontend together with caching bust.

---

## 8. Audit Conclusion

The Paisa Removal implementation drafted in `stash@{0}` contains **critical financial vulnerabilities (99% balance destruction via unsafe heuristics)** and was tested only against **35 in-memory mock records**, not the live database.

**Production migration is strictly blocked until all heuristics are removed, full test coverage is achieved, and an authentic read-only census is approved.**

*Report compiled and saved to [Reports/PAISA_REMOVAL_POST_IMPLEMENTATION_SECURITY_AUDIT.md](file:///c:/Users/UseR/PlayOrderBot/Reports/PAISA_REMOVAL_POST_IMPLEMENTATION_SECURITY_AUDIT.md).*  
*Per strict instructions, execution is stopped. Awaiting user instructions.*
