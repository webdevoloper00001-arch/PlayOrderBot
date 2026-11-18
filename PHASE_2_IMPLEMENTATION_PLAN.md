# PlayOrderBot — Phase 2 Comprehensive Implementation Plan
## Real Financial Ledger & Authoritative Audit Trail

**Philosophy:** Build Once, Configure Anywhere  
**Repository Path:** `C:\Users\UseR\PlayOrderBot`  
**Target Environment:** Cross-Platform (Render Production, Cloud Run, Local Container, Serverless)  
**Author:** Principal System Architect & Quality Assurance Lead (`code-reviewer-agent`)  
**Status:** **AUTHORITATIVE IMPLEMENTATION PLAN (PLANNING ONLY — PENDING USER APPROVAL)**  
**Reference Documents:**
- [FOUNDATION_FINAL_AUDIT_REPORT.md](file:///C:/Users/UseR/PlayOrderBot/FOUNDATION_FINAL_AUDIT_REPORT.md)
- [ARCHITECTURE_REVIEW_REPORT.md](file:///C:/Users/UseR/PlayOrderBot/ARCHITECTURE_REVIEW_REPORT.md)
- [CONFIGURATION_VARIABLE_REGISTRY.md](file:///C:/Users/UseR/PlayOrderBot/CONFIGURATION_VARIABLE_REGISTRY.md)
- [REUSABLE_MODULE_MAP.md](file:///C:/Users/UseR/PlayOrderBot/REUSABLE_MODULE_MAP.md)
- [PHASE_2_TO_4_IMPLEMENTATION_ROADMAP.md](file:///C:/Users/UseR/PlayOrderBot/PHASE_2_TO_4_IMPLEMENTATION_ROADMAP.md)

---

## 1. Executive Summary

### 1.1 Purpose & Strategic Goal
The objective of **Phase 2** is to transform the financial ledger and audit logging systems of PlayOrderBot from partial single-entry tracking and frontend static mock data into a **production-grade, immutable double-entry financial ledger** and an **authoritative, tamper-evident audit trail**.

Governed by the core architectural mandate **"Build Once, Configure Anywhere"**, Phase 2 establishes Layer 2 reusable financial and forensic engines that are completely decoupled from platform-specific identity schemes (e.g. Telegram numeric IDs) and database vendor quirks, while preserving 100% backward compatibility with the existing production Firestore collections and ongoing bot operations.

### 1.2 Phase 2 Scope & Objectives
1. **Eliminate All Mock Data in Financial and Security Views:**
   - Replace static mock arrays in `web/src/pages/LedgerPage.jsx` (`TX-4901..4899`) and `web/src/pages/AuditTrailPage.jsx` (`LOG-771..769`) with live, paginated REST endpoints.
2. **Introduce DAO Layer Separation:**
   - Extract database access, query construction, and document serialization from the monolithic 2,805-line `firestore_repo.py` into dedicated, lightweight Data Access Objects: `LedgerDAO`, `AuditDAO`, and `BalanceDAO`.
3. **Upgrade to True Double-Entry Bookkeeping:**
   - Formalize the Chart of Accounts (Assets, Liabilities, Equity, Revenue, Expense).
   - Ensure every transaction satisfies the mathematical accounting invariant:  
     $$\sum \text{Debits} = \sum \text{Credits}$$
4. **Authoritative, Sanitized Audit Trail:**
   - Implement structured audit events with correlation IDs, actor attribution (`actor_id` & `actor_telegram_id`), target entity tracking, before/after states, and automated PII/credential scrubbing.
   - Fix the silent logging bug in `admin_api.py` where `hasattr(aud_svc, "log_action")` evaluated to `False`.
5. **Implement Mathematical Balance Reconciliation:**
   - Provide `ReconciliationService` to verify that cached balance snapshots in `balances` match the sum of immutable ledger transactions without balance drift.
6. **Zero Breaking Changes:**
   - Ensure existing bot commands (`/start`, `/balance`, `/withdraw`, `/order`), webhook handlers, and background jobs continue functioning seamlessly without data migration or downtime.

---

## 2. Current Architecture Assessment

A thorough inspection of `app/services/ledger_service.py`, `app/services/settings_service.py`, `app/database/firestore_repo.py`, `app/handlers/admin_api.py`, and `web/src/pages/` revealed the following technical baseline:

```mermaid
flowchart TD
    subgraph CurrentState["Current State (Phase 1 Baseline)"]
        UI_L["LedgerPage.jsx\n(Static Mock TX-4901..4899)"]
        UI_A["AuditTrailPage.jsx\n(Static Mock LOG-771..769)"]
        API["admin_api.py\n(Ledger/Audit Endpoints = HTTP 501)"]
        
        REPO["firestore_repo.py (2,805 lines)\nMonolithic ACID Transactions"]
        
        LS["LedgerService\nSingle-entry math,\nFallback SQLite/Memory"]
        AS["AuditService\nWrites to SQLite/Memory,\nDirect firestore_repo.record_audit"]
        
        FS_L["Firestore: ledger_transactions\n(Single-leg user perspective)"]
        FS_B["Firestore: balances\n(Denormalized snapshot)"]
        FS_A["Firestore: audit_logs\n(Plain string details)"]
    end

    UI_L -.->|No Live API| API
    UI_A -.->|No Live API| API
    API --> REPO
    LS --> REPO
    AS --> REPO
    REPO --> FS_L
    REPO --> FS_B
    REPO --> FS_A
```

### 2.1 Existing Strengths
1. **Transaction-Safe ACID Foundations:**
   - `FirestoreRepository` contains robust, battle-tested atomic Firestore transactions using the Google Cloud `@transactional` decorator (`atomic_credit_order`, `atomic_reserve_payout`, `atomic_complete_payout`, `atomic_reject_payout`, and `atomic_refund_order`).
2. **Integer Minor-Unit Financial Precision:**
   - All amounts are strictly expressed in integer paisa (100 paisa = 1 BDT), completely avoiding IEEE-754 floating-point rounding errors.
3. **Deterministic Idempotency Hash Guards:**
   - Firestore transactions use deterministic document keys to prevent double-spending:
     - `TX-CRD-<sha256(order_id_normalized)[:12]>` for orders.
     - `TX-RSV-<sha256(user_id:idempotency_key)[:12]>` for payouts.
4. **Foundation Alignment In Place:**
   - Collection name resolver (`get_collection_name`, `collection()`) and canonical identity interfaces (`actor_id`, `account_id`) have been established and audited.

### 2.2 Vulnerabilities, Architectural Gaps & Discovered Bugs
1. **Monolithic Repository Coupling:**
   - `firestore_repo.py` is over 2,805 lines long. It blends Firestore client setup, document mapping, complex business rules, and UI helpers across 14 collections. Adding paginated queries and filtering directly into `firestore_repo.py` exacerbates maintainability bottlenecks.
2. **Single-Entry Perspective in Ledger:**
   - Current entries in `ledger_transactions` only record the user's perspective (`amount_minor: +6000` or `-30000`). There is no record of the corresponding system debit/credit leg (e.g. Platform Expense vs. User Liability or User Liability vs. Merchant Asset). This prevents double-entry verification and institutional financial auditing.
3. **Critical Silent Audit Logging Bug in `admin_api.py`:**
   - In [app/handlers/admin_api.py](file:///C:/Users/UseR/PlayOrderBot/app/handlers/admin_api.py) (lines 1792, 1912, 2168), admin master password setup, verification, and recovery actions execute:
     ```python
     if audit_service and hasattr(audit_service, "log_action"):
         audit_service.log_action(...)
     ```
   - However, `AuditService` in [app/services/settings_service.py](file:///C:/Users/UseR/PlayOrderBot/app/services/settings_service.py) only defines `def log(...)`, not `log_action(...)`!
   - Because `hasattr(audit_service, "log_action")` evaluates to `False`, **all second-layer password events are silently omitted from the audit trail without error**.
4. **`AuditService.list_logs` Never Queries Firestore:**
   - [app/services/settings_service.py:165](file:///C:/Users/UseR/PlayOrderBot/app/services/settings_service.py#L165) only inspects `self.db` (SQLite) or `self._runtime_logs` in memory. It never reads from the production Firestore `audit_logs` collection!
5. **Missing Admin API Dispatch & Service Resolution:**
   - `admin_api.py` `resolve_admin_services()` does not initialize or pass `LedgerService`.
   - The route paths `/api/admin/ledger` and `/api/admin/audit-logs` are not in `known_route_prefixes` and immediately return `HTTP 501 Not Implemented`.
6. **Frontend Static Mock Data:**
   - `web/src/pages/LedgerPage.jsx` renders hardcoded rows (`TX-4901..4899`).
   - `web/src/pages/AuditTrailPage.jsx` renders hardcoded rows (`LOG-771..769`).
   - `web/src/api/client.js` has no API methods for ledger or audit trail.
7. **Absence of Balance Reconciliation:**
   - There is no automated mechanism to prove that `balances[user_id].available_paisa` matches $\sum \text{Credits} - \sum \text{Debits} - \sum \text{Reserved}$. If a manual edit or database anomaly occurs, drift goes undetected.

---

## 3. DAO Architecture Proposal

To maintain modularity without introducing unnecessary abstraction bloat, Phase 2 proposes a **lightweight Data Access Object (DAO) layer** situated cleanly between Domain Services and Firestore storage.

```mermaid
flowchart TD
    subgraph PresentationLayer["Presentation Layer (Admin Web & Bot)"]
        WEB["Admin Control Center (React)"]
        BOT["Telegram Bot Handlers"]
    end

    subgraph ServiceLayer["Service Layer (Business Rules & Orchestration)"]
        LS["LedgerService\n(Double-Entry Rules)"]
        AS["AuditService\n(PII Sanitization & Forensic Context)"]
        RS["ReconciliationService\n(Mathematical Verification)"]
        OS["OrderService"]
        PS["PayoutService"]
    end

    subgraph DAOLayer["Data Access Object (DAO) Layer (Firestore Query & Serialization)"]
        L_DAO["LedgerDAO\n- append_entry()\n- list_paginated()\n- get_by_code()"]
        A_DAO["AuditDAO\n- append_log()\n- list_paginated()\n- get_by_id()"]
        B_DAO["BalanceDAO\n- get_balance()\n- update_balance_in_txn()\n- list_balances()"]
    end

    subgraph StorageLayer["Authoritative Storage (Firestore)"]
        FS_L[("ledger_transactions")]
        FS_A[("audit_logs")]
        FS_B[("balances")]
    end

    WEB --> LS & AS & RS
    BOT --> OS & PS & LS
    OS & PS --> LS
    LS --> L_DAO & B_DAO
    AS --> A_DAO
    RS --> L_DAO & B_DAO
    L_DAO --> FS_L
    A_DAO --> FS_A
    B_DAO --> FS_B
```

### 3.1 Responsibilities & Separation of Concerns

| Component | Layer | Core Responsibilities | What It Must NEVER Do |
| :--- | :--- | :--- | :--- |
| **`LedgerDAO`** | Layer 1 (DAO) | Document serialization/deserialization for `ledger_transactions`, executing paginated queries with filters (`user_id`, `entry_type`, date range), cursor pagination, and atomic writes inside a Firestore `Transaction`. | Enforce business rules, check order eligibility, or calculate user payouts. |
| **`AuditDAO`** | Layer 1 (DAO) | Document serialization for `audit_logs`, Firestore collection reads/writes, paginated index-backed queries, filtering by actor/action/entity. | Decide whether an action is authorized or sanitize secrets (sanitization belongs in `AuditService`). |
| **`BalanceDAO`** | Layer 1 (DAO) | Reading and updating `balances` documents inside or outside transactions, mapping balance schemas, handling zero-state default dicts. | Compute rewards, validate withdrawal thresholds, or approve payouts. |
| **`LedgerService`**| Layer 2 (Service) | Business rules for double-entry ledger entries, maintaining chart of accounts, generating transaction codes, computing available/reserved balance invariants. | Directly construct Firestore queries or manipulate raw document snapshots. |
| **`AuditService`** | Layer 2 (Service) | PII masking and credential redaction, standardizing audit event schemas, attaching correlation IDs and request context, routing to `AuditDAO`. | Depend on UI presentation or expose unmasked credentials. |
| **`ReconciliationService`** | Layer 2 (Service) | Computing balance proofs, comparing snapshot balances against journal history, detecting discrepancies, formatting audit discrepancy reports. | Silently mutate historical ledger records. |

### 3.2 Collection Resolver Integration
All DAOs accept an optional `collection_resolver` or `firestore_repo` reference. When resolving collections:
```python
col_name = self.repo.get_collection_name("ledger_transactions")
collection_ref = self.client.collection(col_name)
```
This guarantees 100% compatibility with `FIRESTORE_COLLECTION_PREFIX` and multi-tenant environments.

### 3.3 Non-Disruptive Migration Strategy
`FirestoreRepository` will retain its existing public methods (`append_ledger_entry`, `list_user_ledger_entries`, `record_audit`, etc.) by internally delegating to the new DAOs. This ensures that legacy callers and the 670 existing unit tests pass without requiring a risky global refactor.

---

## 4. Ledger Architecture (Double-Entry Bookkeeping)

### 4.1 Fixed Financial Invariants (Non-Configurable)
The following mathematical rules are hardcoded and must never be altered by configuration:
1. **Currency Minor-Unit Precision:** 1 BDT = 100 Paisa. All calculations and storage must strictly use integer minor units (`amount_minor`).
2. **Double-Entry Balance Equation:** For every balanced transaction $T$:
   $$\sum_{i \in \text{legs}} \text{Debit}_i = \sum_{j \in \text{legs}} \text{Credit}_j$$
3. **Atomic Commit:** Debits, credits, balance snapshots, and entity status updates must commit within the same atomic Firestore transaction.
4. **Append-Only Immutability:** Historical ledger entries must never be edited, overwritten, or deleted. Any corrections must be executed as explicit compensating reversal entries (`TX_REVERSAL`).
5. **No Negative Available Balance:** User available balance must satisfy:
   $$\text{available\_paisa} \ge 0$$

### 4.2 Chart of Accounts

PlayOrderBot will utilize a standardized 5-category Chart of Accounts:

```mermaid
classDiagram
    class AccountType {
        <<enumeration>>
        ASSET
        LIABILITY
        EQUITY
        REVENUE
        EXPENSE
    }
    class ChartOfAccounts {
        +Asset_MerchantPool_bKash : ASSET
        +Asset_MerchantPool_Nagad : ASSET
        +Asset_MerchantPool_Bank : ASSET
        +Asset_MerchantPool_Binance : ASSET
        +Asset_Receivables_GooglePlay : ASSET
        +Liability_UserBalance_AccountID : LIABILITY
        +Liability_PendingPayouts_AccountID : LIABILITY
        +Equity_PlatformCapital : EQUITY
        +Revenue_PlatformMargin : REVENUE
        +Expense_OrderRewards : EXPENSE
        +Expense_ReferralBonuses : EXPENSE
        +Expense_AdminDiscretionary : EXPENSE
    }
```

#### Account Normal Balance Rules:
- **Assets & Expenses:** Increased by **Debit (+)**, Decreased by **Credit (-)**.
- **Liabilities, Equity & Revenue:** Increased by **Credit (+)**, Decreased by **Debit (-)**.

### 4.3 Double-Entry Journal Schema

To preserve complete backward compatibility with existing Firestore documents while adding full double-entry capabilities, each document in `ledger_transactions` will include both canonical double-entry legs and legacy single-leg fields:

```json
{
  "entry_code": "TX-CRD-8F92A1B4C3D2",
  "transaction_id": "TXN-20261117-009182",
  "sequence_number": 1042,
  "created_at": "2026-11-17T13:45:00.000000Z",
  "created_by": "telegram:999",
  "entry_type": "ORDER_CREDIT",
  "amount_minor": 6000,
  "currency": "BDT",
  "user_id": 123456789,
  "account_id": "telegram:123456789",
  
  "debit_account": "Expense:OrderRewards",
  "credit_account": "Liability:UserBalance:telegram:123456789",
  
  "legs": [
    {
      "account": "Expense:OrderRewards",
      "direction": "DEBIT",
      "amount_minor": 6000
    },
    {
      "account": "Liability:UserBalance:telegram:123456789",
      "direction": "CREDIT",
      "amount_minor": 6000
    }
  ],
  
  "related_order_id": "ORD-9841",
  "related_payout_id": null,
  "idempotency_key": "credit_GPA.9999-0000-1111-22222",
  "reason": "Google Play order approval: 60.00 BDT reward"
}
```

---

## 5. Audit Trail Architecture (Compliance & Forensics)

### 5.1 Event Classification & Schema

All state-altering actions within the bot and Admin Control Center are categorized into authoritative event domains:

| Category | Event Actions (`action`) | Entity Type | Target Entity |
| :--- | :--- | :--- | :--- |
| **Auth** | `AUTH_LOGIN`, `AUTH_LOGOUT`, `AUTH_FAILED`, `AUTH_SESSION_REFRESH`, `AUTH_LOCKOUT` | `auth` | Session Token / Admin ID |
| **Password** | `PASSWORD_SETUP`, `PASSWORD_VERIFY`, `PASSWORD_CHANGE`, `RECOVERY_CODE_USED` | `admin` | Admin ID |
| **Orders** | `ORDER_SUBMIT`, `ORDER_APPROVE`, `ORDER_REJECT`, `ORDER_REFUND` | `order` | `order_code` |
| **Payouts** | `WITHDRAWAL_REQUEST`, `WITHDRAWAL_APPROVE`, `WITHDRAWAL_REJECT`, `WITHDRAWAL_PAID`, `PAYMENT_ACCOUNT_REVEAL` | `withdrawal` | `payout_code` |
| **Users** | `USER_STATUS_CHANGE`, `USER_SUSPENDED`, `USER_PROFILE_INSPECTED`, `USER_BALANCE_ADJUST` | `user` | `user_id` / `account_id` |
| **Config** | `SETTINGS_UPDATE`, `MAINTENANCE_TOGGLE`, `PAYMENT_METHOD_UPDATE` | `settings` | Setting Key |

### 5.2 Authoritative Audit Document Schema
```json
{
  "id": "AUD-5E8D2A1C7B90",
  "correlation_id": "req-8f2c3d9a-11e4",
  "timestamp": "2026-11-17T13:45:00.000000Z",
  "actor_id": "telegram:999",
  "actor_telegram_id": 999,
  "actor_role": "SUPER_ADMIN",
  "ip_address": "103.114.22.45",
  "user_agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)",
  
  "action": "WITHDRAWAL_APPROVE",
  "entity_type": "withdrawal",
  "entity_id": "WTH-201",
  "status": "SUCCESS",
  "failure_reason": null,
  
  "before_state": {
    "status": "UNDER_REVIEW",
    "reviewed_by": null
  },
  "after_state": {
    "status": "APPROVED",
    "reviewed_by": 999
  },
  
  "details": {
    "review_note": "Verified bKash merchant account balance; approved for disbursement.",
    "amount_minor": 30000,
    "payment_channel": "bKash",
    "masked_wallet": "01711***344"
  }
}
```

### 5.3 Automated PII & Credential Sanitization Engine

To comply with global data protection standards and ensure that database backups or log dumps never expose credentials or raw financial numbers:
1. **Payment Numbers:** Phone numbers (bKash/Nagad) and bank account numbers are scrubbed to display only prefix and suffix:
   - `01711223344` $\to$ `01711***344`.
2. **Secrets & Passwords:** Plaintext passwords, PBKDF2 hashes, salt strings, bearer tokens, Telegram `initData` query strings, and single-use recovery codes are strictly stripped or replaced with `"[REDACTED]"`.
3. **Automated Middleware Filter:** `AuditService.sanitize_payload(data)` recursively traverses dictionary and list values before any audit log is persisted.

### 5.4 Method Signature Bug Fix in `AuditService`
To resolve the silent audit logging bug in `admin_api.py`, `AuditService` will provide:
```python
def log_action(
    self,
    action: str,
    actor_id: Optional[str] = None,
    actor_telegram_id: Optional[int] = None,
    entity_type: str = "",
    entity_id: Optional[str] = None,
    details: Optional[Dict[str, Any] | str] = None,
    status: str = "SUCCESS",
    failure_reason: Optional[str] = None,
    before_state: Optional[Dict[str, Any]] = None,
    after_state: Optional[Dict[str, Any]] = None,
    correlation_id: Optional[str] = None,
    ip_address: Optional[str] = None,
) -> Dict[str, Any]:
    """Canonical audit logging method. Fully aliased to legacy log()."""
```
Both `log()` and `log_action()` will resolve canonical identities and route to `AuditDAO`.

---

## 6. Financial Transaction Lifecycle

The table below illustrates the exact ledger legs, balance impacts, and audit records for each of the 6 core financial operations:

```mermaid
sequenceDiagram
    autonumber
    actor Admin as Admin / Operator
    participant API as Admin API
    participant OS as OrderService
    participant PS as PayoutService
    participant LS as LedgerService
    participant L_DAO as LedgerDAO
    participant B_DAO as BalanceDAO
    participant A_DAO as AuditDAO
    participant FS as Firestore (Atomic Txn)

    Note over Admin,FS: 1. Order Approval Lifecycle
    Admin->>API: POST /api/admin/orders/{code}/approve
    API->>OS: admin_review_order(decision="APPROVE")
    OS->>LS: record_order_credit(user_id, amount_minor, order_code)
    LS->>FS: BEGIN Firestore Transaction
    LS->>B_DAO: Read balance & check duplicate
    LS->>L_DAO: Write TX-CRD (Debit: Expense, Credit: UserBalance)
    LS->>B_DAO: Increment available_paisa & lifetime_credited_paisa
    LS->>FS: COMMIT Transaction
    API->>A_DAO: Write AUD-ORDER_APPROVE
    API-->>Admin: 200 OK (Approved & Credited)
```

### 6.1 Transaction Specifications Matrix

| Operation | Trigger | Debit Leg ($+$) | Credit Leg ($-$) | User Balance Impact | Idempotency Key |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Order Credit** | Order Approved | `Expense:OrderRewards` | `Liability:UserBalance:<user>` | `available_paisa += amount`<br>`lifetime_credited += amount` | `credit_<norm_oid>` |
| **Withdrawal Reserve** | User Requests Payout | `Liability:UserBalance:<user>` | `Liability:PendingPayouts:<user>` | `available_paisa -= amount`<br>`reserved_paisa += amount` | `rsv_<idem_hash>` |
| **Payout Settle** | Admin Marks Payout PAID | `Liability:PendingPayouts:<user>` | `Asset:MerchantPool:<channel>` | `reserved_paisa -= amount`<br>`lifetime_paid += amount` | `cmp_<payout_code>` |
| **Payout Release** | Admin Rejects Payout | `Liability:PendingPayouts:<user>` | `Liability:UserBalance:<user>` | `reserved_paisa -= amount`<br>`available_paisa += amount` | `rel_<payout_code>` |
| **Order Refund** | Admin/System Reverses Order | `Liability:UserBalance:<user>` | `Expense:OrderRewardsReversed` | `available_paisa -= amount`<br>`lifetime_credited -= amount` | `rev_<order_code>` |
| **Admin Adjustment** | Super Admin Manual Balance Edit | `Expense:AdminDiscretionary` (Credit) / `Liability:UserBalance` (Debit) | `Liability:UserBalance` (Credit) / `Expense:AdminDiscretionary` (Debit) | `available_paisa += amount` (positive or negative) | `adj_<uuid>` |

---

## 7. Idempotency & Concurrency Strategy

### 7.1 Deterministic Hash Formats
To ensure distributed duplicate prevention across retries and parallel API calls:

```python
# Order Credit Hash
oid_hash = hashlib.sha256(normalized_order_id.encode("utf-8")).hexdigest()[:12].upper()
entry_code = f"TX-CRD-{oid_hash}"

# Payout Reservation Hash
payout_hash = hashlib.sha256(f"{user_id}:{idempotency_key}".encode("utf-8")).hexdigest()[:12].upper()
entry_code = f"TX-RSV-{payout_hash}"
```

### 7.2 Firestore Transactional Lock Flow
```python
@transactional
def _execute_atomic_ledger_txn(txn: Transaction) -> bool:
    # 1. READ Phase (All Firestore reads must precede any writes)
    balance_snap = balance_ref.get(transaction=txn)
    ledger_snap = ledger_ref.get(transaction=txn)
    
    # 2. Idempotency Guard
    if ledger_snap.exists:
        logger.info("Duplicate transaction %s suppressed idempotently.", entry_code)
        return True # Return true or existing result; no state change
        
    # 3. Invariant & Threshold Verification
    cur_balance = (balance_snap.to_dict() or {}).get("available_paisa", 0)
    if debit_amount > cur_balance:
        raise InsufficientFundsError("Available balance insufficient.")
        
    # 4. WRITE Phase (Atomic multi-document mutations)
    txn.set(ledger_ref, double_entry_payload)
    txn.set(balance_ref, updated_balance_payload, merge=True)
    txn.set(entity_ref, entity_status_payload, merge=True)
    return True
```

### 7.3 Concurrency & Contention Handling
- Firestore transactions automatically detect document contention and retry up to 5 times with exponential backoff.
- In-memory lock fallback is used when running in SQLite / mock modes.

---

## 8. Reconciliation Strategy

### 8.1 The 4 Mathematical Proof Equations
The `ReconciliationService` evaluates four independent mathematical equations to guarantee complete financial integrity:

#### Equation 1: User Balance Integrity
$$\text{balances}[u].\text{available\_paisa} = \sum \text{Credits}(u) - \sum \text{Debits}(u) - \text{balances}[u].\text{reserved\_paisa}$$

#### Equation 2: Double-Entry Equilibrium
$$\sum_{\text{all entries}} \text{Debits} = \sum_{\text{all entries}} \text{Credits}$$

#### Equation 3: Pending Payout Reservation Match
$$\text{balances}[u].\text{reserved\_paisa} = \sum_{p \in \text{PendingPayouts}(u)} p.\text{amount\_minor}$$

#### Equation 4: Platform Solvency Invariant
$$\sum \text{Assets} = \sum \text{Liabilities} + \sum \text{Equity} + (\sum \text{Revenue} - \sum \text{Expenses})$$

### 8.2 Reconciliation Discrepancy Reporting
```json
{
  "timestamp": "2026-11-17T14:00:00Z",
  "status": "DISCREPANCY_DETECTED",
  "total_users_checked": 1420,
  "discrepancies_found": 1,
  "details": [
    {
      "user_id": 4001,
      "account_id": "telegram:4001",
      "cached_available_paisa": 6000,
      "calculated_available_paisa": 5000,
      "drift_paisa": 1000,
      "error_type": "BALANCE_DRIFT",
      "recommended_action": "POST /api/admin/users/4001/reconcile"
    }
  ]
}
```
**Safety Guarantee:** `ReconciliationService` will NEVER automatically mutate or overwrite records. It reports discrepancies to the Super Admin and logs forensic audit entries.

---

## 9. File-by-File Implementation Roadmap

To maintain complete architectural hygiene and 100% SHA-256 mirror parity between `app/` and `functions/app/`:

### 9.1 Backend Files to Create

1. **`app/database/daos/ledger_dao.py`** (and mirrored in `functions/app/database/daos/ledger_dao.py`):
   - Implements `LedgerDAO`. Owns `ledger_transactions` queries, cursor pagination, filtering (`user_id`, `entry_type`, dates), serialization, and transaction-bound writes.
2. **`app/database/daos/audit_dao.py`** (and mirrored in `functions/app/database/daos/audit_dao.py`):
   - Implements `AuditDAO`. Owns `audit_logs` queries, pagination, actor/action filtering, and transaction writes.
3. **`app/database/daos/balance_dao.py`** (and mirrored in `functions/app/database/daos/balance_dao.py`):
   - Implements `BalanceDAO`. Owns `balances` queries, atomic updates, and balance schema transformations.
4. **`app/services/reconciliation_service.py`** (and mirrored in `functions/app/services/reconciliation_service.py`):
   - Implements `ReconciliationService`. Owns mathematical balance proofs, drift detection, and discrepancy reporting.

### 9.2 Backend Files to Modify

1. **`app/database/firestore_repo.py`** (and mirrored):
   - Instantiate and delegate to `LedgerDAO`, `AuditDAO`, and `BalanceDAO`.
   - Update internal methods to consistently use `self.get_collection_name(...)`.
2. **`app/services/ledger_service.py`** (and mirrored):
   - Add `list_ledger_transactions_paginated(...)` supporting pagination (`limit`, `offset`/cursor), filters, and summary metrics.
   - Add double-entry balancing validation.
3. **`app/services/settings_service.py`** (and mirrored):
   - Add `log_action(...)` alias to fix the silent logging bug.
   - Implement `list_audit_logs_paginated(...)` reading directly from `AuditDAO` (Firestore) with full filtering and PII sanitization.
4. **`app/handlers/admin_api.py`** (and mirrored):
   - Add `ledger_service` to `resolve_admin_services()`.
   - Add `/api/admin/ledger` and `/api/admin/audit-logs` to `known_route_prefixes`.
   - Implement REST route handlers:
     - `GET /api/admin/ledger`: returns paginated ledger journal entries, total debits, total credits, and net volume.
     - `GET /api/admin/audit-logs`: returns paginated, sanitized audit logs with filtering.

### 9.3 Frontend Files to Modify

1. **`web/src/api/client.js`**:
   - Add `ledgerApi`:
     - `list({ page, limit, user_id, entry_type, start_date, end_date })`
     - `getSummary()`
   - Add `auditApi`:
     - `list({ page, limit, actor_id, action, entity_type, entity_id, start_date, end_date })`
2. **`web/src/pages/LedgerPage.jsx`**:
   - Replace static mock array (`TX-4901..4899`) with live `ledgerApi.list()` hook.
   - Add live summary cards (Total Volume, Credits, Debits, Net Balance).
   - Add filters for Transaction Type, User ID, and Date Range.
   - Add server-side pagination controls (Next/Previous, Page Size).
3. **`web/src/pages/AuditTrailPage.jsx`**:
   - Replace static mock array (`LOG-771..769`) with live `auditApi.list()` hook.
   - Add live filtering by Action (`ORDER_APPROVE`, `WITHDRAWAL_APPROVE`, `AUTH_LOGIN`, etc.), Actor, and Severity.
   - Add expandable details drawer displaying JSON before/after state and masked metadata.
   - Add real-time refresh button and pagination controls.

### 9.4 Test Files to Create

1. **`tests/test_ledger_dao.py`**: Unit tests for `LedgerDAO` pagination, serialization, and filtering.
2. **`tests/test_audit_dao.py`**: Unit tests for `AuditDAO` pagination, queries, and sanitization.
3. **`tests/test_balance_dao.py`**: Unit tests for `BalanceDAO` atomic reads/writes.
4. **`tests/test_double_entry_ledger.py`**: Verification of $\sum \text{Debits} = \sum \text{Credits}$ across all financial events.
5. **`tests/test_audit_trail_sanitization.py`**: Red-teaming tests proving credentials and full phone numbers never enter audit logs.
6. **`tests/test_reconciliation_service.py`**: Mathematical proofs for balance integrity and drift detection.
7. **`tests/test_phase2_admin_api_integration.py`**: End-to-end HTTP tests for `GET /api/admin/ledger` and `GET /api/admin/audit-logs`.

---

## 10. Milestone-Based Execution Plan

To eliminate deployment risk, Phase 2 is decomposed into **6 small, independently verifiable milestones**:

```mermaid
flowchart LR
    M1["Milestone 2.1\nDAO Layer\n(Ledger/Audit/Balance)"] --> M2["Milestone 2.2\nDouble-Entry Engine\n& Reconciliation"]
    M2 --> M3["Milestone 2.3\nAudit Trail Engine\n& PII Sanitizer"]
    M3 --> M4["Milestone 2.4\nAdmin REST APIs\n(/ledger & /audit-logs)"]
    M4 --> M5["Milestone 2.5\nAdmin UI Integration\n(Ledger & Audit Pages)"]
    M5 --> M6["Milestone 2.6\nFull E2E Verification\n& Mirror Parity"]
```

### Milestone 2.1: DAO Layer Foundation
- **Objective:** Create `LedgerDAO`, `AuditDAO`, and `BalanceDAO` in `app/database/daos/` without changing business logic.
- **Files Inspected:** `app/database/firestore_repo.py`.
- **Files Created/Modified:** `app/database/daos/ledger_dao.py`, `audit_dao.py`, `balance_dao.py`, `firestore_repo.py`.
- **Exact Behavior Changes:** `FirestoreRepository` delegates collection reads/writes to DAOs; collection resolver dynamically prefixes table names.
- **Backward Compatibility:** All existing `firestore_repo` method signatures remain 100% intact.
- **Tests:** `tests/test_ledger_dao.py`, `tests/test_audit_dao.py`, `tests/test_balance_dao.py`.
- **Acceptance Criteria:** DAO tests pass; all 670 existing tests pass.
- **Rollback Plan:** Revert DAO files; restore monolithic delegation in `firestore_repo.py`.

### Milestone 2.2: Double-Entry Ledger Engine & `ReconciliationService`
- **Objective:** Upgrade `LedgerService` to support dual-leg double-entry tracking and implement `ReconciliationService`.
- **Files Inspected:** `app/services/ledger_service.py`, `app/database/firestore_repo.py`.
- **Files Created/Modified:** `app/services/reconciliation_service.py`, `app/services/ledger_service.py`.
- **Exact Behavior Changes:** New ledger entries record both `debit_account` and `credit_account`; `ReconciliationService` computes mathematical balance proofs.
- **Backward Compatibility:** Existing `amount_minor` and `entry_type` fields are preserved for legacy readers.
- **Tests:** `tests/test_double_entry_ledger.py`, `tests/test_reconciliation_service.py`.
- **Acceptance Criteria:** $\sum \text{Debits} = \sum \text{Credits}$ verified for all transaction types; drift detection accurately detects simulated balance tampering.
- **Rollback Plan:** Set double-entry enforcement to permissive; fall back to single-entry writes.

### Milestone 2.3: Authoritative Audit Trail Engine & PII Sanitizer
- **Objective:** Fix the silent logging bug in `admin_api.py`, implement automated PII masking, and enable Firestore querying in `AuditService`.
- **Files Inspected:** `app/services/settings_service.py`, `app/handlers/admin_api.py`.
- **Files Created/Modified:** `app/services/settings_service.py`.
- **Exact Behavior Changes:** `AuditService` exposes `log_action()`; masks phone numbers and secrets; `list_logs()` reads from Firestore via `AuditDAO`.
- **Backward Compatibility:** Legacy calls to `log(actor_telegram_id=...)` continue working seamlessly.
- **Tests:** `tests/test_audit_trail_sanitization.py`.
- **Acceptance Criteria:** Master password events log successfully; zero unmasked wallets or passwords in test assertions.
- **Rollback Plan:** Revert `settings_service.py` changes.

### Milestone 2.4: Admin REST API Endpoints
- **Objective:** Expose `GET /api/admin/ledger` and `GET /api/admin/audit-logs` in `admin_api.py` with RBAC gating and pagination.
- **Files Inspected:** `app/handlers/admin_api.py`.
- **Files Created/Modified:** `app/handlers/admin_api.py`.
- **Exact Behavior Changes:** `/api/admin/ledger` and `/api/admin/audit-logs` return HTTP 200 with JSON payloads instead of HTTP 501.
- **Backward Compatibility:** Unauthenticated callers receive HTTP 401; non-admin roles receive HTTP 403.
- **Tests:** `tests/test_phase2_admin_api_integration.py`.
- **Acceptance Criteria:** Endpoints return valid paginated data with `total_count`, `page`, `limit`, and records list; pagination max cap (100) enforced.
- **Rollback Plan:** Remove routes from `known_route_prefixes`.

### Milestone 2.5: Admin Panel Frontend Integration
- **Objective:** Replace static mock data in `LedgerPage.jsx` and `AuditTrailPage.jsx` with live API client hooks.
- **Files Inspected:** `web/src/pages/LedgerPage.jsx`, `web/src/pages/AuditTrailPage.jsx`, `web/src/api/client.js`.
- **Files Created/Modified:** `web/src/api/client.js`, `web/src/pages/LedgerPage.jsx`, `web/src/pages/AuditTrailPage.jsx`.
- **Exact Behavior Changes:** Pages load live data from backend; render clean zero-states when empty; provide interactive filtering and pagination.
- **Backward Compatibility:** Clean fallback error state if backend is offline.
- **Tests:** Production build test (`npm run build`).
- **Acceptance Criteria:** `npm run build` succeeds with zero errors; no hardcoded `TX-4901` or `LOG-771` strings remain.
- **Rollback Plan:** Restore previous JSX views.

### Milestone 2.6: End-to-End Verification & Mirror Parity Sync
- **Objective:** Synchronize all modified backend files to `functions/app/` with 100% SHA-256 parity and execute the entire 670+ test suite.
- **Files Inspected:** `scripts/sync_functions_mirror.py`.
- **Files Created/Modified:** All mirrored files in `functions/app/`.
- **Exact Behavior Changes:** Full cross-platform parity established.
- **Tests:** Full test suite execution (`pytest`), mirror parity check (`python scripts/sync_functions_mirror.py --check`).
- **Acceptance Criteria:** 100% test pass rate (0 failures, 0 errors); 0 parity mismatches.
- **Rollback Plan:** Re-run mirror sync from backup commit.

---

## 11. Comprehensive Testing Strategy

```mermaid
flowchart TD
    subgraph TestingPyramid["Phase 2 Multi-Layer Testing Suite"]
        T1["Unit Tests (DAOs, Invariants, PII Sanitizer)"]
        T2["Concurrency & Race Condition Tests (Parallel Threads)"]
        T3["Reconciliation Mathematical Proof Tests (Drift Simulation)"]
        T4["Admin REST API Integration Tests (Auth, RBAC, Pagination)"]
        T5["Frontend Production Compilation (Vite Rollup Build)"]
        T6["SHA-256 Parity Assertions (app/ vs functions/app/)"]
    end
```

### 11.1 Test Suite Breakdown
1. **Double-Entry Invariant Test:**
   - Simulate 50 concurrent random transactions (orders, payouts, refunds, adjustments).
   - Assert $\sum \text{Debits} == \sum \text{Credits}$ across the entire dataset.
2. **Idempotency Lock Test:**
   - Launch 10 simultaneous threads attempting to credit the same order code.
   - Assert exactly 1 succeeds and 9 receive idempotent duplicate guards; user balance is incremented exactly once.
3. **PII Masking Penetration Test:**
   - Pass payloads with raw bKash numbers, bearer tokens, and passwords into `AuditService`.
   - Inspect resulting Firestore documents; assert zero raw secrets appear anywhere in the database.
4. **Pagination Limit Enforcer Test:**
   - Request `?limit=5000` on `/api/admin/ledger`.
   - Assert backend caps query at configured `pagination_max_limit: 100`.

---

## 12. Backward-Compatibility Analysis

| Area | Potential Risk | Mitigation & Compatibility Mechanism |
| :--- | :--- | :--- |
| **Existing Firestore Documents** | Schema mismatch if existing documents lack `debit_account` or `legs`. | Dual-mode parsing: `LedgerDAO` inspects if `debit_account` exists; if missing, maps legacy `amount_minor` and `entry_type` dynamically on read. |
| **Telegram User IDs** | Non-integer IDs breaking legacy integer fields. | Canonical identity resolution: `account_id` defaults to `telegram:<user_id>`, while `user_id` continues storing the numeric ID. |
| **Bot Handlers (`/balance`)** | Bot commands reading balance break if schema changes. | `balances` document structure remains 100% identical (`available_paisa`, `reserved_paisa`, etc.). |
| **Existing Unit Tests** | 670 tests breaking due to modified repository signatures. | `FirestoreRepository` maintains exact legacy method signatures, delegating internally to DAOs. |

---

## 13. Security and Data-Integrity Risks

| Risk | Severity | Probability | Built-In Architectural Mitigation |
| :--- | :---: | :---: | :--- |
| **Financial Balance Drift** | High | Low | `ReconciliationService` runs automated balance checks and alerts Super Admin without destructive auto-writes. |
| **Concurrent Double-Spend** | High | Low | Firestore `@transactional` locks on `balances/{doc_id}` serialize conflicting balance operations. |
| **Unbounded Firestore Scans** | Medium | Medium | Hard query limits (`pagination_max_limit: 100`) enforced in both `AppConfig` and `LedgerDAO`. |
| **Audit Trail PII Exposure** | High | Low | Automated recursive sanitization in `AuditService` scrubs all wallets and secrets prior to persistence. |
| **Audit Trail Tampering** | Critical | Very Low | Firestore Security Rules prohibit client-side updates/deletes to `audit_logs`; normal backend code only issues `add()`/`set()` without delete endpoints. |

---

## 14. Phase 2 Acceptance Criteria Checklist

- [ ] **Financial Invariants:**
  - [ ] All calculations use integer minor units (paisa).
  - [ ] Every new ledger entry satisfies $\sum \text{Debits} = \sum \text{Credits}$.
  - [ ] Reversals create new compensating entries; zero updates or deletes to historical transactions.
- [ ] **Audit Trail Integrity:**
  - [ ] Silent logging bug in `admin_api.py` resolved; password actions generate audit logs.
  - [ ] `AuditService.list_logs` retrieves actual live records from Firestore `audit_logs`.
  - [ ] All sensitive credentials, tokens, and raw phone numbers are masked.
- [ ] **REST API Endpoints:**
  - [ ] `GET /api/admin/ledger` returns live paginated entries and volume summaries.
  - [ ] `GET /api/admin/audit-logs` returns live paginated audit entries with action filtering.
  - [ ] Strict pagination caps (max 100) enforced.
- [ ] **Frontend Admin Control Center:**
  - [ ] `LedgerPage.jsx` renders live ledger data; static mock rows (`TX-4901..4899`) eliminated.
  - [ ] `AuditTrailPage.jsx` renders live audit logs; static mock rows (`LOG-771..769`) eliminated.
  - [ ] `web/src/api/client.js` exports `ledgerApi` and `auditApi`.
  - [ ] Production frontend build (`npm run build`) compiles cleanly without warnings or errors.
- [ ] **Code Hygiene & System Parity:**
  - [ ] All 670+ existing backend tests pass.
  - [ ] New test suites for DAOs, double-entry balance, and PII masking pass.
  - [ ] 100% SHA-256 mirror parity maintained between `app/` and `functions/app/`.

---

## 15. Explicit Out-of-Scope Activities

To maintain disciplined focus and prevent scope creep, the following items are **explicitly deferred to subsequent phases**:
1. **User Profile Drawer & Unmasked Payment Reveal:** Scheduled for **Phase 3** (Module 3 - Users).
2. **Administrative Balance Adjustment UI:** Scheduled for **Phase 3** (Module 3 - Users).
3. **Bot Settings Live API Connection:** Scheduled for **Phase 4** (Module 10 - Settings).
4. **Live Dispute Resolution Engine:** Scheduled for **Phase 4** (Module 7 - Refunds & Disputes).
5. **PDF Report Streaming:** Scheduled for **Phase 4** (Module 9 - Reports & Analytics).
6. **Telegram Broadcast Queue Dispatcher:** Scheduled for **Phase 4** (Module 8 - Broadcast).

---

## 16. Readiness Verdict

### **VERDICT: READY TO IMPLEMENT (Pending User Authorization)**

### Rationale:
1. **Foundation Alignment Verified:** The centralized configuration singleton (`AppConfig`), dynamic collection name resolver, canonical identity interfaces, and automated mirror sync tooling are already complete and independently audited.
2. **Zero Architecture Blockers:** All necessary data models, Firestore collections, and transaction boundaries have been mapped down to exact file lines.
3. **No Breaking Changes:** The proposed DAO architecture and double-entry schema preserve 100% backward compatibility with active Telegram bot operations.

> [!IMPORTANT]
> **STOP AND AWAIT USER APPROVAL:**  
> In accordance with strict safety boundaries, **NO source code has been modified, NO implementation files have been created, and NO production deployments have been executed.**  
> Implementation will begin only upon explicit user authorization.
