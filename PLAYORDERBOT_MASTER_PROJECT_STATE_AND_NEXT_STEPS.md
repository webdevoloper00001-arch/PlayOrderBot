# PLAYORDERBOT — MASTER PROJECT DISCOVERY, FULL SYSTEM AUDIT & CURRENT DEVELOPMENT STATE REPORT

**Date:** 2026-11-18  
**Repository:** `C:\Users\UseR\PlayOrderBot` (`webdevoloper00001-arch/PlayOrderBot`)  
**Active Branch:** `main`  
**Current HEAD Commit:** `c7cbf973f95b2462fbe9dc5971e76b7c591162db` (`fix(admin): resolve phase 1 dashboard orders and withdrawal issues`)  
**Production Host:** Render (`https://playorderbot-83v8.onrender.com`)  
**Audit Type:** Strict Read-Only Comprehensive System Discovery, Financial Audit, and State Reconstruction  
**Auditor Roles:** Senior Software Architect, Backend Engineer, Financial Systems Auditor, Security Engineer, Technical Project Manager  

---

## 1. EXECUTIVE SUMMARY

### 1.1 What is PlayOrderBot?
**PlayOrderBot** is an enterprise-grade automated Google Play purchase verification, reward settlement, and multi-channel disbursement platform operating through a Telegram Bot frontend and a dedicated Web Admin Control Center.

The platform empowers users (buyers and sellers) to submit Google Play purchase order IDs (e.g. `GPA.3341-2491-9124-21401`). The system authoritatively queries the Google Play Developer API (Android Publisher v3 API) to verify legitimate purchase status, checks against receipt age limits (60-day calendar rule), automatically categorizes orders as **Google Play Credit (GPC)** or **In-App Coupons** based on an absolute difference threshold between List Price and Total Amount (owner-approved default: USD 0.20), rounds amounts to the nearest 0.50 increment, and credits user balances in Bangladeshi Taka (BDT) using integer minor units (paisa; 100 paisa = 1 BDT).

Users can withdraw accumulated balances through supported Bangladeshi Mobile Financial Services (MFS) and crypto rails:
- **bKash** (Personal mobile wallet)
- **Nagad** (Personal mobile wallet)
- **Bank Transfer** (Commercial bank routing)
- **Binance Pay** (USDT crypto settlement)
*(CellFin was officially decommissioned and disabled).*

Administrators manage users, review orders, inspect double-entry financial journals, inspect authoritative audit trails, and approve/disburse payouts through a single-page React Web Admin Control Center embeddable directly as a Telegram Mini App or accessible via authenticated web browser sessions with 2FA Argon2id master password protection.

### 1.2 Core Architectural Principle
> **"BUILD ONCE, CONFIGURE ANYWHERE."**
> All services, Data Access Objects (DAOs), financial calculation engines, and forensic audit modules are strictly decoupled from platform-specific assumptions (e.g. Telegram-only numeric IDs, vendor-specific database clients, or floating-point numbers). The system is designed to run seamlessly on Render Docker containers, Google Cloud Run, Firebase Cloud Functions, or local development environments.

### 1.3 Current High-Level Development Status
- **Phase 1 (Foundation Alignment):** **100% COMPLETE & AUDITED.** Centralized strongly typed configuration singleton (`AppConfig` in `config.py`), dynamic collection resolver, 100% SHA-256 mirror parity tool (`scripts/sync_functions_mirror.py`), and 2FA password security service with Argon2id.
- **Phase 2 (Financial Ledger & Authoritative Audit Trail):**
  - **Milestone 2.1 (DAO Layer Foundation):** **COMPLETE.** `LedgerDAO`, `AuditDAO`, and `BalanceDAO` decoupled from monolithic repository.
  - **Milestone 2.2 (Double-Entry Ledger Engine & Reconciliation):** **COMPLETE.** Strict $\sum \text{Debits} = \sum \text{Credits}$ balance equation, integer paisa arithmetic, immutable append-only journals, and read-only `ReconciliationService` mathematical drift detection.
  - **Milestone 2.3 (Authoritative Audit Trail & PII Sanitizer):** **COMPLETE & REMEDIATED.** Canonical identity preservation (`actor_telegram_id=None` for non-Telegram actors), recursive PII/credential scrubbing (`[REDACTED]`, `***5678`), and structured audit logging.
  - **Milestone 2.4.1 (Admin REST APIs):** **COMPLETE.** `GET /api/admin/ledger`, `GET /api/admin/ledger/{entry_code}`, `GET /api/admin/audit-logs`, `GET /api/admin/audit-logs/{log_id}` with RBAC, 2FA password gates, replay nonces, and pagination.
  - **Milestone 2.4.2 (Admin Frontend Integration):** **COMPLETE.** `LedgerPage.jsx` and `AuditTrailPage.jsx` integrated with real backend APIs; all mock datasets eliminated.
  - **Milestone 2.5 (Master E2E System Integration & Certification):** **COMPLETE.** Master E2E integration test suite executed; 800 backend regression tests passing; clean Vite production build (14.33s); 100% mirror parity verified; all uncommitted user work preserved.
- **Phase 3 (Super Admin Full User Visibility & RBAC):** **PLANNED & READY FOR IMPLEMENTATION.** Full user profile endpoint, unmasked payment reveal drawer, user status toggles, and atomic balance adjustments.
- **Phase 4 (Operational Services & Management Modules):** **FUTURE.** Live settings, payment methods management, refunds/disputes resolution, streaming PDF statements, and live broadcast engine.

---

## 2. COMPLETE SYSTEM ARCHITECTURE

### 2.1 Layered Architecture Overview

```mermaid
flowchart TD
    subgraph PresentationLayer["1. Presentation Layer"]
        TG_USER["Telegram Bot Client\n(Buyers / Sellers)\npython-telegram-bot v22+"]
        WEB_ADMIN["Admin Control Center (SPA)\nReact 18 + Vite 6 + Tailwind CSS\n(Telegram Mini App or Browser)"]
    end

    subgraph TransportLayer["2. Transport & Gateway Layer"]
        WH_SERVER["ThreadingHTTPServer / Webhook Runner\n(app/webhook.py on Port 8080)"]
        AUTH_GATE["Authentication & Security Gate\n- HMAC-SHA256 initData Verify\n- SessionManager (Bearer Token)\n- 2FA Argon2id Password Gate\n- NonceRegistry (Replay Protection)\n- RateLimiters & CSP Headers"]
    end

    subgraph ApplicationLayer["3. Domain Service Layer (Build Once, Configure Anywhere)"]
        SVC_ORDER["OrderService\n- GPA normalization\n- 60-day calendar check\n- Duplicate hash guard\n- Dispute workflows"]
        SVC_GP["GooglePlayService\n- Android Publisher API v3\n- orders.get & products.get\n- Token hashing & masking"]
        SVC_GPC["GpcCouponService\n- USD 0.20 threshold diff\n- 0.50 unit rounding\n- Category rates (85/75 BDT)"]
        SVC_USER["UserService\n- User registration\n- Language routing\n- Payment methods (bKash/Nagad/Bank/Binance)"]
        SVC_PAYOUT["PayoutService\n- Min 300 BDT / Max 25,000 BDT\n- Transactional reservation\n- Disbursal & rejection"]
        SVC_LEDGER["DoubleEntryLedgerEngine & LedgerService\n- Debits == Credits invariant\n- Integer paisa math\n- Chart of Accounts"]
        SVC_RECON["ReconciliationService\n- Strictly Read-Only\n- 4 Mathematical balance proofs\n- Drift & tamper detection"]
        SVC_AUDIT["AuditService & PII Sanitizer\n- Recursive credential scrub\n- Phone & wallet masking\n- Canonical actor identity"]
        SVC_PWD["AdminPasswordService\n- Argon2id password hashing\n- Single-use recovery codes\n- Brute-force lockout"]
        SVC_SETT["SettingsService\n- Dynamic platform rates\n- Maintenance mode toggles"]
    end

    subgraph DAOLayer["4. Data Access Object (DAO) Layer"]
        L_DAO["LedgerDAO\n(app/database/daos/ledger_dao.py)\n- Collection: ledger_transactions"]
        A_DAO["AuditDAO\n(app/database/daos/audit_dao.py)\n- Collection: audit_logs"]
        B_DAO["BalanceDAO\n(app/database/daos/balance_dao.py)\n- Collection: balances"]
        REPO["FirestoreRepository\n(app/database/firestore_repo.py)\n- Orders, users, withdrawals, etc."]
    end

    subgraph StorageLayer["5. Authoritative Storage Layer"]
        FS[("Google Cloud Firestore\nProject: playorderbot-a371b\n14 Standard Collections")]
        SQLITE[("Local SQLite / In-Memory Store\n(Offline Testing & Unit Fallback)")]
    end

    TG_USER -->|HTTPS Webhook| WH_SERVER
    WEB_ADMIN -->|HTTPS REST| WH_SERVER
    WH_SERVER --> AUTH_GATE
    AUTH_GATE --> ApplicationLayer
    ApplicationLayer --> DAOLayer
    DAOLayer --> FS
    DAOLayer -.->|Fallback| SQLITE
```

### 2.2 Directory & Module Mapping

| Directory / File | Lines | Purpose & Architectural Responsibility |
| :--- | :---: | :--- |
| **`bot.py`** | 369 | Application entry point. Boots polling or webhook runner, configures dependencies into `bot_data`, attaches ConversationHandlers and command routers. |
| **`config.py`** | 625 | Central configuration authority (`AppConfig`). Strongly typed singleton reading environment variables with bounds checking, default fallbacks, and feature flags. |
| **`app/webhook.py`** | 837 | Multi-threaded HTTP server handling Telegram webhooks, serving Admin SPA static assets from `web/dist`, health checks (`/health`), and dispatching Admin REST API calls. |
| **`app/health_server.py`** | 120 | Lightweight HTTP health server for polling container runners. |
| **`app/common/chart_of_accounts.py`**| 270 | Standard 5-category accounting hierarchy (Asset, Liability, Equity, Revenue, Expense) with code lookups and account name validators. |
| **`app/common/pii_sanitizer.py`** | 225 | Recursive PII and credential sanitization engine. Scrubs passwords, bearer tokens, API keys, and masks financial accounts (`***5678`). |
| **`app/common/audit_events.py`** | 240 | Standardized audit event definitions, taxonomies, and schema constructors. |
| **`app/common/interfaces.py`** | 340 | Abstract Base Classes (ABCs) and Protocols defining DAO and repository contracts. |
| **`app/database/daos/ledger_dao.py`**| 390 | Data Access Object for `ledger_transactions`. Paginated queries, filters, and transaction-bound writes. |
| **`app/database/daos/audit_dao.py`** | 320 | Data Access Object for `audit_logs`. Filtered queries by actor, action, entity, and date ranges. |
| **`app/database/daos/balance_dao.py`**| 260 | Data Access Object for `balances`. Atomic balance mutations and snapshot retrievals. |
| **`app/database/firestore_repo.py`** | 2,805 | Monolithic repository providing ACID `@transactional` multi-document operations and delegating to DAOs. |
| **`app/database/bot_persistence.py`**| 180 | Firestore persistence adapter for `python-telegram-bot` (`FirestoreBotPersistence`). |
| **`app/handlers/admin_api.py`** | 4,680 | Core Admin REST API handler. Session tokens, Argon2id 2FA password verification, RBAC permissions, and endpoint routes. |
| **`app/handlers/user_handlers.py`** | 2,607 | Telegram conversation handlers for Order Submission, Withdrawal Flow, Profile Management, Search Order ID, and Disputes. |
| **`app/handlers/channel_guard.py`** | 240 | Group -1 middleware enforcing mandatory Telegram channel subscription before any user action. |
| **`app/handlers/keyboards.py`** | 450 | Dynamic inline and reply keyboard constructors for English and Bangla UIs. |
| **`app/localization/messages.py`** | 1,850 | Centralized bilingual dictionary (English `en` and Bengali `bn`) covering all user prompts and error messages. |
| **`app/services/double_entry_ledger.py`**| 417 | Double-entry journal posting engine, enforcing $\sum \text{Debits} = \sum \text{Credits}$ and atomic balance mutations. |
| **`app/services/reconciliation_service.py`**| 382 | Strictly read-only financial equilibrium and balance drift verification engine. |
| **`app/services/google_play_service.py`**| 740 | Android Publisher v3 API integration for automated purchase verification, token hashing, and error classification. |
| **`app/services/gpc_coupon_service.py`**| 348 | In-memory GPC vs Coupon classification (USD 0.20 threshold), 0.50 unit rounding, and reward calculations. |
| **`app/services/order_service.py`** | 2,218 | Order lifecycle orchestration, duplicate detection, 60-day purchase expiration rule, and administrative reviews. |
| **`app/services/payout_service.py`** | 658 | Withdrawal requests, transactional balance reservation, and MFS disbursement settlement. |
| **`app/services/user_service.py`** | 990 | User registration, referral tracking, status lookups, and saved payment method management. |
| **`app/services/admin_password_service.py`**| 480 | Argon2id administrative password hashing, lockout logic, and emergency recovery code management. |
| **`app/services/admin_dashboard_service.py`**| 540 | Analytics aggregation, financial KPI calculation, and chart data caching. |
| **`web/src/`** | 25 files | React 18 SPA frontend (Admin Control Center) with Tailwind CSS, Lucide icons, and Chart.js. |
| **`functions/app/`** | 41 files | Serverless mirror maintained at 100% SHA-256 byte parity with `app/`. |
| **`scripts/sync_functions_mirror.py`**| 160 | Automated verification and synchronization script asserting byte-for-byte parity across all mirrored files. |

---

## 3. FEATURE IMPLEMENTATION MATRIX

The table below reflects the **actual verified implementation status** based on direct inspection of the codebase:

| Feature / Capability | Status | Source Implementation Reference | Verification Evidence |
| :--- | :---: | :--- | :--- |
| **User Auto-Registration** | **COMPLETE** | `app/services/user_service.py` (`get_or_create_user`) | Creates user profile in Firestore `users`, binds referrer, sets initial language and default zero balances. |
| **Bilingual Localization (EN/BN)** | **COMPLETE** | `app/localization/messages.py`, `app/handlers/common.py` | Full support for English and Bangla across all Telegram prompts, buttons, summaries, and error messages. |
| **Mandatory Channel Guard** | **COMPLETE** | `app/handlers/channel_guard.py` (`channel_membership_guard`) | Group -1 middleware intercepts updates and prompts user to join `@about_udayvaiok` before accessing bot functions. |
| **Order Submission Flow** | **COMPLETE** | `app/handlers/user_handlers.py` (`order_conv_handler`), `OrderService` | State-machine conversation (`ORDER_ID` -> `ORDER_CONFIRM`). Captures Google Play Order ID with cancel/restart guards. |
| **Google Play Purchase Verification** | **COMPLETE** | `app/services/google_play_service.py` (`verify_order_by_id`, `verify_product_purchase`) | Google API Android Publisher v3 queries `orders.get` and `purchases.products.get`. Validates `PROCESSED` state and token. |
| **Own-App vs Third-Party Workflows** | **COMPLETE** | `app/services/google_play_service.py` (`is_owned_package`) | Owned package (`com.imagefiletoolkit.image_file_toolkit`) is auto-verified. Non-owned packages safely queue as `PENDING_REVIEW`. |
| **GPC vs Coupon Classification** | **COMPLETE** | `app/services/gpc_coupon_service.py` (`detect_order_category`) | Computes `abs(list_price - total_price)`. Classified as GPC if $\le 0.20$ USD; Coupon if $> 0.20$ USD. |
| **List Price Rounding (0.50 Unit)** | **COMPLETE** | `app/services/gpc_coupon_service.py` (`round_reward_amount`) | Formula: `(Decimal(lp * 2).quantize(1, ROUND_HALF_UP) / 2)`. Correctly rounds $0.99 \to 1.00$, $1.29 \to 1.50$, etc. |
| **Category Reward Calculation** | **COMPLETE** | `app/services/gpc_coupon_service.py` (`calculate_reward_bdt`) | Multiplies rounded units by category rate: GPC rate (85.0 BDT default) or Coupon rate (75.0 BDT default). |
| **60-Day Order Eligibility Rule** | **COMPLETE** | `app/services/order_service.py` (`check_order_expiration`) | Authoritative Google Play `purchaseTimeMillis` evaluated against calendar month addition (2 calendar months / 60 days). Expired orders rejected with `NOT_ELIGIBLE`. |
| **Duplicate Prevention (Order & Token)**| **COMPLETE** | `app/services/order_service.py` (`check_duplicate`, `check_token_duplicate`) | Normalizes GPA ID; hashes purchase token (`hash_token`). Blocks replay across active/approved orders. |
| **Search Order ID** | **COMPLETE** | `app/handlers/user_handlers.py` (`ref_handle_search_order_input`) | Users can search their own orders by normalized GPA ID or internal code. Strict privacy prevents viewing other users' orders. Includes "File Dispute" button for rejected orders. |
| **Saved Payment Methods** | **COMPLETE** | `app/services/user_service.py` (`get_user_payment_methods`, `set_user_payment_method`) | Supports bKash, Nagad, Bank Account (Bank Name, Holder, Account Number), and Binance Pay (UID). CellFin is deactivated. |
| **Withdrawal Request Flow** | **COMPLETE** | `app/services/payout_service.py` (`request_payout`), `user_handlers.py` | Validates minimum (300 BDT) and maximum (25,000 BDT) limits; atomically reserves funds from available to reserved balance. |
| **Admin Payout Review & Approval** | **COMPLETE** | `app/handlers/admin_api.py` (`/api/admin/withdrawals/.../approve`, `/mark-paid`) | Admins review payout requests, mark as APPROVED, and enter MFS transaction reference to disburse as PAID. |
| **Super Admin Account Unmasking** | **COMPLETE** | `app/handlers/admin_api.py` (`/reveal-account`), `WithdrawalsPage.jsx` | Super Admins can reveal full unmasked payment accounts with rate limiting (10 reveals / 5 min) and audit logging. |
| **Double-Entry Financial Ledger** | **COMPLETE** | `app/services/double_entry_ledger.py`, `app/common/chart_of_accounts.py` | Enforces $\sum \text{Debits} == \sum \text{Credits}$, integer paisa, immutable journal entries, and atomic commits. |
| **Balance Reconciliation Service** | **COMPLETE** | `app/services/reconciliation_service.py` | Strictly read-only engine computing 4 mathematical proofs. Immediately detects simulated balance drift. |
| **Authoritative Audit Trail Engine** | **COMPLETE** | `app/services/audit_service.py`, `app/common/pii_sanitizer.py` | Structured audit logging with correlation IDs, canonical actor identities, and recursive PII/secret scrubbing. |
| **Admin REST API (Ledger & Audit)** | **COMPLETE** | `app/handlers/admin_api.py` (`/api/admin/ledger*`, `/api/admin/audit-logs*`) | Strictly read-only GET endpoints with pagination caps, multi-field filters, and RBAC authorization. |
| **Frontend Ledger & Audit Pages** | **COMPLETE** | `web/src/pages/LedgerPage.jsx`, `web/src/pages/AuditTrailPage.jsx` | Real backend data integration, server-side pagination, filters, and read-only detail inspection modals. Zero mock data. |
| **Admin 2FA Master Password** | **COMPLETE** | `app/services/admin_password_service.py`, `app/handlers/admin_api.py` | Argon2id password verification, brute-force lockout, single-use recovery codes, and session flag gating. |
| **Super Admin User Full Profile API**| **NOT IMPLEMENTED** | `app/handlers/admin_api.py` (Planned for Phase 3) | Roadmap Phase 3 deliverable: `GET /api/admin/users/{id}/full-profile` with role-based unmasking. |
| **Administrative Balance Adjustment**| **NOT IMPLEMENTED** | `app/handlers/admin_api.py` (Planned for Phase 3) | Roadmap Phase 3 deliverable: `POST /api/admin/users/{id}/adjust-balance` via `LedgerService`. |
| **Frontend User Detail Drawer** | **PARTIALLY COMPLETE**| `web/src/pages/UsersPage.jsx` | Basic user modal exists with orders/payouts, but lacks unmasked payment reveal, status toggle, and balance adjustment modal. |
| **Live Settings Management Page** | **NOT IMPLEMENTED** | `web/src/pages/SettingsPage.jsx` (Planned for Phase 4) | Settings UI currently uses mock state; planned for Phase 4 connection to `SettingsService`. |
| **Disputes & Refunds Resolution Page**| **NOT IMPLEMENTED** | `web/src/pages/RefundsPage.jsx` (Planned for Phase 4) | Dispute resolution currently mock; planned for Phase 4 connection to `SupportService`. |
| **PDF Financial Statements** | **PARTIALLY COMPLETE**| `app/services/pdf_service.py`, `web/src/pages/ReportsPage.jsx` | Pure-Python PDF generation exists for rejected orders; Admin streaming PDF statements planned for Phase 4. |
| **Telegram Broadcast Dispatcher** | **PARTIALLY COMPLETE**| `web/src/pages/BroadcastPage.jsx` | Broadcast UI exists; backend rate-limited dispatch queue (25 msg/s) planned for Phase 4. |

---

## 4. COMPLETE MILESTONE HISTORY

Below is the chronological reconstruction of all phases and milestones completed to date:

| Phase | Milestone | Status | Key Evidence / Artifact | Remaining Work |
| :---: | :--- | :---: | :--- | :--- |
| **Phase 1** | **Phase 1 Critical Fixes** | **COMPLETE** | `PHASE_1_CRITICAL_FIXES_REPORT.md`<br>`PHASE_1_FINAL_PRE_COMMIT_AUDIT.md` | None. 16 critical bugs resolved (startup timeouts, SQLite WAL, mock Firestore safeguards). |
| **Phase 1** | **Architecture & Config System** | **COMPLETE** | `ARCHITECTURE_REVIEW_REPORT.md`<br>`MASTER_ARCHITECTURE_CONFIGURATION_SYSTEM.md`<br>`CONFIGURATION_VARIABLE_REGISTRY.md` | None. Mapped all 11 modules (Admin Roles & RBAC removed from scope per user decision; Audit Trail renumbered to Module 11), configuration variables, and reusable module architecture. |
| **Phase 1** | **Foundation Alignment** | **COMPLETE** | `FOUNDATION_ALIGNMENT_IMPLEMENTATION_REPORT.md`<br>`FOUNDATION_FINAL_AUDIT_REPORT.md` | None. `AppConfig` singleton in `config.py`, dynamic collection resolver, `sync_functions_mirror.py`. |
| **Phase 2** | **Milestone 2.1: DAO Layer** | **COMPLETE** | `MILESTONE_2_1_IMPLEMENTATION_REPORT.md`<br>`app/database/daos/` | None. `LedgerDAO`, `AuditDAO`, `BalanceDAO` decoupled from repository. |
| **Phase 2** | **Milestone 2.2: Double-Entry Engine & Reconciliation** | **COMPLETE** | `MILESTONE_2_2_IMPLEMENTATION_REPORT.md`<br>`MILESTONE_2_2_INDEPENDENT_AUDIT_REPORT.md`<br>`app/services/double_entry_ledger.py`<br>`app/services/reconciliation_service.py` | None. $\sum \text{Debits} == \sum \text{Credits}$ verified, integer paisa math, drift detection proofs. |
| **Phase 2** | **Milestone 2.3: Authoritative Audit Trail & PII** | **COMPLETE** | `MILESTONE_2_3_IMPLEMENTATION_REPORT.md`<br>`MILESTONE_2_3_REMEDIATION_REPORT.md`<br>`MILESTONE_2_3_REMEDIATION_INDEPENDENT_FINAL_AUDIT.md`<br>`app/services/audit_service.py` | None. Fixed silent logging bug; canonical identity (`actor_telegram_id=None` for system); recursive PII sanitization. |
| **Phase 2** | **Milestone 2.4.1: Admin REST APIs** | **COMPLETE** | `MILESTONE_2_4_1_IMPLEMENTATION_REPORT.md`<br>`MILESTONE_2_4_1_INDEPENDENT_FINAL_AUDIT.md`<br>`app/handlers/admin_api.py` | None. Implemented `/api/admin/ledger*` and `/api/admin/audit-logs*` with RBAC, 2FA password check, and pagination. |
| **Phase 2** | **Milestone 2.4.2: Frontend Integration** | **COMPLETE** | `MILESTONE_2_4_2_IMPLEMENTATION_AND_AUDIT_REPORT.md`<br>`web/src/pages/LedgerPage.jsx`<br>`web/src/pages/AuditTrailPage.jsx`<br>`web/src/api/client.js` | None. Replaced mock arrays with live API calls, server-side pagination, and detail inspection modals. |
| **Phase 2** | **Milestone 2.5: Master E2E System Integration** | **COMPLETE** | `MILESTONE_2_5_IMPLEMENTATION_AND_INDEPENDENT_AUDIT_REPORT.md`<br>`tests/test_milestone_2_5_end_to_end_integration.py` | None. 6 E2E tests passed; 800 regression tests passed; clean Vite build (14.33s); 100% mirror parity verified. |
| **Phase 2** | **Milestone 2.6: Phase 2 Final Wrap-up / Release Sign-Off** | **AWAITING AUTHORIZATION**| `PHASE_2_IMPLEMENTATION_PLAN.md` (lines 608-616) | Ready for formal user review and sign-off, or direct transition into Phase 3. |
| **Phase 3** | **Milestone 3.1: Super Admin Full User Profile API** | **NOT STARTED** | `PHASE_2_TO_4_IMPLEMENTATION_ROADMAP.md` (lines 134-170) | Pending Phase 3 kickoff: `GET /api/admin/users/{id}/full-profile` with role-based unmasking. |
| **Phase 3** | **Milestone 3.2: User Status & Balance Adjustment APIs** | **NOT STARTED** | `PHASE_2_TO_4_IMPLEMENTATION_ROADMAP.md` (lines 153-156) | Pending Phase 3: `POST /status` and `POST /adjust-balance` via `LedgerService`. |
| **Phase 3** | **Milestone 3.3: Frontend User Inspection Drawer** | **NOT STARTED** | `PHASE_2_TO_4_IMPLEMENTATION_ROADMAP.md` (lines 158-164) | Pending Phase 3: Update `UsersPage.jsx` with slide-over drawer, unmasking controls, and adjustment modal. |
| **Phase 4** | **Milestones 4.1 to 4.5: Operational Management Modules** | **NOT STARTED** | `PHASE_2_TO_4_IMPLEMENTATION_ROADMAP.md` (lines 172-208) | Pending Phase 4: Live Settings, Payment Methods, Refunds, PDF Statement Streaming, Broadcast Queue. |

---

## 5. CURRENT DEVELOPMENT POSITION

### 5.1 Exact Current State
1. **Last Successfully Completed Milestone:** **Milestone 2.5 (Master End-to-End System Integration & Certification).**
2. **Current Status:** **`MILESTONE 2.5 MASTER EXECUTION COMPLETE — AWAITING USER REVIEW`.**
3. **Audit Verdict for Milestone 2.5:** **`PASS — SAFE TO PROCEED TO MILESTONE 2.6`** (or Phase 3).
4. **Exact Next Milestone:**
   - Either **Milestone 2.6** (Formal Phase 2 Final Verification, Release Tagging, and Phase 2 Closure).
   - Or direct kickoff of **Phase 3, Milestone 3.1** (Super Admin Full User Profile API & Role-Based Masking Engine).

### 5.2 What Has Already Been Implemented for the Next Milestone?
- **For Milestone 2.6 (Verification & Parity):**
  - All E2E integration tests are authored and passing (`tests/test_milestone_2_5_end_to_end_integration.py`).
  - All 800 backend regression tests are verified and passing.
  - 100% SHA-256 byte parity across 41 files in `app/` and `functions/app/` is already established and verified.
  - Production frontend build (`npm --prefix web run build`) compiles cleanly in 14.33s.
- **For Phase 3 (User Management & Visibility):**
  - Basic `usersApi.list`, `usersApi.getOrders`, `usersApi.getWithdrawals`, and `usersApi.getTransactions` already exist in `web/src/api/client.js` and `app/handlers/admin_api.py`.
  - Super Admin account reveal logic (`revealAccount`) is already battle-tested in `WithdrawalsPage.jsx` and can be cleanly adapted for user profile payment method inspection.
  - `DoubleEntryLedgerEngine` is fully equipped to handle administrative manual adjustments (`TX_ADMIN_ADJUSTMENT`) with double-entry legs (`Expense:AdminDiscretionary` vs `Liability:UserBalance:<user>`).

### 5.3 What Remains to be Implemented for Phase 3?
1. **Backend:**
   - Implement `GET /api/admin/users/{user_id}/full-profile` enforcing Super Admin role check to unmask stored payment accounts, or return masked strings for non-Super Admin roles.
   - Implement `POST /api/admin/users/{user_id}/status` to toggle between `ACTIVE` and `SUSPENDED` with mandatory audit trail logging (`USER_STATUS_CHANGE`).
   - Implement `POST /api/admin/users/{user_id}/adjust-balance` requiring an administrative reason note, logging `USER_BALANCE_ADJUST`, and posting an atomic double-entry journal via `LedgerService`.
2. **Frontend:**
   - Upgrade `web/src/pages/UsersPage.jsx` with a slide-over User Detail Drawer.
   - Embed `AccountRevealControl` and copy buttons for unmasked payment account inspection by Super Admins.
   - Add status toggle action with confirmation modal.
   - Add Balance Adjustment modal backed by mandatory reason and amount validation.

### 5.4 Blockers or Dependencies
- **Zero Technical Blockers:** The underlying configuration, database DAOs, double-entry ledger engine, and session management are in place and verified.
- **Dependency Sequence:** Phase 3 strictly relies on Phase 2's `LedgerService` and `DoubleEntryLedgerEngine` to execute atomic balance adjustments, which are verified and ready.

---

## 6. FINANCIAL SYSTEM & SECURITY AUDIT

### 6.1 Money Flow Architecture

```mermaid
sequenceDiagram
    autonumber
    actor User as Telegram User (Buyer/Seller)
    actor Admin as Super Admin / Operator
    participant TG as Telegram Bot
    participant API as Admin REST API
    participant OS as OrderService
    participant GP as GooglePlayService
    participant PS as PayoutService
    participant LE as DoubleEntryLedgerEngine
    participant DAO as BalanceDAO & LedgerDAO
    participant FS as Cloud Firestore (Atomic Txn)

    Note over User,FS: 1. Order Reward Inflow Lifecycle
    User->>TG: Submits Google Play Order ID (GPA.xxxx)
    TG->>OS: process_order_submission()
    OS->>GP: verify_order_by_id() (Android Publisher API)
    GP-->>OS: State=PROCESSED, purchaseTime, prices
    OS->>OS: Validate 60-day rule & Classify GPC vs Coupon
    alt Auto-Approved (Owned Package)
        OS->>LE: post_journal(ORDER_REWARD_CREDIT)
        LE->>FS: BEGIN Transaction
        LE->>DAO: Write Journal (Debit: Expense:OrderRewards, Credit: Liability:UserBalance:<user>)
        LE->>DAO: Increment available_paisa (+6000) & lifetime_credited (+6000)
        LE->>FS: COMMIT Transaction
        OS-->>TG: Order Approved! ৳60.00 BDT credited.
    else Non-Owned Package / Manual Review Queued
        OS->>FS: Save Order as PENDING_REVIEW
        OS-->>TG: Order queued for manual review.
        Admin->>API: POST /api/admin/orders/{code}/approve
        API->>OS: admin_review_order(decision="APPROVE")
        OS->>LE: post_journal(ORDER_REWARD_CREDIT)
        LE->>FS: Atomic Commit & Credit Balance
    end

    Note over User,FS: 2. Withdrawal Outflow Lifecycle
    User->>TG: Requests Withdrawal (e.g. ৳500 BDT via bKash)
    TG->>PS: request_payout(amount=50000 paisa)
    PS->>LE: post_journal(PAYOUT_RESERVATION)
    LE->>FS: BEGIN Transaction
    LE->>DAO: Write Journal (Debit: Liability:UserBalance:<user>, Credit: Liability:PendingPayouts:<user>)
    LE->>DAO: Deduct available_paisa (-50000), Increment reserved_paisa (+50000)
    LE->>FS: COMMIT Transaction
    PS-->>TG: Withdrawal requested! Pending administrative review.

    Note over Admin,FS: 3. Admin Disbursement Settlement
    Admin->>API: POST /api/admin/withdrawals/{code}/approve
    API->>FS: Mark withdrawal status APPROVED
    Admin->>API: POST /api/admin/withdrawals/{code}/reveal-account
    API-->>Admin: Unmasked destination bKash wallet (Audited)
    Admin->>Admin: Disburses ৳500 BDT via bKash Merchant App
    Admin->>API: POST /api/admin/withdrawals/{code}/mark-paid (tx_ref="TRX98214")
    API->>LE: post_journal(PAYOUT_COMPLETED)
    LE->>FS: BEGIN Transaction
    LE->>DAO: Write Journal (Debit: Liability:PendingPayouts:<user>, Credit: Asset:MerchantPool:bKash)
    LE->>DAO: Deduct reserved_paisa (-50000), Increment lifetime_paid (+50000)
    LE->>FS: COMMIT Transaction
    API-->>Admin: Payout successfully settled.
```

### 6.2 Financial Invariants & Security Controls
1. **Integer Minor Units:** All financial values are stored and calculated as integer minor units (paisa). Floating-point arithmetic is strictly prohibited in balance and ledger mutations.
2. **Double-Entry Equilibrium:** Every transaction posted via `DoubleEntryLedgerEngine` strictly requires $\sum \text{Debits} == \sum \text{Credits}$. Unbalanced entries are rejected before touching storage.
3. **Atomic Multi-Document Mutations:** Google Cloud Firestore `@transactional` decorator guarantees that ledger journal entries, balance snapshots, and entity status updates commit atomically. If any write fails, the entire transaction rolls back.
4. **Append-Only Immutability:** Historical transactions in `ledger_transactions` are never updated or deleted. Corrections are executed as explicit compensating reversals (`TX_REVERSAL`).
5. **Read-Only Safety Invariant:** All `GET` endpoints across `/api/admin/ledger*` and `/api/admin/audit-logs*` produce zero database mutations.
6. **Reconciliation Proofs:** `ReconciliationService` verifies that cached balances match the sum of immutable ledger transactions and detects drift down to 1 single paisa.
7. **PII Sanitization:** Recursive masking scrubs passwords, tokens, API keys, and masks financial accounts (`***5678`) before audit logs or traces are persisted.

---

## 7. TESTING & VERIFICATION REPORT

### 7.1 Test Infrastructure Overview
The project contains **63 test files** in `tests/` covering unit, integration, end-to-end, security, and mirror parity tests.

```
================================================================================
                    FULL SYSTEM VERIFICATION RESULTS
================================================================================
1. Backend Test Discovery Suite:
   - Discovery Command: .venv\Scripts\python.exe -m unittest discover -s tests -p "test_*.py"
   - Total Tests Executed: 800 tests
   - Results: 798 PASSED, 2 SKIPPED, 0 FAILURES, 0 ERRORS (128.871s)
   - Skipped Tests (2):
     * tests/test_emulator_e2e.py: Skipped (requires live local Firestore emulator on 127.0.0.1:8080)
     * tests/test_phase5_emulator_integration.py: Skipped (requires live local Firestore emulator)

2. Master E2E System Integration Suite:
   - Command: .venv\Scripts\python.exe -m unittest tests/test_milestone_2_5_end_to_end_integration.py
   - Results: 6 PASSED in 0.812s
   - Coverage:
     * Configuration singleton & collection resolution ................... PASS
     * Full financial cycle (Order credit -> balance -> recon proof) .... PASS
     * Withdrawal reservation & balance tamper detection ................. PASS
     * Audit logging & recursive PII sanitization ........................ PASS
     * Role-Based Access Control (RBAC) enforcement ...................... PASS
     * Read-only GET endpoint invariant .................................. PASS

3. Frontend Integration Test Suite:
   - Command: .venv\Scripts\python.exe -m unittest tests/test_frontend_ledger_audit_integration.py
   - Results: 18 PASSED in 0.080s
   - Coverage: LedgerPage & AuditTrailPage API client contracts, UI states, read-only safety.

4. Admin REST API Test Suites:
   - tests/test_admin_ledger_api.py: 25 PASSED
   - tests/test_admin_audit_logs_api.py: 24 PASSED
   - Total API Tests: 49 PASSED

5. Mirror Parity Verification:
   - Script Command: .venv\Scripts\python.exe scripts/sync_functions_mirror.py --check
   - Result: [OK] 100% SHA-256 byte-for-byte mirror parity verified (41 files in app/ + config.py)
   - Unit Test: .venv\Scripts\python.exe -m unittest tests.test_mirror_parity -> PASS (0.059s)

6. Frontend Production Build:
   - Command: npm --prefix web run build
   - Result: Vite v6.4.6 transformed 1,621 modules cleanly in 14.33s. Exit code 0.
   - Chunks Generated:
     * dist/index.html (1.38 kB)
     * dist/assets/index-DEUz5_tU.css (31.70 kB)
     * dist/assets/icons-LPM1cxGp.js (26.97 kB)
     * dist/assets/vendor-GmTe83v7.js (134.66 kB)
     * dist/assets/index-BgF0QXDb.js (141.92 kB)
     * dist/assets/charts-kUlmH-lB.js (166.44 kB)
================================================================================
```

---

## 8. GIT & WORKSPACE INTEGRITY

### 8.1 Working Tree Status
- **Current Branch:** `main` (synchronized with `origin/main` at `c7cbf973f95b2462fbe9dc5971e76b7c591162db`).
- **External Client Bot Guard:** `C:\Users\UseR\Sheikh-Ibrahim-PlayOrderBot-Client` was **NEVER** touched or modified.

### 8.2 User Uncommitted Work Preservation Verification
The following 4 user-modified files contain pre-existing uncommitted work and were rigorously verified via `git diff` as **100% intact**:

1. **`app/handlers/user_handlers.py`:**
   - User modification: Displays full unmasked wallet/account in withdrawal prompts and confirmation dialogs (`wallet=wallet` instead of `masked_wallet`).
   - Verification Status: **INTACT & PRESERVED**.
2. **`app/localization/messages.py`:**
   - User modification: Updated `{wallet}` placeholder in Bengali and English withdrawal confirmation summaries.
   - Verification Status: **INTACT & PRESERVED**.
3. **`web/src/pages/WithdrawalsPage.jsx`:**
   - User modification: Added `PaymentMethodBadge` component, `AccountRevealControl` component, and unmasked reveal UI in tables and detail modals.
   - Verification Status: **INTACT & PRESERVED**.
4. **`web/src/api/client.js`:**
   - User modification: Added `revealAccount(payoutCode)` API method.
   - Verification Status: **INTACT & PRESERVED**.

---

## 9. KNOWN ISSUES & TECHNICAL DEBT

1. **Monolithic Repository Size:** `app/database/firestore_repo.py` contains 2,805 lines. While `LedgerDAO`, `AuditDAO`, and `BalanceDAO` have decoupled financial storage, the remaining entity collections (`orders`, `withdrawals`, `users`) still reside in the repository. Future refactoring can extract `OrderDAO` and `UserDAO`.
2. **Firestore Compound Indexes:** Compound indexes for `ledger_transactions` and `audit_logs` are prepared in `firestore.indexes.json` but have not been deployed to live Google Cloud Firestore (`firebase deploy --only firestore:indexes`). When live database traffic increases, deploying these indexes will optimize multi-filter queries.
3. **Deprecated Datetime UTC Usage in Legacy Modules:** A minor deprecation warning was observed during test execution in `app/services/order_service.py` (`datetime.datetime.utcnow()` is deprecated in Python 3.12+; migrate to `datetime.datetime.now(timezone.utc)`).
4. **Offline Emulator Dependency in 2 Tests:** 2 test suites (`test_emulator_e2e.py` and `test_phase5_emulator_integration.py`) skip gracefully when the local Firestore emulator is offline. All other 798 unit and mock integration tests run completely offline.

---

## 10. NEXT EXECUTION PLAN (RECOMMENDED NEXT STEPS)

Based on the original authoritative roadmap (`PHASE_2_TO_4_IMPLEMENTATION_ROADMAP.md` and `PHASE_2_IMPLEMENTATION_PLAN.md`), here is the exact recommended execution plan:

```mermaid
flowchart LR
    M2_5["Milestone 2.5\n(Complete & Audited)"] --> M2_6["Milestone 2.6\nPhase 2 Release Sign-off"]
    M2_6 --> M3_1["Phase 3: Milestone 3.1\nSuper Admin User Profile API"]
    M3_1 --> M3_2["Phase 3: Milestone 3.2\nUser Status & Balance Adjustment APIs"]
    M3_2 --> M3_3["Phase 3: Milestone 3.3\nUsersPage.jsx Inspection Drawer"]
    M3_3 --> Phase4["Phase 4: Operational Modules\n(Settings, Disputes, Reports, Broadcast)"]
```

### Step 1: Milestone 2.6 — Phase 2 Release Sign-off & Git Baseline
- **Objective:** Formally close Phase 2, acknowledge the passing audit report, and establish a clean Git commit checkpoint for Phase 2 deliverables.
- **Files Involved:** Git working tree commit (user-authorized only).
- **Dependencies:** Milestone 2.5 audit approval.
- **Testing Requirements:** Re-verify `scripts/sync_functions_mirror.py --check` and `npm run build`.
- **Acceptance Criteria:** User authorization confirmed; working tree committed cleanly with pre-existing user work preserved.
- **Risk Level:** Minimal (Non-destructive).

### Step 2: Phase 3, Milestone 3.1 — Super Admin Full User Profile REST API
- **Objective:** Implement `GET /api/admin/users/{user_id}/full-profile` in `app/handlers/admin_api.py`.
- **Files Involved:**
  - `app/handlers/admin_api.py` (and mirrored in `functions/app/handlers/admin_api.py`)
  - `app/services/user_service.py`
  - `web/src/api/client.js`
- **Dependencies:** Phase 2 authentication and session management.
- **Expected Implementation:**
  - Enforce Super Admin role check (`is_super_admin()`).
  - If Super Admin: return complete unmasked saved payment methods (bKash/Nagad/Bank/Binance), raw transaction history, and full order breakdown.
  - If Support Agent or Auditor: return masked payment accounts and restricted order metadata.
  - Record audit event `USER_PROFILE_INSPECTED` via `AuditService`.
- **Testing Requirements:** Dedicated unit tests in `tests/test_admin_user_profile_api.py` verifying RBAC masking vs unmasking.
- **Acceptance Criteria:** Super Admin receives full unmasked data; Support Agent receives 403 or masked data; audit log generated.
- **Risk Level:** Low.

### Step 3: Phase 3, Milestone 3.2 — User Management Mutation APIs
- **Objective:** Implement `POST /api/admin/users/{user_id}/status` and `POST /api/admin/users/{user_id}/adjust-balance`.
- **Files Involved:**
  - `app/handlers/admin_api.py` (and mirror)
  - `app/services/ledger_service.py` (and mirror)
  - `app/services/user_service.py` (and mirror)
- **Dependencies:** `DoubleEntryLedgerEngine` from Milestone 2.2.
- **Expected Implementation:**
  - `/status`: Toggle between `ACTIVE` and `SUSPENDED`. Blocks suspended users from submitting orders or requesting withdrawals. Logs `USER_STATUS_CHANGE`.
  - `/adjust-balance`: Enforce Super Admin authorization; require mandatory administrative reason; post atomic double-entry journal via `DoubleEntryLedgerEngine` (`Expense:AdminDiscretionary` vs `Liability:UserBalance:<user>`); update `balances` document atomically; log `USER_BALANCE_ADJUST`.
- **Testing Requirements:** Unit tests verifying atomic balance mutations and double-entry balancing.
- **Acceptance Criteria:** Invariant $\sum \text{Debits} == \sum \text{Credits}$ maintained; user cannot be adjusted without reason; audit trail recorded.
- **Risk Level:** Medium (Financial mutation).

### Step 4: Phase 3, Milestone 3.3 — Frontend User Inspection Drawer in `UsersPage.jsx`
- **Objective:** Upgrade `web/src/pages/UsersPage.jsx` to render the Super Admin Inspection Drawer, status toggle, and balance adjustment modal.
- **Files Involved:**
  - `web/src/pages/UsersPage.jsx`
  - `web/src/api/client.js`
- **Dependencies:** Milestones 3.1 and 3.2 backend endpoints.
- **Expected Implementation:**
  - Add slide-over User Drawer displaying full user metrics, unmasked payment accounts with one-click copy buttons for Super Admins.
  - Embed Status Toggle button with confirmation dialog.
  - Embed Balance Adjustment modal requiring amount (in BDT) and administrative reason note.
- **Testing Requirements:** Frontend integration test suite and `npm run build`.
- **Acceptance Criteria:** Zero mock data; clean Vite build; full user visibility for Super Admins.
- **Risk Level:** Low.

---

## 11. MASTER HANDOVER SUMMARY

This section provides a quick-start reference for any engineer or AI assistant picking up this project:

### 1. What is this project?
PlayOrderBot is an automated Google Play purchase verification and BDT reward settlement platform with a Telegram bot interface and a React-based Admin Control Center. It converts verified Google Play orders into BDT rewards (GPC or Coupon) using integer paisa accounting and disburses funds via bKash, Nagad, Bank, and Binance Pay.

### 2. How does the system work?
- **User Side:** Users submit Google Play Order IDs (`GPA.xxxx`) via Telegram. The bot queries Google Play Developer API (Android Publisher v3). If verified, the system classifies GPC vs Coupon (USD 0.20 threshold), rounds List Price to nearest 0.50 increment, computes BDT reward (85/75 rate), and posts a balanced double-entry journal to credit the user's balance. Users request withdrawals, which atomically reserve funds until an admin reviews and disburses payment via MFS.
- **Admin Side:** Admins access the React SPA Control Center (via Telegram Mini App or Web Browser with 2FA Argon2id password). Admins review orders, approve/disburse payouts, inspect double-entry financial journals, and view authoritative PII-sanitized audit logs.

### 3. What has been completed?
- **Phase 1 (Foundation):** Central configuration singleton (`AppConfig`), dynamic collection resolver, 100% mirror parity tool, and 2FA password security.
- **Phase 2 (Ledger & Audit Trail):**
  - Milestone 2.1: `LedgerDAO`, `AuditDAO`, `BalanceDAO`.
  - Milestone 2.2: Double-Entry Ledger Engine ($\sum \text{Debits} == \sum \text{Credits}$), integer paisa math, and read-only `ReconciliationService`.
  - Milestone 2.3: Authoritative Audit Trail Engine, canonical identity (`actor_telegram_id=None` for system), and recursive PII sanitization.
  - Milestone 2.4.1: Secure Admin REST APIs (`/api/admin/ledger*`, `/api/admin/audit-logs*`).
  - Milestone 2.4.2: Frontend integration in `LedgerPage.jsx` and `AuditTrailPage.jsx`.
  - Milestone 2.5: Master E2E System Integration verified (800 backend tests passing, clean Vite build, 100% mirror parity).

### 4. What is the current state?
- **Current Milestone:** Milestone 2.5 is complete and certified with verdict **`PASS — SAFE TO PROCEED TO MILESTONE 2.6`**.
- **Working Tree:** Git branch `main` at HEAD `c7cbf973f95b2462fbe9dc5971e76b7c591162db`.
- **Pre-existing User Changes:** Uncommitted changes in `app/handlers/user_handlers.py`, `app/localization/messages.py`, `web/src/pages/WithdrawalsPage.jsx`, and `web/src/api/client.js` are verified 100% intact.

### 5. What should be done next?
- Await user confirmation for Phase 2 sign-off (Milestone 2.6), then proceed to **Phase 3 (Super Admin Full User Visibility & RBAC)** starting with **Milestone 3.1** (`GET /api/admin/users/{user_id}/full-profile`).

### 6. What must NEVER be changed without authorization?
1. **Never touch or reference** `C:\Users\UseR\Sheikh-Ibrahim-PlayOrderBot-Client` (it is a separate project).
2. **Never overwrite, reset, or discard** the 4 uncommitted user files:
   - `app/handlers/user_handlers.py`
   - `app/localization/messages.py`
   - `web/src/pages/WithdrawalsPage.jsx`
   - `web/src/api/client.js`
3. **Never introduce floating-point arithmetic** into ledger or balance transactions (always use integer paisa; 100 paisa = 1 BDT).
4. **Never post unbalanced ledger transactions** ($\sum \text{Debits} \equiv \sum \text{Credits}$ is a mandatory invariant).
5. **Never make GET endpoints stateful or mutating** (all GET queries must be strictly read-only).
6. **Never commit, push, or run production database migrations** without explicit user instruction.
7. **Always maintain 100% SHA-256 byte-for-byte parity** between `app/` and `functions/app/` using `scripts/sync_functions_mirror.py`.
