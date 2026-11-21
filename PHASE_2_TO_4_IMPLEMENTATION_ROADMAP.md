# PlayOrderBot — Phase 2 to Phase 4 Implementation Roadmap

**Philosophy:** Build Once, Configure Anywhere  
**Repository Path:** `C:\Users\UseR\PlayOrderBot`  
**Target Environment:** Cross-Platform (Render Production, Cloud Run, Local Container, Serverless)  
**Author:** Principal System Architect & Quality Assurance Lead (`code-reviewer-agent`)  
**Status:** **AUTHORITATIVE PHASE ROADMAP (READ-ONLY SPECIFICATION)**  
**Reference Report:** [ARCHITECTURE_REVIEW_REPORT.md](file:///C:/Users/UseR/PlayOrderBot/ARCHITECTURE_REVIEW_REPORT.md)

---

## Strategic Roadmap Overview

To transform PlayOrderBot into a fully operational, fake-data-free, variable-driven platform without risking regressions or downtime, implementation is divided into **four disciplined, sequential phases**.

Each phase begins with targeted **Foundation Work** (Layer 0 config and Layer 1 storage alignment) to ensure that code written in that phase is modular, variable-driven, and reusable from day one.

```mermaid
flowchart TD
    subgraph Foundation["Prerequisite Foundation Work"]
        F1["Centralize Configuration in config.py"]
        F2["Implement Dynamic Collection Resolver in FirestoreRepo"]
        F3["Implement Automated Mirror Sync for functions/app/"]
    end

    subgraph Phase2["Phase 2: Real Ledger & Audit Trail"]
        P2_1["Connect LedgerService to GET /api/admin/ledger"]
        P2_2["Connect AuditService to GET /api/admin/audit-logs"]
        P2_3["Replace Static Mock Data in LedgerPage & AuditTrailPage"]
    end

    subgraph Phase3["Phase 3: Super Admin Full User Visibility & RBAC"]
        P3_1["Implement GET /api/admin/users/:id/full-profile"]
        P3_2["Role-Based Privacy Masking Engine (Super Admin vs Support)"]
        P3_3["Atomic Balance Adjustments via LedgerService"]
        P3_4["Update UsersPage.jsx with Inspection Drawer & Controls"]
    end

    subgraph Phase4["Phase 4: Operational Services & Management Modules"]
        P4_1["Connect SettingsPage to live SettingsService"]
        P4_2["Connect RefundsPage to live SupportService"]
        P4_3["Connect PaymentMethodsPage to Firestore payment_methods"]
        P4_4["Wire Broadcast Engine & PDF Report Streaming Endpoints"]
    end

    Foundation --> Phase2
    Phase2 --> Phase3
    Phase3 --> Phase4
```

---

## Detailed Phase Breakdown

### Foundation Phase: Configuration & Reusable Architecture Alignment
*Must be executed immediately prior to starting Phase 2.*

#### 1. Foundation Objectives
- Establish the single source of truth for configuration variables in `config.py`.
- Equip `FirestoreRepo` and `AdminDashboardService` with dynamic collection name resolution (`get_collection(name)`).
- Provide automated mirror parity tooling to eliminate manual duplication between `app/` and `functions/app/`.

#### 2. Exact Implementation Actions
1. **Extend `AppConfig` in `config.py`:**
   Add missing typed fields identified in [CONFIGURATION_VARIABLE_REGISTRY.md](file:///C:/Users/UseR/PlayOrderBot/CONFIGURATION_VARIABLE_REGISTRY.md):
   - `collection_prefix: str = ""`
   - `session_idle_timeout_seconds: float = 604800.0`
   - `session_absolute_cap_seconds: float = 7776000.0`
   - `password_lockout_attempts: int = 5`
   - `password_lockout_seconds: int = 60`
   - `pagination_default_limit: int = 20`
   - `pagination_max_limit: int = 100`
2. **Add Collection Resolver in `FirestoreRepo`:**
   In [app/database/firestore_repo.py](file:///C:/Users/UseR/PlayOrderBot/app/database/firestore_repo.py), implement:
   ```python
   def get_collection_name(self, base_name: str) -> str:
       prefix = getattr(self.config, "collection_prefix", "") or os.getenv("FIRESTORE_COLLECTION_PREFIX", "")
       return f"{prefix}{base_name}" if prefix else base_name
   ```
   Refactor all 14 collection accesses to use `self.client.collection(self.get_collection_name("orders"))`.
3. **Fix Direct Collection Calls in `AdminDashboardService`:**
   Refactor [app/services/admin_dashboard_service.py](file:///C:/Users/UseR/PlayOrderBot/app/services/admin_dashboard_service.py) lines 108–112 to resolve collection names via the repository.
4. **Automated Mirror Tooling:**
   Create `scripts/sync_functions_mirror.py` to assert and sync 100% SHA-256 parity before any commit.

#### 3. Verification Gate
- All 650 existing tests pass.
- Mirror check confirms 29/29 files match in SHA-256.

---

### Phase 2: Live Financial Ledger & Audit Trail Integration
*Replaces mock arrays in Module 6 (Ledger) and Module 11 (Audit Trail, formerly Module 12; Admin Roles & RBAC removed from scope).*

#### 1. Phase Objectives
- Eliminate static mock arrays (`TX-4901..4899` in `LedgerPage.jsx` and `LOG-771..769` in `AuditTrailPage.jsx`).
- Connect the Admin Control Center frontend to actual production Firestore collections (`ledger_transactions` and `audit_logs`).
- Expose secure, paginated REST API endpoints.

#### 2. Foundation Work Required Before Phase 2
- Collection name resolver implemented for `ledger_transactions` and `audit_logs`.
- Standard pagination limits configured in `AppConfig`.

#### 3. Backend Implementation Tasks
1. **Extend `LedgerService` with Paginated Queries:**
   In [app/services/ledger_service.py](file:///C:/Users/UseR/PlayOrderBot/app/services/ledger_service.py), implement `list_ledger_transactions_paginated()` supporting filters:
   - `user_id` (optional filter)
   - `transaction_type` (`TX_ORDER_CREDIT`, `TX_PAYOUT_RESERVE`, etc.)
   - `start_date` / `end_date` (ISO 8601 timestamps)
   - Cursor-based or offset pagination (`limit`, `offset`)
2. **Extend `AuditService` with Paginated Queries:**
   In [app/services/settings_service.py](file:///C:/Users/UseR/PlayOrderBot/app/services/settings_service.py), implement `list_audit_logs_paginated()` supporting filters:
   - `action` filter
   - `actor_id` filter
   - `entity_type` / `entity_id` filter
   - Privacy sanitization asserting no complete payment numbers or secret tokens exist in payloads.
3. **Add REST API Handlers in `admin_api.py`:**
   - `GET /api/admin/ledger`: calls `LedgerService.list_ledger_transactions_paginated()`. Returns total volume, entry count, and records list.
   - `GET /api/admin/audit-logs`: calls `AuditService.list_audit_logs_paginated()`. Returns system events with actor identity, action badge, and details.

#### 4. Frontend Implementation Tasks
1. **Connect `web/src/pages/LedgerPage.jsx`:**
   Remove static mock records; connect to `apiClient.ledger.list()` hook with search, type filters, and pagination controls.
2. **Connect `web/src/pages/AuditTrailPage.jsx`:**
   Remove static mock records; connect to `apiClient.audit.list()` hook with real-time refresh and action filtering.

#### 5. Verification Gate
- Unit tests verify pagination bounds (max limit 100 enforced).
- Frontend production build transforms cleanly.
- Live Firestore integration returns real records or clean zero-state without mock data.

---

### Phase 3: Super Admin Full User Visibility & Complete User Management
*Fulfills the Super Admin mandate for full visibility and management in Module 3 (Users).*

#### 1. Phase Objectives
- Allow authorized Super Admins to view complete user profiles: unmasked saved payment details (bKash/Nagad/Bank/Binance), complete submitted orders, withdrawal history, ledger balances, and referral network.
- Maintain privacy restrictions and masking for non-super roles (Support Agents, Auditors).
- Provide administrative controls for user status (`ACTIVE`, `SUSPENDED`) and atomic ledger balance adjustments.

#### 2. Foundation Work Required Before Phase 3
- Phase 2 Financial Ledger live integration completed (required to display accurate ledger transaction histories and execute atomic balance adjustments).
- Formalize RBAC permission evaluator in `admin_api.py`.

#### 3. Backend Implementation Tasks
1. **Implement Full User Profile Endpoint:**
   `GET /api/admin/users/{user_id}/full-profile`:
   - Inspect caller's role via `is_super_admin()`.
   - If Super Admin: return complete unmasked payment accounts, raw transaction ledger, and order history.
   - If non-Super Admin: return masked payment accounts and restricted order metadata.
   - Record an audit event `USER_PROFILE_INSPECTED` in `AuditService`.
2. **Implement User Management Mutation Endpoints:**
   - `POST /api/admin/users/{user_id}/status`: Toggle between `ACTIVE` and `SUSPENDED`.
   - `POST /api/admin/users/{user_id}/adjust-balance`: Atomic balance credit/debit. Enforces Super Admin authorization, requires an administrative reason note, and commits atomically via `LedgerService.record_adjustment()`.

#### 4. Frontend Implementation Tasks
1. **Update `web/src/pages/UsersPage.jsx`:**
   - Add slide-over User Detail Drawer displaying full user operational data.
   - Render unmasked payment methods with copy buttons for Super Admins.
   - Display full order history and payout timeline inside the user drawer.
   - Add Status toggle button with confirmation dialog.
   - Add Balance Adjustment modal backed by ledger credit/debit with mandatory reason input.

#### 5. Verification Gate
- Unauthorized users (non-super admins) receive 403 Forbidden or masked payloads.
- Balance adjustments create immutable double-entry ledger records (`TX_ADMIN_ADJUSTMENT`).
- Full test suite passes.

---

### Phase 4: Operational Services & Management Modules
*Connects Modules 5 (Payment Methods), 7 (Refunds), 8 (Broadcast), 9 (Reports), and 10 (Settings).*

#### 1. Phase Objectives
- Transition the remaining 5 mock modules to live backend services.
- Connect `SettingsPage.jsx` to live `SettingsService`.
- Expose streaming PDF report generation endpoints in `admin_api.py`.
- Connect `RefundsPage.jsx` to `SupportService`.
- Wire live broadcast dispatch queue in `admin_api.py`.

#### 2. Foundation Work Required Before Phase 4
- Dynamic settings schema defined in `config.py`.
- Automated broadcast rate-limiter and lock configured.

#### 3. Module Execution Tasks
1. **Module 10 (Bot Settings):**
   - Implement `GET /api/admin/settings` (retrieves all non-secret settings from Firestore `settings` collection).
   - Implement `POST /api/admin/settings` (updates settings, logs to audit trail, and updates in-memory cache).
   - Wire `SettingsPage.jsx` form inputs to live API.
2. **Module 5 (Payment Methods):**
   - Connect `PaymentMethodsPage.jsx` to Firestore `payment_methods` collection.
   - Allow Super Admin to toggle rails active/disabled and adjust min/max limits.
3. **Module 7 (Refunds & Disputes):**
   - Implement `GET /api/admin/disputes` and `POST /api/admin/disputes/{id}/resolve`.
   - Wire `RefundsPage.jsx` with dispute resolution modal and user notification trigger.
4. **Module 9 (Reports & Analytics):**
   - Implement `GET /api/admin/reports/pdf` streaming pure-Python PDF 1.4 statements.
   - Implement `GET /api/admin/reports/csv` streaming raw transaction journals.
5. **Module 8 (Broadcast):**
   - Implement `POST /api/admin/broadcast` with chunked 25 msg/s dispatch loop.
   - Wire real-time delivery progress bar in `BroadcastPage.jsx`.

#### 4. Verification Gate
- Zero mock data remains across all 11 modules (Admin Roles & RBAC module removed from roadmap; Audit Trail renumbered to Module 11).
- End-to-end regression tests verify the entire Admin Control Center.
- Production build passes clean compilation.

---

## Phase Execution Summary Matrix

| Phase | Core Deliverables | Prerequisites | Estimated Complexity |
|---|---|---|:---:|
| **Foundation** | `AppConfig` expansion, collection resolver, mirror sync script | Pre-commit safety checks | Low |
| **Phase 2** | Live Ledger (`GET /api/admin/ledger`), Live Audit Trail (`GET /api/admin/audit-logs`) | Foundation collection resolver | Medium |
| **Phase 3** | Full Super Admin User Visibility, Profile Drawer, Balance Adjustment | Phase 2 Ledger settlement engine | Medium-High |
| **Phase 4** | Live Settings, Payment Methods, Refunds, PDF Reports, Broadcast | Phase 3 RBAC permissions | High |
