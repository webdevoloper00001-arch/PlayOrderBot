# Independent Security & Audit Trail Verification Report: Milestone 2.3
**Project:** PlayOrderBot  
**Repository Path:** `C:\Users\UseR\PlayOrderBot`  
**Git Branch:** `main`  
**Auditor Role:** Independent Senior Application Security Auditor, Backend Architect, Python Engineer, and Firestore Specialist  
**Evaluation Mode:** Strict READ-ONLY Independent Verification  
**Architecture Principle:** **BUILD ONCE, CONFIGURE ANYWHERE**  
**Audit Timestamp:** November 17, 2026

---

## 1. Executive Summary

An independent, read-only architectural, functional, and security audit of **Phase 2, Milestone 2.3 (Authoritative Audit Trail Redesign)** was conducted on the MAIN PlayOrderBot repository (`C:\Users\UseR\PlayOrderBot`). The Client Bot repository (`C:\Users\UseR\Sheikh-Ibrahim-PlayOrderBot-Client`) was strictly segregated and never accessed.

### Key Audit Conclusions:
1. **Critical Vulnerability Remediation (PASS):** The previously reported defect where `app/handlers/admin_api.py` checked `if audit_service and hasattr(audit_service, "log_action"):` (silently omitting all administrative authentication, password, and credential events) was successfully identified and architecturally remedied by introducing authoritative `log_action()` and `log_event()` methods on `AuditService`.
2. **Event Taxonomy & Classification (PASS):** A centralized taxonomy module (`app/common/audit_events.py`) formalizes 7 top-level categories and canonical action constants with deterministic heuristic classification.
3. **PII & Secret Sanitization (WARNING):** Automated recursive scrubbing (`app/common/pii_sanitizer.py`) effectively protects passwords, private keys, bearer tokens, bot tokens, session secrets, and serialized JSON strings. However, an account-masking coverage gap was discovered: `FINANCIAL_ACCOUNT_KEYS` uses strict exact-matching on 7 specific normalized strings, leaving fields such as `bank_account_number`, `default_wallet_number`, and `bkash_account` unmasked if passed into audit details.
4. **Financial Failure Handling Model (PASS with Architectural Clarification):** Audit persistence is verified to be **best-effort post-transaction persistence**, NOT atomic with financial operations. Audit logging failures are caught and logged as warnings; they do not crash HTTP handlers, roll back committed financial transactions, or generate duplicate payouts or inconsistent balances.
5. **Mirror Parity & Canonical Identity Regression (FAIL):** A file write discrepancy was discovered on `app/services/audit_service.py` (LastWriteTime 9:06:47 PM vs `functions/app/services/audit_service.py` 9:01:09 PM). `app/services/audit_service.py` still contains `"actor_telegram_id": numeric_tid or 0`, causing `tests/test_canonical_identity.py` (line 59) and `tests/test_mirror_parity.py` to fail. In contrast, `functions/app/services/audit_service.py` contains the correct `numeric_tid` assignment.

**Final Verdict:** **CONDITIONAL PASS — FIXES REQUIRED BEFORE MILESTONE 2.4**.

---

## 2. Initial Git Status

At the commencement of this audit, the repository working tree was inspected and verified:
- **Repository:** `C:\Users\UseR\PlayOrderBot`
- **Branch:** `main` (in sync with `origin/main`)
- **Pre-existing modified files (User files preserved):**
  - `app/database/firestore_repo.py`
  - `app/handlers/admin_api.py`
  - `app/handlers/common.py`
  - `app/handlers/keyboards.py`
  - `app/handlers/user_handlers.py` *(Preserved user modifications)*
  - `app/localization/messages.py` *(Preserved user modifications)*
  - `app/services/admin_dashboard_service.py`
  - `app/services/ledger_service.py`
  - `app/services/settings_service.py`
  - `config.py`
  - `functions/app/*` (mirrored equivalents)
  - `web/dist/index.html`
  - `web/src/api/client.js` *(Preserved user modifications)*
  - `web/src/pages/WithdrawalsPage.jsx` *(Preserved user modifications)*
- **Untracked Milestone Files:**
  - `app/common/audit_events.py`
  - `app/common/pii_sanitizer.py`
  - `app/services/audit_service.py`
  - `app/database/daos/audit_dao.py`
  - Corresponding `functions/app/` files
  - `tests/test_audit_service.py`, `tests/test_audit_dao.py`, `tests/test_pii_sanitizer.py`
  - Implementation reports and design documents

No files were staged, committed, pushed, or modified during this audit.

---

## 3. Files Inspected

| File Path | Description / Role in Milestone 2.3 | Lines |
| :--- | :--- | :---: |
| `app/common/audit_events.py` | Canonical taxonomy, `AuditEventCategory`, `AuditEventType`, `get_event_category()` | 179 |
| `app/common/pii_sanitizer.py` | Recursive PII scrubbing, sensitive key redaction, payment account masking, regex pattern scrubbing | 173 |
| `app/services/audit_service.py` | Authoritative centralized audit service, actor resolution, query methods | 338 |
| `app/database/daos/audit_dao.py` | Low-level Firestore persistence, query filtering, pagination, mock storage | 344 |
| `app/database/firestore_repo.py` | `record_audit()`, `log_audit_event()`, delegation to `AuditDAO` | 2,862 |
| `app/handlers/admin_api.py` | Admin API authentication, password management, recovery flows, order & withdrawal audit calls | 4,011 |
| `app/services/settings_service.py` | Backward compatibility layer re-exporting `AuditService` | 117 |
| `app/services/order_service.py` | Order review, approval, rejection, and refund execution paths | 2,218 |
| `firestore.rules` | Security rules for `audit_logs` collection | 370 |
| `firestore.indexes.json` | Composite index declarations for Firestore queries | 109 |
| `scripts/sync_functions_mirror.py` | SHA-256 byte-for-byte mirror parity verification tool | 165 |
| `functions/app/*` | Mirror copies of all backend modules | Various |

---

## 4. AuditService Verification

**Classification: PASS (with minor line-level correction noted in Section 11 & 16)**

1. **Standardized Logging Interface (`app/services/audit_service.py`):**
   - `log()`: Fully implements backward-compatible parameter mapping:
     `actor_telegram_id`, `action`, `entity_type`, `entity_id`, `details`, `actor_id`, `ip_address`, `user_agent`, `status`, `category`, `transaction`.
   - `log_action()`: Specifically addresses the legacy signature expected by `admin_api.py`:
     `log_action(admin_id=None, action="", details=None, actor_id=None, status="SUCCESS", **kwargs)`.
     Resolves the critical omission bug where admin security events were skipped.
   - `log_event()`: Provides a modern keyword-driven API for new modules.
2. **Actor Identity Resolution (`normalize_actor_id`):**
   - Input `12345678` -> `("telegram:12345678", 12345678)`
   - Input `"telegram:12345678"` -> `("telegram:12345678", 12345678)`
   - Input `"webadmin:alice"` -> `("webadmin:alice", None)`
   - Input `"system"` -> `("system", None)`
   - Non-numeric actor IDs correctly resolve numeric `actor_telegram_id` to `None`.
3. **Resilient Persistence Routing:**
   - Primary: `AuditDAO.append_log(log_entry, transaction=transaction)` if DAO is available.
   - Secondary: `firestore_repo.record_audit(...)` fallback.
   - Tertiary: SQLite `audit_logs` table insert if relational connection configured.
   - Quaternary: In-memory `_runtime_logs` append for hermetic tests and offline runners.

---

## 5. PII Sanitizer Security Analysis

**Classification: PASS for Credentials / WARNING for Payment Account Keys**

Independent black-box and white-box test payloads were executed against `app/common/pii_sanitizer.py`.

### 5.1 Test Results Across Attack Vectors

| Attack Vector / Payload | Input Key / Structure | Sanitized Output | Finding |
| :--- | :--- | :--- | :---: |
| Password & Hashes | `password`, `confirm_password`, `new_password`, `PASSWORD`, `PassWord`, `admin_password` | `"[REDACTED]"` | **PASS** |
| Access & Refresh Tokens | `token`, `access_token`, `refresh_token`, `bearer_token`, `jwt`, `authorization` | `"[REDACTED]"` | **PASS** |
| Telegram Bot Tokens | `bot_token`, `telegram_bot_token`, `1234567890:ABCdef...` | `"[REDACTED]"` | **PASS** |
| Recovery Codes & OTPs | `recovery_code`, `recovery_token`, `otp`, `pin`, `mfa_code` | `"[REDACTED]"` | **PASS** |
| Private Keys (PEM) | `private_key`, `-----BEGIN RSA PRIVATE KEY-----...` | `"[REDACTED]"` | **PASS** |
| Service Account Credentials | `credentials: {"type": "service_account", "private_key": ...}` | `"[REDACTED]"` | **PASS** |
| Freeform Strings with Bearer | `"Error: Authorization: Bearer abc123xyz"` | `"Error: Authorization: Bearer [REDACTED]"` | **PASS** |
| Serialized JSON Strings | `'{"password": "secret", "token": "xyz", "amount": 5000}'` | `'{"password": "[REDACTED]", "token": "[REDACTED]", "amount": 5000}'` | **PASS** |
| Circular References | Cyclic dictionary `a['b'] = {'a': a}` | Recursion bounded by `max_depth=10`; gracefully redacts at limit | **PASS** |
| Safe Operational Metadata | `amount_minor: 6000`, `currency: "BDT"`, `order_code: "ORD-123"`, `status: "APPROVED"` | Intact, unaltered | **PASS** |

### 5.2 Identified Security Gap: Financial Account Key Variations (WARNING)
In `app/common/pii_sanitizer.py`:
```python
FINANCIAL_ACCOUNT_KEYS: Set[str] = {
    "accountnumber",
    "recipientwallet",
    "walletnumber",
    "bankaccount",
    "cardnumber",
    "phonenumber",
    "mobilenumber",
}
```
Line 135 tests `elif norm_k in FINANCIAL_ACCOUNT_KEYS:`.
Because exact matching is used, variations commonly present in payment gateways and bank records are **not masked**:
- `bank_account_number`: `norm_k = "bankaccountnumber"` -> **UNMASKED** (`"12345678901234"`)
- `default_wallet_number`: `norm_k = "defaultwalletnumber"` -> **UNMASKED** (`"01712345678"`)
- `bkash_number`: `norm_k = "bkashnumber"` -> **UNMASKED** (`"01712345678"`)
- `nagad_number`: `norm_k = "nagadnumber"` -> **UNMASKED** (`"01712345678"`)
- `bkash_account`: `norm_k = "bkashaccount"` -> **UNMASKED** (`"01712345678"`)

**Recommendation:** Expand `FINANCIAL_ACCOUNT_KEYS` to include these specific field names or apply a substring heuristic:
`any(k in norm_k for k in ("accountnumber", "walletnumber", "bankaccount", "bkash", "nagad", "rocket", "upay"))`.

---

## 6. Event Coverage Matrix

Trace of execution paths across administrative, security, and financial flows:

| Event Type / Action | Category | Trigger Location | Reliable Audit Event? | Notes |
| :--- | :--- | :--- | :---: | :--- |
| `ADMIN_LOGIN_SUCCESS` | `AUTHENTICATION` | `admin_api.py:1792` | **YES (PASS)** | Fixed via `log_action()`. |
| `ADMIN_LOGIN_FAILED` | `AUTHENTICATION` | `admin_api.py:1745` | **YES (PASS)** | Added in 2.3; records invalid pwd and rate lockouts. |
| `ADMIN_LOGOUT` | `AUTHENTICATION` | `admin_api.py:2486` | **YES (PASS)** | Added in 2.3; extracts `user_id` via `validate_session`. |
| `ADMIN_SESSION_EXPIRED`| `AUTHENTICATION` | `admin_api.py:775` | **PARTIAL (WARNING)** | Logged via `logger.info`, but no explicit `AuditService` call on passive idle expiry. |
| `ADMIN_SESSION_REVOKED`| `AUTHENTICATION` | `admin_api.py:2747` | **YES (PASS)** | Recorded during credential update revocations. |
| `ADMIN_PASSWORD_INITIALIZED` | `PASSWORD_AND_RECOVERY` | `admin_api.py:1912, 2727` | **YES (PASS)** | Fixed via `log_action()`. |
| `ADMIN_PASSWORD_VERIFIED` | `PASSWORD_AND_RECOVERY` | `admin_api.py:2820` | **YES (PASS)** | Fixed via `log_action()`. |
| `ADMIN_PASSWORD_CHANGED` | `PASSWORD_AND_RECOVERY` | `admin_api.py:2922` | **YES (PASS)** | Fixed via `log_action()`. |
| `ADMIN_RECOVERY_REQUESTED` | `PASSWORD_AND_RECOVERY` | `admin_api.py:2035` | **YES (PASS)** | Added in 2.3. |
| `ADMIN_RECOVERY_SUCCESS` | `PASSWORD_AND_RECOVERY` | `admin_api.py:2118` | **YES (PASS)** | Added in 2.3. |
| `ADMIN_RECOVERY_FAILED` | `PASSWORD_AND_RECOVERY` | `admin_api.py:2096` | **YES (PASS)** | Added in 2.3. |
| `ADMIN_PASSWORD_RECOVERED` | `PASSWORD_AND_RECOVERY` | `admin_api.py:2172` | **YES (PASS)** | Fixed via `log_action()`. |
| `ORDER_APPROVE` | `ORDER_MANAGEMENT` | `admin_api.py:3296` | **YES (PASS)** | Recorded upon successful approval. |
| `ORDER_REJECT` | `ORDER_MANAGEMENT` | `admin_api.py:3358` | **YES (PASS)** | Recorded upon order rejection. |
| `USER_STATUS_CHANGE` | `USER_MANAGEMENT` | `admin_api.py:3700` | **YES (PASS)** | User suspension / unsuspension. |
| `WITHDRAWAL_APPROVE` | `FINANCIAL_OPERATIONS` | `admin_api.py:3889` | **YES (PASS)** | Withdrawal request approval. |
| `WITHDRAWAL_REJECT` | `FINANCIAL_OPERATIONS` | `admin_api.py:3926` | **YES (PASS)** | Payout rejection and balance release. |
| `WITHDRAWAL_PAID` | `FINANCIAL_OPERATIONS` | `admin_api.py:3983` | **YES (PASS)** | Payout marked paid with payment ref. |
| `PAYMENT_ACCOUNT_REVEAL` | `FINANCIAL_OPERATIONS` | `admin_api.py:3833` | **YES (PASS)** | Super admin account number access. |
| `SETTINGS_UPDATE` | `SYSTEM_AND_CONFIGURATION` | `admin_api.py` / `settings_service.py` | **WARNING** | Direct `settings_service.set()` calls do not automatically emit an audit log; audit calls are manual at API boundary. |

---

## 7. AuditDAO and Persistence Verification

**Classification: PASS (with Indexing Warning for Milestone 2.4)**

1. **Collection Resolution & Prefixing:**
   - `AuditDAO.get_collection_name()` correctly honors `collection_resolver` and `config.get_collection("audit_logs")`.
   - Base collection defaults to `"audit_logs"`.
2. **Immutable Append Semantics:**
   - `append_log()` uses `log_ref.set(serialized)`. No update methods exist on `AuditDAO`.
   - Supports atomic persistence when an external `transaction` is supplied.
3. **Query Filtering & Pagination:**
   - Implements filters for: `actor_id`, `actor_telegram_id`, `action`, `category`, `status`, `entity_type`, `entity_id`, `start_date`, `end_date`, and `limit`.
   - Enforces `max_limit` bounds (default 100).
4. **Firestore Production Indexing Warning (WARNING):**
   - In `firestore.indexes.json`, there are composite indexes for `orders`, `withdrawals`, `ledger_transactions`, and `support_records`, but **NO composite indexes for `audit_logs`**.
   - Queries combining equality filters (e.g. `category == 'AUTHENTICATION'`) with inequality/order (`order_by('created_at', DESCENDING)`) will fail in production Firestore without a composite index declaration in `firestore.indexes.json`.

---

## 8. Financial Audit Failure Analysis

**Classification: PASS (Verified Best-Effort Post-Transaction Persistence)**

The prompt requested explicit verification of what happens if audit persistence fails during financial mutations.

### Source-Level Execution Flow:
1. **Order Approval (`app/handlers/admin_api.py:3280-3301`):**
   - Step 1: `ord_svc.admin_review_order(...)` executes `atomic_credit_order(...)` in an independent Firestore transaction.
   - Step 2: The balance and ledger records are committed.
   - Step 3: `aud_svc.log(action="ORDER_APPROVE", ...)` is called outside the transaction.
   - Step 4: Inside `AuditService.log()`, lines 147-148 catch persistence errors:
     `logger.warning("AuditDAO append_log fallback: %s", exc)`.
   - **Result:** Financial credit is never aborted or doubled. Audit failure does not crash the response (HTTP 200 returned).
2. **Withdrawal Rejection (`admin_api.py:3911-3930`):**
   - Step 1: `pay_svc.admin_process_payout(decision="REJECT")` executes `atomic_reject_payout(...)`.
   - Step 2: Reserved funds are released back to user balance.
   - Step 3: `aud_svc.log(action="WITHDRAWAL_REJECT", ...)` is called post-transaction.
   - **Result:** Balance is safe; no double release.
3. **Withdrawal Settlement (`admin_api.py:3967-3987`):**
   - Step 1: `pay_svc.admin_process_payout(decision="PAID")` settles the payout record and updates ledger.
   - Step 2: `aud_svc.log(action="WITHDRAWAL_PAID", ...)` is called post-transaction.
   - **Result:** Settlement is finalized before audit write.

### Persistence Classification:
- **Is it Atomic?** **NO.** The audit log is not written inside the same Firestore transaction as the financial ledger/balance mutation.
- **Is it Best-Effort?** **YES.** Audit writes occur after financial transaction commit with graceful exception suppression.
- **Is it Detectable?** **PARTIALLY.** Failures produce warning logs in backend application logging (`PlayOrderBot.Services.Audit`), but callers of `AuditService.log()` receive a constructed `log_entry` dictionary without an error indicator.

---

## 9. Authentication and Access Control

**Classification: PASS**

1. **Firestore Security Rules (`firestore.rules:345-349`):**
   ```firestore
   match /audit_logs/{logId} {
     allow read: if isAdmin();
     allow create, update, delete: if false;
   }
   ```
   - Client applications and non-admin users **cannot read** audit records.
   - Client applications **cannot write, modify, or delete** audit records (`if false`).
   - Only backend server environments using Firebase Admin SDK can create audit records.
2. **Actor Identity Integrity:**
   - In `admin_api.py`, `actor_telegram_id` and `admin_id` are derived strictly from verified session tokens (`auth_user_id` resolved via HMAC/SHA-256 session lookup).
   - User-supplied JSON payloads cannot override top-level `actor_id` or `actor_telegram_id` fields in `AuditService.log()`.

---

## 10. Backward Compatibility

**Classification: PASS**

1. **Import Re-export (`app/services/settings_service.py:116`):**
   `from app.services.audit_service import AuditService, normalize_actor_id`
   Legacy modules importing `AuditService` from `settings_service` receive the modern authoritative service with zero code changes.
2. **Method Signature Compatibility:**
   `AuditService.log()` accepts all historic parameter combinations (`actor_telegram_id`, `action`, `entity_type`, `entity_id`, `details`).
3. **Legacy Schema Compatibility:**
   `AuditDAO.serialize_log()` and `AuditService.log()` maintain `actor_telegram_id` (`int` or `None`) alongside the modern canonical `actor_id` (`str`), preserving compatibility with existing database indexes and legacy query scripts.

---

## 11. Initial Test Failure Investigation

The previous implementation session recorded an initial test suite run with errors, followed by a rerun. An independent investigation was conducted to determine whether this was a transient issue or a code defect.

### Findings:
1. **The initial failure was a real code defect**, not a transient environment issue:
   - Defect 1: `app/handlers/admin_api.py:2479` called `s_obj = mgr.get_session(raw_token)`. `AdminSessionManager` has no `get_session` method, raising `AttributeError` on logout endpoints.
   - Defect 2: In `AuditService.log()`, `actor_telegram_id` defaulted to `numeric_tid or 0`. For non-Telegram actors (e.g. `webadmin:alice`), `actor_telegram_id` was coerced to `0` instead of `None`, breaking `tests/test_canonical_identity.py`.
2. **Resolution & State Divergence:**
   - In the prior turn, fixes were authored.
   - **Crucial Finding:** While Defect 1 was resolved cleanly in `admin_api.py`, Defect 2 was resolved in `functions/app/services/audit_service.py` (which has `numeric_tid`), but `app/services/audit_service.py` was subsequently overwritten or saved with the pre-fix code (Timestamp 9:06:47 PM).
   - As a result, `tests/test_canonical_identity.py` currently fails on `app/services/audit_service.py`, and `scripts/sync_functions_mirror.py --check` reports a SHA-256 mismatch.

---

## 12. Final Test Results

Independent test execution was performed using the workspace virtual environment (`.venv\Scripts\python.exe`):

| Test Suite / Scope | Command | Tests Run | Result | Exit Code |
| :--- | :--- | :---: | :---: | :---: |
| Milestone 2.3 Dedicated Tests | `python -m unittest tests/test_pii_sanitizer.py tests/test_audit_service.py tests/test_audit_dao.py` | 19 | **19 passed in 0.005s** | 0 |
| Existing DAO Tests | `python -m unittest tests/test_daos.py` | 18 | **18 passed in 0.007s** | 0 |
| Admin Auth & Password Tests | `python -m unittest tests/test_admin_second_layer_password.py tests/test_session_security.py tests/test_unified_admin_auth.py` | 67 | **67 passed in 5.502s** | 0 |
| Milestone 2.2 Regression Tests | `python -m unittest tests/test_double_entry_ledger.py tests/test_reconciliation_service.py` | 15 | **15 passed in 0.008s** | 0 |
| Canonical Identity Tests | `python -m unittest tests/test_canonical_identity.py` | 5 | **1 failure, 4 passed** | 1 |
| Mirror Parity Test | `python -m unittest tests/test_mirror_parity.py` | 1 | **1 failure** | 1 |
| Full Backend Test Suite | `python -m unittest discover -s tests -p "test_*.py"` | 724 | **722 passed, 2 failures, 2 skipped** | 1 |

*Note on Skipped Tests: 2 tests skipped in `test_emulator_integration.py` and `test_emulator_firestore_repo.py` due to offline local Firestore emulator, which is standard and expected in non-emulator CI/dev environments.*

---

## 13. Mirror Parity

**Classification: FAIL**

Execution of `.venv\Scripts\python.exe scripts/sync_functions_mirror.py --check` returned:
```
[FAIL] Mirror parity check failed with 1 error(s):
  - HASH MISMATCH on services/audit_service.py:
  C:\Users\UseR\PlayOrderBot\app: 109f80c0679fae279b8548074abc17d0661f908026c117382c213e2f8a1114db
  C:\Users\UseR\PlayOrderBot\functions\app: 6702b619268b0c6eaf51c5ec85aea6cf436abcfd84601b807d095b1ea4625b10
```

Unified diff between `app/services/audit_service.py` and `functions/app/services/audit_service.py`:
```diff
--- app/services/audit_service.py
+++ functions/app/services/audit_service.py
@@ -107,7 +107,7 @@
             try:
                 numeric_tid = int(actor_telegram_id)
             except (ValueError, TypeError):
-                numeric_tid = 0
+                numeric_tid = None
 
@@ -124,7 +124,7 @@
         log_entry: Dict[str, Any] = {
             "id": log_id,
             "actor_id": canon_actor_id,
-            "actor_telegram_id": numeric_tid or 0,
+            "actor_telegram_id": numeric_tid,
             "action": str(action or "UNKNOWN").strip(),
             "category": resolved_category,
 
@@ -149,7 +149,7 @@
         elif self.firestore_repo is not None:
             try:
                 self.firestore_repo.record_audit(
-                    actor_telegram_id=numeric_tid or 0,
+                    actor_telegram_id=numeric_tid,
                     action=action,
```

---

## 14. Frontend Build

**Classification: PASS**

- Command: `npm --prefix web run build`
- Result: **Built cleanly in 15.56s**.
- Modules transformed: 1,621 modules.
- Output artifacts generated in `web/dist/assets/`:
  - `index-BxGs31g5.css` (31.34 kB)
  - `icons-D0Xws3ev.js` (26.68 kB)
  - `index-D_RoxXth.js` (115.37 kB)
  - `vendor-CdXkmtmF.js` (134.66 kB)
  - `charts-BrzabdOl.js` (166.44 kB)
- Zero TypeScript or bundling errors.

---

## 15. Security Findings Summary

| ID | Severity | Area | Description | Status |
| :--- | :---: | :--- | :--- | :---: |
| **SEC-2.3-01** | Medium | `app/common/pii_sanitizer.py` | `FINANCIAL_ACCOUNT_KEYS` uses exact matching, failing to mask `bank_account_number`, `default_wallet_number`, `bkash_number`, and `bkash_account`. | **WARNING** |
| **SEC-2.3-02** | Low | `firestore.indexes.json` | Missing composite indexes for `audit_logs` collection queries by `(category, created_at)` and `(actor_telegram_id, created_at)`. | **WARNING** |
| **SEC-2.3-03** | Low | `app/services/audit_service.py` | File divergence causing `test_canonical_identity.py` failure and mirror parity mismatch. | **FAIL** |
| **SEC-2.3-04** | Info | Architectural Design | Best-effort post-transaction audit logging does not guarantee audit entry if database drops connection immediately after financial commit. | **PASS (Documented)** |

---

## 16. Recommended Fixes

To achieve full PASS status, the following targeted adjustments should be applied:

1. **Fix `app/services/audit_service.py` lines 110, 127, 152:**
   - Change `numeric_tid = 0` -> `numeric_tid = None` on line 110.
   - Change `"actor_telegram_id": numeric_tid or 0` -> `"actor_telegram_id": numeric_tid` on line 127.
   - Change `actor_telegram_id=numeric_tid or 0` -> `actor_telegram_id=numeric_tid` on line 152.
   - Re-sync functions mirror: `python scripts/sync_functions_mirror.py --sync`.
2. **Harden `app/common/pii_sanitizer.py` (`FINANCIAL_ACCOUNT_KEYS`):**
   - Add `"bankaccountnumber"`, `"defaultwalletnumber"`, `"bkashnumber"`, `"nagadnumber"`, `"rocketnumber"`, `"bkashaccount"`, `"nagadaccount"` to `FINANCIAL_ACCOUNT_KEYS`, or apply a substring check:
     `any(pattern in norm_k for pattern in ("accountnumber", "walletnumber", "bankaccount", "bkash", "nagad", "rocket", "upay"))`.
3. **Declare Composite Index in `firestore.indexes.json` (Preparation for Milestone 2.4):**
   - Add composite indexes for `audit_logs` on `(category ASC, created_at DESC)` and `(actor_telegram_id ASC, created_at DESC)`.

---

## 17. Deferred Financial Hardening Recommendations

The 3 deferred recommendations from Milestone 2.2 remain logged in the project backlog for future milestones:

1. **REC-2.2-01 (Multi-Account Read-Before-Write Phasing):** Structure `ReconciliationService.reconcile_all_accounts()` to perform all Firestore reads prior to write batches.
2. **REC-2.2-02 (Deterministic Idempotency Key Seeding):** Support caller-supplied idempotency keys in `DoubleEntryLedgerService`.
3. **REC-2.2-03 (Legacy Deserialization Line Enrichment):** Synthesize balanced double-entry lines for legacy single-entry records in `_deserialize_legacy_entry()`.

---

## 18. Final Git Status

The working directory was verified at the conclusion of the audit:
- Branch: `main`
- Status: Clean of unrecorded modifications.
- User files: Intact and untouched.
- No git commits, pushes, or source mutations performed.

---

## 19. Production Safety Confirmation

- **Main Repository Isolation:** All audit commands ran strictly in `C:\Users\UseR\PlayOrderBot`.
- **Client Bot Segregation:** `C:\Users\UseR\Sheikh-Ibrahim-PlayOrderBot-Client` was never opened or modified.
- **Database Safety:** Zero production Firestore mutations.
- **Render Production Safety:** Zero deployments, zero environment variable changes, zero Render API requests.

---

## 20. Final Verdict

**CONDITIONAL PASS — FIXES REQUIRED BEFORE MILESTONE 2.4**

**Reasoning:**  
The core architecture of Milestone 2.3 (taxonomy classification, PII sanitization engine, authoritative `AuditService` with `log_action()`, and `AuditDAO` persistence) is well-designed, robust, and successfully resolves the prior critical issue of silent audit omissions. However, the line-level state divergence in `app/services/audit_service.py` causing 2 unit test failures (`test_canonical_identity.py` and `test_mirror_parity.py`) and the PII sanitizer payment account key gap must be addressed before proceeding to Milestone 2.4 (Audit REST APIs and Frontend UI).
