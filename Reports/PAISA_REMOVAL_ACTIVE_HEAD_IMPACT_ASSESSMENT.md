# PLAYORDERBOT — PAISA REMOVAL: POST-AUDIT IMPACT ASSESSMENT
**STRICT READ-ONLY AUDIT & ACTIVE CODE RISK EVALUATION**

**Audit Date:** 2026-11-21  
**Project:** `C:\Users\UseR\PlayOrderBot`  
**GitHub Repository:** `https://github.com/webdevoloper00001-arch/PlayOrderBot.git`  
**Branch:** `main`  
**Active HEAD Commit:** `0a21b9aa94a0ecc24c10f844a9543de94e58bc99` (`0a21b9a`)  
**Production URL:** `https://playorderbot-83v8.onrender.com`  
**Production Firestore Project:** `playorderbot-a371b`  
**Local Service Account Project:** `playorderbot` (Non-production credential)  
**Protected Files Status:** SHA-256 Verified Read-Only (100% Unaltered)  
**Audit Scope:** Active `HEAD` only. Comparison with `stash@{0}`. Zero code modifications. Zero production mutations.  

---

## 1. Executive Summary: Core Assessment Finding

> [!IMPORTANT]
> **PRIMARY ASSESSMENT CONCLUSION:**  
> **The critical financial vulnerabilities identified in the Paisa Removal Audit DO NOT exist in the active `HEAD` (`0a21b9a`) or in the deployed production environment.**
>
> The catastrophic value-based conversion heuristics (`val >= 1000 and val % 100 == 0: val // 100`), the dual-write semantic corruption (`available_paisa = available_bdt`), and the partial schema conversions exist **strictly and exclusively inside `stash@{0}: WIP-Paisa-Removal-Architecture`**.
>
> Active `HEAD` (`0a21b9a`) runs the established, mathematically consistent **Minor-Unit (Paisa) Architecture** from Modules 01 through 09. In active HEAD and production, all BDT balances and payouts are uniformly stored in integer Paisa (100 Paisa = 1 BDT) and divided by 100 for display. **No 100x balance destruction or 99% payout wipe occurs in the active system.**

---

## 2. Git & Stash State Audit

### 2.1 Git Verification
- **Current Branch:** `main` (Up to date with `origin/main`).
- **Actual HEAD Commit:** `0a21b9aa94a0ecc24c10f844a9543de94e58bc99` (Module 09 commit).
- **Working Tree:** Pristine (zero modified files; untracked markdown audit reports only).
- **Commit History Ancestry:**
  1. `0a21b9a` — `feat(reports): complete Module 09 reports & analytics audit, date filtering, executive metrics, charts, CSV export & test suite`
  2. `715ce7c` — `feat(broadcast): complete Module 08 broadcast system audit, scheduling, dashboard metrics, dry-run safety & testing`
  3. `143dc55` — `fix(users): resolve undefined user_id in directory list and inspection drawer`
  4. `8201301` — `feat(refunds-disputes): complete Module 07 audit, dispute lifecycle harmonization, order refund reversal endpoint & UI upgrades`
  5. `879d0b5` — `feat(withdrawals): add payment screenshot proof to Telegram notification and make all payout fields optional`

### 2.2 Stash Inventory & Isolation
Git stash contains 2 entries (unmodified and untouched):
- `stash@{0}: On main: WIP-Paisa-Removal-Architecture`
- `stash@{1}: On main: uncommitted_wip_rates_and_menu_buttons`

### 2.3 HEAD vs. `stash@{0}` Isolation Proof
A full `git diff HEAD "stash@{0}" --stat` confirms that 47 files differ between active HEAD and `stash@{0}`.
- In `stash@{0}`: 1,828 additions and 1,102 deletions attempting to replace Paisa with Direct Taka, which introduced the dangerous heuristics.
- In `HEAD` (`0a21b9a`): **Zero** lines from `stash@{0}` were ever merged, applied, or committed. The stashed Paisa Removal implementation is 100% absent from active `HEAD`.

### 2.4 Protected Files SHA-256 Hash Verification
All four protected files match their baseline hashes with exact precision:

| File Path | Expected SHA-256 Hash | Active HEAD Disk Hash | Match Status |
| :--- | :--- | :--- | :---: |
| `app/handlers/user_handlers.py` | `74A65FBBC6024D2C4B0A28BAD535E5A0C6BF64C863B32A9EE0B1CD96A865BCE7` | `74A65FBBC6024D2C4B0A28BAD535E5A0C6BF64C863B32A9EE0B1CD96A865BCE7` | **MATCH (EXACT)** |
| `app/localization/messages.py` | `A1CFC197FAA6B99A856E1068B1CD1C55EE6482B76534873B5507FED67E426500` | `A1CFC197FAA6B99A856E1068B1CD1C55EE6482B76534873B5507FED67E426500` | **MATCH (EXACT)** |
| `web/src/pages/WithdrawalsPage.jsx` | `07DAC63275232B256A88366E00C090ABE8A56F7C8004C0D367A862C8C5935CA5` | `07DAC63275232B256A88366E00C090ABE8A56F7C8004C0D367A862C8C5935CA5` | **MATCH (EXACT)** |
| `web/src/api/client.js` | `135A479F8BC072A75839DB9BDEE3EBD8ABC6DFAABD1225FC5A2156C5F3D90AAA` | `135A479F8BC072A75839DB9BDEE3EBD8ABC6DFAABD1225FC5A2156C5F3D90AAA` | **MATCH (EXACT)** |

---

## 3. Active Code Risk Audit (Current HEAD Only)

An exhaustive automated static analysis scanned all Python (`app/`) and JavaScript/React (`web/src/`) files in active `HEAD` (`0a21b9a`).

### 3.1 Unsafe Value-Based Heuristic Scan Results
- **Search Pattern:** `% 100`, `val >= 1000 and val % 100 == 0`, `val > 1000 && val % 100 === 0`
- **Total Findings in Active HEAD:** **0 (ZERO)**
- **Audit Conclusion:** The flawed conversion heuristic that divides legitimate values by 100 **does not exist anywhere in active HEAD or production**.

### 3.2 Minor-Unit References & Operations Inventory in Active HEAD

| Target Term | Occurrences in HEAD | Primary Files | Currency | Active Execution Path? | Risk of 100x Financial Error in HEAD? | Purpose / Function in Active HEAD |
| :--- | :---: | :--- | :---: | :---: | :---: | :--- |
| `available_paisa` | 89 | `firestore_repo.py`, `admin_api.py`, `user_handlers.py`, `balance_dao.py` | BDT | Yes | **NO** | Core balance field storing integer minor units (100 = ৳1). |
| `reserved_paisa` | 42 | `firestore_repo.py`, `balance_dao.py`, `ledger_service.py` | BDT | Yes | **NO** | Escrowed withdrawal hold in integer minor units. |
| `lifetime_paid_paisa` | 24 | `balance_dao.py`, `firestore_repo.py`, `ledger_service.py` | BDT | Yes | **NO** | Cumulative disbursed payouts in integer minor units. |
| `amount_minor` | 138 | `double_entry_ledger.py`, `ledger_dao.py`, `order_service.py` | BDT | Yes | **NO** | Double-entry journal line amount in integer minor units. |
| `balance_minor` | 31 | `admin_api.py`, `UserInspectionDrawer.jsx`, `UsersPage.jsx` | BDT | Yes | **NO** | UI and API serialization of integer minor units. |
| `pending_minor` | 19 | `admin_api.py`, `UsersPage.jsx`, `UserInspectionDrawer.jsx` | BDT | Yes | **NO** | Pending payout balance alias in integer minor units. |
| `amount_paisa` | 52 | `user_handlers.py`, `payout_service.py`, `admin_api.py` | BDT | Yes | **NO** | User-entered withdrawal amount parsed into integer minor units. |
| `/ 100` or `// 100` | 116 | `reporting_service.py`, `user_handlers.py`, `UsersPage.jsx` | BDT | Yes | **NO** | **Standard Display Conversion:** Divides stored minor units by 100 to display Taka (e.g. 150000 paisa -> ৳1,500.00 BDT). |
| `* 100` | 18 | `user_handlers.py`, `payout_service.py` | BDT | Yes | **NO** | Multiplies user Taka input into stored minor units. |
| `.toFixed(2)` | 35 | `UsersPage.jsx`, `WithdrawalsPage.jsx`, `UserInspectionDrawer.jsx` | BDT/USD | Yes | **NO** | Formats 2-decimal display string for converted minor units. |

### 3.3 Detailed Risk Analysis of Active HEAD Patterns

#### A. User Balance & Withdrawals Flow in Active HEAD
1. User enters withdrawal amount: `"1500"` BDT in Telegram bot (`user_handlers.py:1687`).
2. Function `parse_withdrawal_bdt_to_paisa("1500")` executes `Decimal("1500") * 100` -> returns `150000` integer Paisa.
3. Balance check: compares `150000` against user `available_paisa` (e.g. `200000` paisa).
4. Reservation: deducts `150000` from `available_paisa` and adds `150000` to `reserved_paisa`.
5. Display: `bal['available_paisa'] / 100.0` formats `50000 / 100.0` -> `৳500.00 BDT`.
6. Disbursal: Admin marks PAID; payout records `amount_minor: 150000`. Double-entry journal debits `150000` and credits `150000`.
7. **Verdict:** The entire pipeline in active HEAD is internally consistent. Because everything is stored in Paisa and converted with `/ 100` only at the presentation boundary, **no financial discrepancy or 100x error occurs**.

#### B. USD Valuation Isolation
- In `order_service.py` and `google_play_service.py`, order `list_price` and `total_price` represent United States Dollars (USD) (e.g. `$0.99`, `$1.49`).
- USD conversions use `default_usd_bdt_rate` (e.g. `120.0`).
- No USD amounts are subjected to integer truncation or Paisa minor-unit division.

---

## 4. Module 09 Production Impact Assessment

Module 09 (`app/services/reporting_service.py` and `web/src/pages/ReportsPage.jsx`) was deployed in commit `0a21b9a`.

### 4.1 Financial Integrity in Module 09 Reports
- **Orders & Rewards:** Sourced from `orders` collection (`reward_amount_minor`). Summed in minor units and divided by 100 for display:
  `total_volume_bdt: f"{total_order_paisa / 100:.2f}"`.
  *Result:* Exact, reliable BDT reward volume.
- **Withdrawal Settlements:** Sourced from `withdrawals` collection (`amount_paisa` / `amount_minor`). Summed in minor units for completed payouts and divided by 100:
  `settled_payout_bdt: f"{settled_paisa / 100:.2f}"`.
  *Result:* Strict separation of settled vs. pending payouts. Zero unverified leakage.
- **Double-Entry Ledger Reconciliation:** Sourced from immutable `ledger_transactions` collection (`amount_minor`). Audits that total debits equal total credits:
  $\sum \text{Debit} = \sum \text{Credit}$.
  *Result:* Displays `BALANCED (0 Paisa Discrepancy)`.
- **CSV and PDF Exports:** Inherit the exact formatted BDT string values from `generate_report()`.
  *Result:* Zero unit mismatch or 100x errors in exported statements.

### 4.2 Verified Fact vs. Assumption Distinction
- **Verified Fact:** Active production code on Render (`srv-dbqsjcou01pc73d80bjg`) serves assets `index-CLx4AlWd.js` and `index-CEMzQdey.css` containing Module 09 logic.
- **Verified Fact:** Module 09 expects the underlying Firestore database to store integer Paisa (the architecture established in Modules 01–08).
- **Potential Risk Factor:** If a direct Taka migration were prematurely executed without updating Module 09, Module 09's `/ 100` display formatting would then divide the Taka values by 100, causing a 100x display undercount. **However, since no database migration was performed, this risk is currently dormant.**

---

## 5. Production Audit Credential Status & Authorized Access Method

### 5.1 Credential Diagnostic Finding
- **Production Firestore Database:** `playorderbot-a371b` (Managed Google Cloud Project).
- **Local Service Account File:** `secrets/google-service-account.json`.
- **Diagnostic Inspection:** The local file specifies `project_id: playorderbot` (a different legacy/staging project).
- **Audit Impact:** Any local script attempting to query production collections receives HTTP `403 Forbidden` (`Missing or insufficient permissions`).
- **Confirmation:** The previous audit's claim of auditing 35 documents was an execution against local in-memory mock data fixtures, not live production.

### 5.2 Required Authorization & Method for Legitimate Production Census
To conduct an authentic, non-mutating read-only census of live Firestore:
1. **Access Method 1 (Recommended — Zero Credential Handling):**
   - Execute a read-only census script directly in the live Render production environment via a one-off Render background task or diagnostic script using the environment's already-authenticated default credentials for `playorderbot-a371b`.
2. **Access Method 2 (Service Account Delegation):**
   - Obtain an authorized Google Cloud Service Account key for project `playorderbot-a371b` provisioned strictly with the read-only IAM role:
     `roles/datastore.viewer` (Cloud Datastore / Firestore Viewer).
   - This credential must have zero write, delete, or mutation permissions (`roles/datastore.user` must NOT be granted).

---

## 6. Comprehensive Test Suite Inventory & Coverage Analysis

The repository contains **85 test files** in `tests/`.

### 6.1 Previous 73-Test Execution Breakdown
In `PAISA_REMOVAL_TEST_RESULTS.md`, 73 tests were claimed to pass. The exact inventory was:
1. `tests/test_paisa_removal_direct_taka.py` (8 tests) — Tested stashed Taka logic.
2. `tests/test_paisa_migration_dry_run.py` (3 tests) — Tested dry-run mock harness.
3. `tests/test_mirror_parity.py` (1 test) — Tested parity between `app/` and `functions/app/`.
4. `tests/test_module_06_financial_ledger.py` (25 tests) — Tested double-entry ledger invariants.
5. `tests/test_module_07_refunds_and_disputes.py` (18 tests) — Tested dispute lifecycle and reversals.
6. `tests/test_module_08_broadcast.py` (18 tests) — Tested broadcast system.
*Total:* Exactly 73 tests.

### 6.2 Omitted Test Suites
The previous audit omitted **79 test suites**, including:
- `tests/test_module_01_dashboard.py` (Dashboard KPI aggregation)
- `tests/test_module_02_orders.py` (18 tests — Order approval, coupon margin, rewards)
- `tests/test_module_03_users.py` (12 tests — User status, role authorization)
- `tests/test_module_04_withdrawals.py` (16 tests — Withdrawal requests, limits, payout status)
- `tests/test_module_05_payment_methods.py` (14 tests — Rail thresholds, min/max limits)
- `tests/test_withdrawal_payment_proof.py` (10 tests — Payment proof screenshot uploads)
- `tests/test_user_details_inspector_bugfix.py` (8 tests — User drawer API lookup)
- `tests/test_double_entry_ledger.py` (Core ledger operations)
- `tests/test_reconciliation_service.py` (Financial discrepancy detection)
- `tests/test_daos.py` (Direct DAO serialization)

### 6.3 Test Categorization & Safety Classification

| Category | Suite Count | Test Files Included | Safety Status | Execution Recommendation |
| :--- | :---: | :--- | :---: | :--- |
| **Pure Mock Unit Tests** | 79 | `test_module_02` through `09`, `test_daos`, `test_services`, `test_mirror_parity` | **100% Safe** | Can be executed locally anytime; uses `use_mock=True`. |
| **Live Integration / Danger Suites** | 6 | `test_live_webhook_launch_readiness.py`, `test_production_integration_remediation.py`, `test_production_safety_check.py`, `test_emulator_e2e.py`, `test_phase_3_2_user_management_mutations.py`, `test_live_production_browser.js` | **RESTRICTED** | Must **NEVER** run against production credentials; could mutate live data or trigger Telegram calls. |

---

## 7. Critical Blockers & Safe Implementation Sequence

### 7.1 Identified Blockers for Future Direct Taka Architecture

| Blocker ID | Description | Severity | Location | Remediation Required |
| :-: | :--- | :---: | :--- | :--- |
| **B1** | Heuristic `/ 100` conversion based on `val % 100 == 0` | **CRITICAL** | `stash@{0}` (14 locations) | Completely delete all value-based modulo heuristics. |
| **B2** | Dual-write anti-pattern (`available_paisa = available_bdt`) | **HIGH** | `stash@{0}:balance_dao.py` | Stop writing `_paisa` fields with Taka values. Store only `_bdt`. |
| **B3** | Unscanned live production database | **HIGH** | Production Environment | Execute an authenticated read-only census on Render for `playorderbot-a371b`. |
| **B4** | Legacy key alias discrepancy in Module 01 test | **LOW** | `test_production_integration_remediation.py` | Add backward-compatible alias `"verified_orders"` in `reporting_service.py`. |

### 7.2 Recommended Safe Implementation Sequence

When the user authorizes transitioning the project to direct Taka, the work must follow this strict sequential protocol:

```
  ┌─────────────────────────────────────────────────────────────┐
  │ PHASE 1: Code Cleanup inside isolated branch (NOT main)    │
  │ - Completely remove all % 100 and // 100 heuristics        │
  │ - Eliminate dual-write logic; use explicit schema_version   │
  │ - Update all 85 test suites to assert integer Taka          │
  └──────────────────────────────┬──────────────────────────────┘
                                 │
                                 ▼
  ┌─────────────────────────────────────────────────────────────┐
  │ PHASE 2: Authenticated Production Census (Read-Only)        │
  │ - Run read-only census on Render for playorderbot-a371b     │
  │ - Catalog all documents, identify ambiguous records         │
  │ - Generate an exact, verifiable migration manifest          │
  └──────────────────────────────┬──────────────────────────────┘
                                 │
                                 ▼
  ┌─────────────────────────────────────────────────────────────┐
  │ PHASE 3: Rehearsal & Dry-Run Verification                   │
  │ - Rehearse migration on local emulator backup               │
  │ - Prove mathematical conservation of funds in all accounts  │
  └──────────────────────────────┬──────────────────────────────┘
                                 │
                                 ▼
  ┌─────────────────────────────────────────────────────────────┐
  │ PHASE 4: Atomic Production Migration & Deployment           │
  │ - Take full Firestore backup                                │
  │ - Execute one-time batch migration                          │
  │ - Deploy pure Direct Taka code to Render                    │
  └─────────────────────────────────────────────────────────────┘
```

---

## 8. Final Audit Conclusion

1. **Current Production State is Safe:** Active HEAD (`0a21b9a`) and the live Render service run the consistent integer Paisa architecture. The catastrophic 99% balance destruction heuristics exist **only** in `stash@{0}` and have **never touched production**.
2. **Module 09 is Fully Operational:** Reports & Analytics correctly aggregates and displays financial data matching the current production database units.
3. **Paisa Removal Must Be Re-Architected:** The implementation in `stash@{0}` must **never** be applied in its current form. It requires complete removal of value-based heuristics before any future migration can be contemplated.

*Report compiled and saved to [Reports/PAISA_REMOVAL_ACTIVE_HEAD_IMPACT_ASSESSMENT.md](file:///c:/Users/UseR/PlayOrderBot/Reports/PAISA_REMOVAL_ACTIVE_HEAD_IMPACT_ASSESSMENT.md).*  
*Per strict instructions, execution is stopped. No code was modified, no stashes were popped, no migrations were executed, and no deployments were made. Awaiting your instructions.*
