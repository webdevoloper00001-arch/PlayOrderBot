# PlayOrderBot — Reusable Module Architecture Map

**Philosophy:** Build Once, Configure Anywhere  
**Repository Path:** `C:\Users\UseR\PlayOrderBot`  
**Target Environment:** Cross-Platform (Telegram Bots, Discord Bots, WebApps, Mobile Mini Apps)  
**Author:** Principal System Architect & Quality Assurance Lead (`code-reviewer-agent`)  
**Status:** **AUTHORITATIVE REUSABLE MODULE SPECIFICATION (READ-ONLY)**  
**Reference Report:** [ARCHITECTURE_REVIEW_REPORT.md](file:///C:/Users/UseR/PlayOrderBot/ARCHITECTURE_REVIEW_REPORT.md)

---

## Modularity Strategy

To achieve true reusability across future bots and applications, each of the **11 core modules** (with Admin Roles & RBAC removed from project scope, and Audit Trail established as Module 11) is analyzed across 6 architectural dimensions:
1. **Core Reusable Functionality:** Domain-agnostic business logic.
2. **PlayOrderBot-Specific Dependencies:** Code coupled to Telegram, Google Play, or Bangladesh rails.
3. **Required Configuration Variables:** Settings injected from Layer 0 / Layer 2.
4. **Required Integration Adapters:** Interfaces needed to bridge external services.
5. **Dependencies on Other Modules:** Inter-module calls and data flow.
6. **Required Adaptations for New Bots:** Exact changes required to clone or reuse the module.

```mermaid
flowchart TD
    subgraph FoundationEngines["Layer 2: Generic Reusable Engines (100% Portable)"]
        M1_LEDGER["Module 6: Financial Ledger"]
        M2_AUDIT["Module 11: Audit Trail"]
        M3_AUTH["Module 4: Admin Auth & Sessions"]
        M4_RBAC["Built-in RBAC (Core Security Engine)"]
        M5_SETTINGS["Module 10: App Settings Engine"]
    end

    subgraph BusinessEngines["Layer 3: Core Domain Workflows"]
        M6_USERS["Module 3: User Management"]
        M7_WITHDRAW["Module 4: Withdrawals Engine"]
        M8_REFUNDS["Module 7: Refunds & Disputes"]
        M9_REPORTS["Module 9: Reports & Analytics"]
        M10_NOTIF["Module 8: Broadcast & Notifications"]
        M11_PAYMETHODS["Module 5: Payment Methods Engine"]
        M12_ORDERS["Module 2: Order Management"]
    end

    M1_LEDGER --> M6_USERS
    M1_LEDGER --> M7_WITHDRAW
    M1_LEDGER --> M12_ORDERS
    M2_AUDIT --> M7_WITHDRAW
    M2_AUDIT --> M8_REFUNDS
    M2_AUDIT --> M12_ORDERS
    M3_AUTH --> M4_RBAC
    M5_SETTINGS --> BusinessEngines
```

---

## Detailed Analysis of All 12 Modules

### 1. Financial Ledger (Double-Entry Bookkeeping)
- **Primary Source Code:** [app/services/ledger_service.py](file:///C:/Users/UseR/PlayOrderBot/app/services/ledger_service.py), `app/database/firestore_repo.py` (`ledger_transactions`, `balances`).
- **Core Reusable Functionality:**
  - Append-only transactional journal: zero updates, zero deletes.
  - Minor-unit integer precision (`amount_minor` / paisa) eliminating floating-point rounding errors.
  - Standard transaction types: `TX_ORDER_CREDIT`, `TX_PAYOUT_RESERVE`, `TX_PAYOUT_RELEASE`, `TX_PAYOUT_SETTLE`.
  - Invariant balance recalculation engine: available balance equals credits minus debits minus reserved.
- **PlayOrderBot-Specific Dependencies:**
  - Schema assumes `user_id` is an integer Telegram ID.
  - Joins user metadata (`u.username`, `u.telegram_id`) in legacy SQLite queries.
- **Required Configuration Variables:**
  - `currency_code` (e.g. `"BDT"`, `"USD"`), `currency_symbol` (`"৳"`, `"$"`, `"€"`).
  - `FIRESTORE_COLLECTION_PREFIX` for multi-tenant table names.
- **Required Integration Adapters:**
  - Storage adapter (`ILedgerRepository`).
- **Dependencies on Other Modules:**
  - None. (Layer 2 Foundation Module).
- **Required Adaptations for New Bots:**
  - Change `user_id: int` to `account_id: str` (allowing string UUIDs or non-Telegram IDs).
  - Fully reusable across any e-commerce, reward, wallet, or micro-task application.

---

### 2. Audit Trail (Compliance & Forensic Logging)
- **Primary Source Code:** [app/services/settings_service.py:120-160](file:///C:/Users/UseR/PlayOrderBot/app/services/settings_service.py#L120-L160) (`AuditService`), `app/database/firestore_repo.py` (`audit_logs`).
- **Core Reusable Functionality:**
  - Immutable audit logging with standardized metadata: `timestamp`, `actor_id`, `role`, `action`, `entity_type`, `entity_id`, `details`, `ip_address`.
  - Strict privacy filter: automatic sanitization preventing account numbers, tokens, or plaintext passwords from ever entering logs.
- **PlayOrderBot-Specific Dependencies:**
  - Function parameter named `actor_telegram_id: int`.
- **Required Configuration Variables:**
  - `audit_retention_days` (default 365), `FIRESTORE_COLLECTION_PREFIX`.
- **Required Integration Adapters:**
  - Storage adapter (`IAuditRepository`).
- **Dependencies on Other Modules:**
  - None. (Layer 2 Foundation Module).
- **Required Adaptations for New Bots:**
  - Rename `actor_telegram_id` to generic `actor_id: str`.
  - 100% drop-in reusable for any platform.

---

### 3. User Management & Profiles
- **Primary Source Code:** [app/services/user_service.py](file:///C:/Users/UseR/PlayOrderBot/app/services/user_service.py), `app/database/firestore_repo.py` (`users`).
- **Core Reusable Functionality:**
  - User lifecycle management: registration, status toggle (`ACTIVE`, `SUSPENDED`, `BANNED`), last active timestamping.
  - Multi-wallet storage: saving user payout destinations, validating syntax, masking display.
  - Referral tree tracking: inviter ID, reward credits, referral counters.
- **PlayOrderBot-Specific Dependencies:**
  - Primary key is Telegram numeric ID.
  - Stores Telegram fields: `username`, `first_name`, `language_code`.
- **Required Configuration Variables:**
  - `enable_referral`, `default_language`.
- **Required Integration Adapters:**
  - Identity Provider Adapter (`IIdentityProvider` — Telegram, Discord, WebAuthn, Firebase Auth).
- **Dependencies on Other Modules:**
  - Ledger (for user balance inspection), Audit Trail.
- **Required Adaptations for New Bots:**
  - Abstract identity provider to allow string IDs (e.g. `discord_123456`, `email_user@domain.com`).

---

### 4. Admin Authentication & Session Security
- **Primary Source Code:** [app/handlers/admin_api.py:50-500](file:///C:/Users/UseR/PlayOrderBot/app/handlers/admin_api.py#L50-L500) (`SessionSecurityEngine`, `ReplayNonceRegistry`), [app/services/admin_password_service.py](file:///C:/Users/UseR/PlayOrderBot/app/services/admin_password_service.py).
- **Core Reusable Functionality:**
  - Cryptographically secure 256-bit bearer token generation (`secrets.token_urlsafe(32)`).
  - Rolling idle timeout (default 7 days) and absolute maximum session lifespan (default 90 days).
  - Replay defense registry with fixed memory capacity and sliding TTL.
  - Second-layer master password protection using PBKDF2-HMAC-SHA256 (100,000 iterations).
  - Progressive brute-force lockout: 5 failures = 60s cooldown, 6+ failures = 300s cooldown.
  - Emergency single-use recovery code generator and validator.
- **PlayOrderBot-Specific Dependencies:**
  - Initial authentication uses Telegram WebApp `initData` HMAC-SHA256 signature verification.
  - Emergency recovery codes are dispatched via Telegram Bot API DM (`bot.send_message`).
- **Required Configuration Variables:**
  - `SESSION_IDLE_TIMEOUT`, `SESSION_ABSOLUTE_CAP`, `LOCKOUT_MAX_ATTEMPTS`, `LOCKOUT_DURATION_SECONDS`, `SUPER_ADMIN_IDS`.
- **Required Integration Adapters:**
  - Auth Provider Adapter (Telegram initData, OAuth2, Password/MFA).
  - Out-of-Band Notification Adapter (Telegram DM, SMS, Email).
- **Dependencies on Other Modules:**
  - Audit Trail (records authentication successes, failures, and lockouts).
- **Required Adaptations for New Bots:**
  - Provide an email or TOTP Authenticator adapter for non-Telegram web admin panels.

---

### 5. Roles & Permissions (Built-in Security Engine)

> [!IMPORTANT]
> **REMOVED FROM PROJECT SCOPE:** A separate standalone Admin Roles & RBAC UI/management module (formerly planned as Module 11) has been permanently removed from the project development roadmap per explicit user decision. The existing built-in authentication, Super Admin/Admin permission enforcement, security decorators, and role verification remain 100% intact as fundamental Layer 2 infrastructure. The Admin Panel roadmap consists of exactly 11 modules, with Audit Trail as Module 11.

- **Primary Source Code:** [app/handlers/admin_api.py:250-300](file:///C:/Users/UseR/PlayOrderBot/app/handlers/admin_api.py#L250-L300) (`is_super_admin`, `is_authorized_admin`).
- **Core Reusable Functionality:**
  - Strict hierarchical permission enforcement: `SUPER_ADMIN` > `OPERATOR` > `AUDITOR` > `SUPPORT`.
  - Sensitive action gating: Payout approval, unmasked account reveal, password change, broadcast dispatch.
  - Fallback-closed security: missing roles default to zero privileges.
- **PlayOrderBot-Specific Dependencies:**
  - Checks numeric Telegram IDs against `SUPER_ADMIN_IDS` / `TELEGRAM_ADMIN_IDS`.
- **Required Configuration Variables:**
  - `SUPER_ADMIN_IDS`, `ADMIN_IDS`.
- **Required Integration Adapters:**
  - Session Store (`ISessionRepository`).
- **Dependencies on Other Modules:**
  - Admin Authentication, Audit Trail.
- **Required Adaptations for New Bots:**
  - Move role-permission mappings into a configuration matrix or database table instead of Python code tuples.

---

### 6. Payment Methods & Rails Configuration
- **Primary Source Code:** `app/database/firestore_repo.py` (`payment_methods`), [app/handlers/user_handlers.py](file:///C:/Users/UseR/PlayOrderBot/app/handlers/user_handlers.py).
- **Core Reusable Functionality:**
  - Multi-rail definitions: display label, category (`MFS`, `BANK`, `CRYPTO`, `CARD`), regex validator, minimum/maximum limits.
  - Dynamic status control (`ACTIVE`, `MAINTENANCE`, `DISABLED`).
  - Sensitive account number masking engine (e.g. `018***5535` for phone, `****1234` for bank).
- **PlayOrderBot-Specific Dependencies:**
  - Hardcoded Bangladeshi MFS rails: bKash, Nagad, CellFin.
  - Hardcoded 11-digit regex: `^01[3-9]\d{8}$`.
- **Required Configuration Variables:**
  - `supported_payment_rails`, `disabled_payment_rails`.
- **Required Integration Adapters:**
  - None. (Configuration-driven).
- **Dependencies on Other Modules:**
  - Application Settings.
- **Required Adaptations for New Bots:**
  - Inject payment rail definitions via JSON schema (e.g. Stripe, PayPal, Pix, UPI, Binance Pay).

---

### 7. FIFO Withdrawals & Settlement Queue
- **Primary Source Code:** [app/services/payout_service.py](file:///C:/Users/UseR/PlayOrderBot/app/services/payout_service.py), `app/database/firestore_repo.py` (`withdrawals`).
- **Core Reusable Functionality:**
  - Strict FIFO (First-In, First-Out) queue processing sorted by `created_at ASC`.
  - Atomic two-phase reservation: requesting withdrawal moves balance from available to reserved; rejection releases reservation; completion settles ledger.
  - Operator workflow: Pending -> Approved -> Paid (with transaction reference) or Rejected (with reason).
- **PlayOrderBot-Specific Dependencies:**
  - Telegram bot user notifications upon approval/rejection.
  - Manual disbursement workflow tailored for Bangladesh MFS agent apps.
- **Required Configuration Variables:**
  - `min_payout_bdt_paisa`, `max_payout_bdt_paisa`, `binance_usdt_bdt_rate`.
- **Required Integration Adapters:**
  - User Notification Adapter, optional Automated Payout Gateway (e.g. bKash B2C API).
- **Dependencies on Other Modules:**
  - Financial Ledger (for atomic reservations/settlements), Audit Trail, User Service.
- **Required Adaptations for New Bots:**
  - 100% reusable core logic; attach automated payout gateway adapter for instant payouts.

---

### 8. Refunds & Disputes (Support System)
- **Primary Source Code:** [app/services/support_service.py](file:///C:/Users/UseR/PlayOrderBot/app/services/support_service.py), `app/database/firestore_repo.py` (`support_records`, `disputes`).
- **Core Reusable Functionality:**
  - Ticket lifecycle: `OPEN` -> `IN_REVIEW` -> `RESOLVED` / `DISMISSED`.
  - Dispute attachment to parent entity (e.g. order ID, transaction ID).
  - Threaded message communication between user and administrative staff.
- **PlayOrderBot-Specific Dependencies:**
  - Takes `admin_telegram_id: int` and sends resolution message to user via Telegram bot.
- **Required Configuration Variables:**
  - `support_ticket_cooldown_seconds`.
- **Required Integration Adapters:**
  - Notification dispatcher (Telegram, Email, Webhook).
- **Dependencies on Other Modules:**
  - Audit Trail, User Service.
- **Required Adaptations for New Bots:**
  - Generalize actor identifiers to string IDs.

---

### 9. Reports & Financial Statement Generation
- **Primary Source Code:** [app/services/pdf_service.py](file:///C:/Users/UseR/PlayOrderBot/app/services/pdf_service.py), [app/services/admin_dashboard_service.py](file:///C:/Users/UseR/PlayOrderBot/app/services/admin_dashboard_service.py).
- **Core Reusable Functionality:**
  - Pure-Python PDF 1.4 streaming generation engine (zero binary dependencies like wkhtmltopdf or Cairo).
  - Multi-page pagination with running page numbers, dynamic column widths, and table truncation handling.
  - CSV report export stream with standard headers.
  - Time-series active user metrics (rolling 24h DAU, rolling 7d WAU).
- **PlayOrderBot-Specific Dependencies:**
  - Hardcoded footer text (`"PlayOrderBot Official System"`).
  - Hardcoded Dhaka timezone conversion in formatting routines.
- **Required Configuration Variables:**
  - `currency_code`, `currency_symbol`, `business_timezone` (default `"Asia/Dhaka"`), `report_company_name`.
- **Required Integration Adapters:**
  - Storage / Query Adapter.
- **Dependencies on Other Modules:**
  - Financial Ledger, Order Management, Withdrawals.
- **Required Adaptations for New Bots:**
  - Make report title, logo, company name, and timezone configurable via `config.business`.

---

### 10. Broadcast & Notification Engine
- **Primary Source Code:** [app/handlers/admin_api.py:3260-3350](file:///C:/Users/UseR/PlayOrderBot/app/handlers/admin_api.py#L3260-L3350), `bot.py`.
- **Core Reusable Functionality:**
  - Chunked asynchronous broadcast distribution with rate-limiting (e.g. 25 messages/sec).
  - Real-time job progress tracking: total targeted, delivered, failed, blocked users.
  - Message formatting supporting HTML and plain text with variable interpolation (`{first_name}`, `{username}`).
- **PlayOrderBot-Specific Dependencies:**
  - Calls `context.bot.send_message` with Telegram Markdown/HTML.
- **Required Configuration Variables:**
  - `broadcast_rate_limit_per_second` (default 25), `broadcast_max_retries`.
- **Required Integration Adapters:**
  - Message Channel Adapter (`IMessageDispatcher` — Telegram, Discord, WhatsApp Cloud, SendGrid).
- **Dependencies on Other Modules:**
  - User Service (for recipient query and language filtering), Audit Trail.
- **Required Adaptations for New Bots:**
  - Implement the target channel's API in the dispatcher adapter.

---

### 11. Application Settings & Feature Flags
- **Primary Source Code:** [app/services/settings_service.py:10-115](file:///C:/Users/UseR/PlayOrderBot/app/services/settings_service.py#L10-L115), `config.py`.
- **Core Reusable Functionality:**
  - Key-value configuration storage with type-safe accessors (`get_int`, `get_float`, `get_str`, `get_bool`).
  - In-memory caching with short TTL and fallback to static file defaults.
  - Administrative audit logging of all setting modifications.
  - Global feature toggles (`maintenance_mode`, `enable_withdrawals`, `enable_rewards`).
- **PlayOrderBot-Specific Dependencies:**
  - Default keys are tailored to PlayOrderBot (`default_reward_bdt_paisa`, `min_payout_bdt_paisa`).
- **Required Configuration Variables:**
  - `FIRESTORE_COLLECTION_PREFIX`.
- **Required Integration Adapters:**
  - Storage adapter (`ISettingsRepository`).
- **Dependencies on Other Modules:**
  - Audit Trail.
- **Required Adaptations for New Bots:**
  - 100% reusable; simply register the new bot's specific settings schema in the configuration catalog.

---

### 12. Order Submission & Receipt Verification
- **Primary Source Code:** [app/services/order_service.py](file:///C:/Users/UseR/PlayOrderBot/app/services/order_service.py), [app/services/google_play_service.py](file:///C:/Users/UseR/PlayOrderBot/app/services/google_play_service.py), [app/services/gpc_coupon_service.py](file:///C:/Users/UseR/PlayOrderBot/app/services/gpc_coupon_service.py).
- **Core Reusable Functionality:**
  - State machine lifecycle: `SUBMITTED` -> `VERIFYING` -> `APPROVED` / `PENDING_REVIEW` / `REJECTED`.
  - Duplicate order defense: indexing by order code and purchase token.
  - Automatic ledger credit upon approval: triggers `LedgerService.record_order_credit()`.
  - Manual review queue with reviewer notes and custom reward override.
- **PlayOrderBot-Specific Dependencies:**
  - Verification logic is tightly coupled to Google Play Developer API (`orders.get` / `inappproducts.get`).
  - Strict 60-day Google Play refund eligibility window.
  - Specific SKU parsing for Google Play Cards vs in-app coupons.
- **Required Configuration Variables:**
  - `order_eligibility_days` (60), `default_reward_bdt_paisa`, `google_play_auto_verify`, `owned_package_names`.
- **Required Integration Adapters:**
  - Order Verifier Adapter (`IOrderVerifier` — Google Play, Apple StoreKit 2, Stripe Charge, Shopify Order).
- **Dependencies on Other Modules:**
  - Financial Ledger, Audit Trail, User Service.
- **Required Adaptations for New Bots:**
  - Abstract `GooglePlayService` behind `IOrderVerifier`. A new bot (e.g. an e-commerce cashback bot or subscription bot) only needs to implement an adapter for its respective transaction source.

---

## Reusability Summary Matrix

| Module | Architectural Layer | Portability Score | Key Decoupling Task |
|---|:---:|:---:|---|
| **1. Financial Ledger** | Layer 2 Foundation | **98%** | Convert `user_id: int` to `account_id: str` |
| **2. Audit Trail** | Layer 2 Foundation | **99%** | Convert `actor_telegram_id` to `actor_id` |
| **3. User Management** | Layer 3 Domain | **85%** | Extract `IIdentityProvider` interface |
| **4. Admin Auth & Sessions** | Layer 2 Foundation | **92%** | Add alternative login adapter (OAuth/Email) |
| **5. Roles & RBAC** | Layer 2 Foundation | **95%** | Move role mappings to configuration matrix |
| **6. Payment Methods** | Layer 3 Domain | **90%** | Make payment rails schema-driven via JSON |
| **7. Withdrawals** | Layer 3 Domain | **90%** | Abstract payout dispatcher adapter |
| **8. Refunds & Disputes** | Layer 3 Domain | **92%** | Decouple notification dispatch |
| **9. Reports & Analytics** | Layer 3 Domain | **94%** | Parameterize company branding and timezone |
| **10. Broadcast Engine** | Layer 3 Domain | **88%** | Extract `IMessageDispatcher` interface |
| **11. Application Settings** | Layer 2 Foundation | **99%** | 100% reusable via schema registry |
| **12. Order Management** | Layer 3 Domain | **75%** | Extract `IOrderVerifier` interface from Google Play |
