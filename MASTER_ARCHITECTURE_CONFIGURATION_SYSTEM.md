# PlayOrderBot Master Architecture — Variable-Driven & Reusable System Blueprint

**Philosophy:** Build Once, Configure Anywhere  
**Repository Path:** `C:\Users\UseR\PlayOrderBot`  
**Target Environment:** Cross-Platform (Render Production, Cloud Run, Local Container, Serverless)  
**Author:** Principal System Architect & Quality Assurance Lead (`code-reviewer-agent`)  
**Status:** **ARCHITECTURAL BLUEPRINT & ROADMAP (PRE-PHASE 2 AUDIT)**  
**Reference Document:** [PHASE_1_FINAL_PRE_COMMIT_AUDIT.md](file:///C:/Users/UseR/PlayOrderBot/PHASE_1_FINAL_PRE_COMMIT_AUDIT.md)

---

## Executive Architectural Blueprint

To transform PlayOrderBot from a single-purpose Telegram bot into a **modular, portable, configuration-driven platform**, the architecture is structured around the principle of **Inversion of Control (IoC) with Interface-Driven Adapters**.

Under this design:
1. **Core Domain Engines** (Ledger, Audit Trail, Authentication/Sessions, RBAC, Payouts, Notifications, and Reports) are 100% agnostic of Telegram, Google Play, or specific external products.
2. **Integration Adapters** isolate external providers (Telegram Bot API, Google Play Developer API, Cloud Firestore, PostgreSQL/Neon, bKash/Nagad gateways). Replacing or adding a front (e.g. Discord bot, Web Mini App, Mobile App, Stripe payout) requires only adding an adapter, with zero alterations to core business rules.
3. **Hierarchical Configuration Engine** merges static environment variables, versioned file defaults, and dynamic database runtime overlays into a validated, strongly typed configuration schema.

```mermaid
flowchart TD
    subgraph Layer0_Config["Layer 0: Hierarchical Configuration Engine"]
        ENV["Environment Variables (.env / OS Secrets)"]
        CONF_FILE["Structured Config Schema (config.py / AppConfig)"]
        RUNTIME_CONF["Dynamic Database Overlays (SettingsService / Firestore)"]
        ENV --> CONF_FILE
        RUNTIME_CONF --> CONF_FILE
    end

    subgraph Layer1_Storage["Layer 1: Storage & Persistence Abstraction"]
        FS_ADAPTER["Firestore Storage Adapter"]
        SQL_ADAPTER["SQLite / PostgreSQL Adapter"]
        MOCK_ADAPTER["In-Memory Mock Adapter"]
    end

    subgraph Layer2_CoreEngines["Layer 2: Generic Reusable Core Engines"]
        LEDGER_ENG["Double-Entry Ledger Engine"]
        AUDIT_ENG["Append-Only Audit Trail Engine"]
        AUTH_ENG["Session & Second-Layer Security Engine"]
        RBAC_ENG["Role-Based Access Control (RBAC) Engine"]
        SETTINGS_ENG["Dynamic Settings & Feature Flag Engine"]
        REPORT_ENG["Standard PDF / CSV Reporting Engine"]
        NOTIF_ENG["Notification & Dispatch Engine"]
    end

    subgraph Layer3_Domain["Layer 3: Business Logic & Workflows"]
        ORDER_FLOW["Order Submission & Verification Flow"]
        PAYOUT_FLOW["FIFO Withdrawal & Settlement Flow"]
        USER_FLOW["User Lifecycle & Balance Flow"]
    end

    subgraph Layer4_Adapters["Layer 4: External Integration Adapters"]
        TG_ADAPTER["Telegram Bot UI & Webhook Adapter"]
        GPLAY_ADAPTER["Google Play Developer API Adapter"]
        ADMIN_API_ADAPTER["REST Admin API & TMA WebApp Dispatcher"]
        MFS_ADAPTER["MFS Wallet Rails (bKash, Nagad, Bank, Binance)"]
    end

    subgraph Layer5_Presentation["Layer 5: Presentation Layers"]
        REACT_ADMIN["Admin Control Center (React / Vite SPA)"]
        TG_CLIENT["Telegram Mobile / Desktop App"]
        FUTURE_CLIENT["Future Mobile App / Web Portal"]
    end

    CONF_FILE --> Layer1_Storage
    CONF_FILE --> Layer2_CoreEngines
    CONF_FILE --> Layer3_Domain

    Layer1_Storage --> Layer2_CoreEngines
    Layer2_CoreEngines --> Layer3_Domain
    Layer3_Domain --> Layer4_Adapters
    Layer4_Adapters --> Layer5_Presentation
```

---

## 1. Codebase Audit: Scattered Configuration & Hardcoded Constants

A comprehensive forensic audit of `config.py`, `app/`, and `web/` revealed that configuration is currently fragmented across multiple files with duplicate parsing, inconsistent naming, and hardcoded business limits.

### A. Fragmented Environment Variables Catalog

| Environment Variable | Locations Discovered | Current Behavior | Target Centralized Schema Field | Secret? |
|---|---|---|---|:---:|
| `TELEGRAM_BOT_TOKEN` | `config.py`, `admin_api.py`, `admin_password_service.py` | Parsed independently in 3 files | `config.auth.telegram_bot_token` | **YES** |
| `ADMIN_IDS` / `TELEGRAM_ADMIN_IDS` / `SUPER_ADMIN_IDS` | `common.py`, `keyboards.py`, `admin_api.py`, `config.py` | Inconsistent naming; parsed as comma-separated ints in multiple places | `config.auth.super_admin_ids`, `config.auth.admin_ids` | No |
| `ADMIN_WEBAPP_URL` / `ADMIN_MINI_APP_URL` | `common.py`, `keyboards.py`, `config.py` | Dual variable lookup with ad-hoc URL validation | `config.urls.admin_webapp_url` | No |
| `TELEGRAM_WEBHOOK_SECRET` / `WEBHOOK_SECRET_TOKEN` | `config.py`, `webhook.py` | Dual variable lookup for request header validation | `config.security.webhook_secret_token` | **YES** |
| `USE_FIRESTORE` | `firestore_repo.py`, `webhook.py`, `config.py` | Boolean flag checked with raw `os.getenv` strings | `config.storage.use_firestore` | No |
| `FIREBASE_PROJECT_ID` / `GOOGLE_CLOUD_PROJECT` | `firestore_repo.py`, `webhook.py`, `config.py` | Dual fallback parsed in 3 files | `config.storage.firebase_project_id` | No |
| `FIRESTORE_EMULATOR_HOST` | `firestore_repo.py`, `webhook.py` | Checked for local emulator routing | `config.storage.firestore_emulator_host` | No |
| `FIRESTORE_ALLOW_MOCK` | `firestore_repo.py`, `webhook.py` | Test mock bypass flag | `config.storage.allow_mock_fallback` | No |
| `GOOGLE_APPLICATION_CREDENTIALS` | `firestore_repo.py`, `config.py` | File path for service account JSON | `config.auth.google_credentials_path` | **YES** |
| `PORT` | `config.py`, `health_server.py`, `webhook.py` | Server port default (8080/10000) | `config.server.port` | No |
| `ADMIN_WEB_DIST_DIR` | `config.py`, `webhook.py` | Path to compiled React dist folder | `config.server.admin_dist_dir` | No |
| `WEBHOOK_LEASE_SECONDS` | `config.py`, `webhook.py` | Distributed lock lease duration | `config.server.webhook_lease_seconds` | No |

---

### B. Hardcoded Financial & Business Rules Discovered

| Parameter / Rule | Hardcoded Value | Files Found | Architectural Risk | Target Solution |
|---|---|---|---|---|
| **Default Order Reward** | `6000` (৳60.00 BDT) | `order_service.py:210`, `connection.py:110`, `user_handlers.py:459`, `admin_api.py:3159` | Changing default reward requires editing 5 backend files | Variable: `config.business.default_reward_bdt_paisa` + runtime overlay |
| **Minimum Withdrawal Amount** | `30000` (৳300.00 BDT) | `config.py:38`, `connection.py:111`, `firestore_repo.py:901`, `payout_service.py:44`, `user_handlers.py` (8 lines!) | Hardcoded checks bypass centralized policy if a function forgets `SettingsService` | Variable: `config.business.min_payout_bdt_paisa` + centralized validator |
| **Order Purchase Eligibility Window** | `2 months` (60 days) | `order_service.py:378`, `admin_api.py:3119`, `OrdersPage.jsx:195` | Hardcoded in both Python and React date math | Variable: `config.business.order_eligibility_days` exposed to UI via `/api/admin/config` |
| **GPC vs. Coupon Price Threshold** | `$0.20 USD` | `settings_service.py:25`, `order_service.py:230` | Product classification boundary hardcoded | Variable: `config.business.gpc_coupon_threshold_usd` |
| **Currency Conversion Rates** | `1 USD = 60 BDT`<br>`1 USDT = 129 BDT` | `settings_service.py:18, 26`, `config.py:39` | Market rate fluctuations require code edits if database is down | Variable: `config.business.usd_bdt_rate`, `config.business.usdt_bdt_rate` |
| **Prohibited Payment Methods** | `"CellFin"` | `payout_service.py:60` | Hardcoded method rejection in service logic | Policy: `config.payment.disabled_methods: ["CellFin"]` |
| **Official Telegram Channel** | `"@about_udayvaiok"` | `config.py:41`, `messages.py:12` | Bot cannot be cloned for another community without editing code | Variable: `config.telegram.channel_username`, `config.telegram.channel_url` |

---

### C. Hardcoded Security & Session Parameters

| Parameter | Current Hardcoded Value | Location | Target Config Variable |
|---|---|---|---|
| **Idle Session Timeout** | `604,800 s` (7 days) | [admin_api.py:75](file:///C:/Users/UseR/PlayOrderBot/app/handlers/admin_api.py#L75) | `config.security.session_idle_timeout_seconds` |
| **Absolute Session Lifetime** | `7,776,000 s` (90 days) | [admin_api.py:76](file:///C:/Users/UseR/PlayOrderBot/app/handlers/admin_api.py#L76) | `config.security.session_absolute_lifetime_seconds` |
| **Replay Nonce Registry Capacity** | `1,000 entries` | [admin_api.py:79](file:///C:/Users/UseR/PlayOrderBot/app/handlers/admin_api.py#L79) | `config.security.nonce_registry_capacity` |
| **Nonce TTL** | `600 s` (10 minutes) | [admin_api.py:496](file:///C:/Users/UseR/PlayOrderBot/app/handlers/admin_api.py#L496) | `config.security.nonce_ttl_seconds` |
| **Password Lockout Attempts** | `5 failed attempts` | `admin_password_service.py:42` | `config.security.password_lockout_attempts` |
| **Password Lockout Duration** | `60 seconds` | `admin_password_service.py:43` | `config.security.password_lockout_duration_seconds` |
| **Dashboard In-Memory Cache TTL** | `30.0 seconds` | [admin_dashboard_service.py:24](file:///C:/Users/UseR/PlayOrderBot/app/services/admin_dashboard_service.py#L24) | `config.server.dashboard_cache_ttl_seconds` |
| **Pagination Default & Maximum Limit** | Default: `20`, Max: `100` | [admin_api.py:3026](file:///C:/Users/UseR/PlayOrderBot/app/handlers/admin_api.py#L3026), `firestore_repo.py:2197` | `config.server.pagination_default_limit`, `config.server.pagination_max_limit` |

---

### D. Hardcoded Firestore Collection Names Discovered

Currently, raw string literals are passed directly to `client.collection("name")` across `app/database/firestore_repo.py`:

```python
# Discovered Hardcoded Collection Names:
"orders"                 # Order submissions and review lifecycle
"withdrawals"            # Payout requests and FIFO processing
"users"                  # User profiles and Telegram metadata
"balances"               # Available and reserved balance ledgers
"ledger_transactions"    # Immutable double-entry transaction journals
"audit_logs"             # Administrative action audit entries
"settings"               # Runtime configuration key-value pairs
"admin_sessions"         # Active admin session tokens and expiry
"admin_recovery_codes"   # Emergency MFA recovery tokens
"disputes"               # User dispute and order challenge cases
"support_records"        # User support ticket histories
"bot_state"              # Bot state tracking and feature locks
"webhook_updates"        # Telegram webhook idempotency logs
```

**Architectural Risk:** If a business deploys multi-tenant bots, staging environments in the same Firebase project, or reuses the codebase for a sister bot (e.g. `DiamondOrderBot`), raw collection names cause data collisions.  
**Target Solution:** Prefix-aware `FirestoreCollectionConfig` with default fallback to existing un-prefixed names.

---

## 2. Reusable Foundation Modules vs. Bot-Specific Integration Layer

```mermaid
classDiagram
    class StorageAdapter {
        <<Interface>>
        +get(collection, id)
        +set(collection, id, data)
        +query(collection, filters, sort, limit, offset)
        +transaction()
    }

    class LedgerEngine {
        +record_transaction(entry)
        +get_user_balance(user_id)
        +verify_invariants()
        +list_transactions(filters)
    }

    class AuditTrailEngine {
        +record_event(actor_id, action, entity, details, ip)
        +list_events(filters, limit, offset)
    }

    class SessionSecurityEngine {
        +create_session(user_id, role, metadata)
        +validate_token(token)
        +rotate_token(token)
        +revoke_session(token)
        +enforce_lockout(key)
    }

    class RBACEngine {
        +check_permission(role, permission)
        +get_effective_permissions(role)
    }

    class PayoutEngine {
        +request_payout(user_id, amount, rail, account)
        +approve_payout(payout_id, admin_id)
        +complete_payout(payout_id, tx_ref)
        +reject_payout(payout_id, reason)
    }

    StorageAdapter <|-- FirestoreAdapter
    StorageAdapter <|-- PostgresAdapter
    StorageAdapter <|-- InMemoryAdapter

    LedgerEngine --> StorageAdapter
    AuditTrailEngine --> StorageAdapter
    SessionSecurityEngine --> StorageAdapter
    PayoutEngine --> LedgerEngine
    PayoutEngine --> AuditTrailEngine
```

### Module Classification Breakdown

| Component | Nature | Reusability Scope | Independence Strategy |
|---|---|---|---|
| **Double-Entry Financial Ledger** | **Generic Foundation** | 100% Reusable | Uses `amount_minor` (integers), debit/credit accounts, and transactional balance recalculation. No dependencies on Telegram or Google Play. |
| **Audit Trail Engine** | **Generic Foundation** | 100% Reusable | Standard schema: `timestamp`, `actor_id`, `role`, `action`, `entity_type`, `entity_id`, `details`, `client_ip`. Append-only. |
| **Admin Authentication & RBAC** | **Generic Foundation** | 100% Reusable | Bearer tokens, CSRF protection, password hashing (PBKDF2-HMAC-SHA256), brute-force lockout, permission bitmasks. |
| **FIFO Payout Queue Engine** | **Generic Foundation** | 100% Reusable | Queue ordering by `created_at ASC`, balance reservation, release on reject, settlement on completion. |
| **PDF & CSV Report Generator** | **Generic Foundation** | 100% Reusable | Pure Python PDF 1.4 table rendering engine with no external dependencies. Dynamic column headers and metrics. |
| **Notification Dispatcher** | **Generic Foundation** | 100% Reusable | Event emitter interface with adapters for Telegram, Webhook, SMS, or Email. |
| **Google Play Verifier** | **Domain Adapter** | PlayOrderBot specific | Encapsulated inside `GooglePlayVerificationAdapter`. Implements `IOrderVerificationService`. |
| **Telegram Keyboards & Menus** | **Presentation Adapter**| Telegram specific | Isolated in `adapters/telegram/`. Consumes core business services via dependency injection. |
| **Admin Control Center WebApp** | **Presentation Layer** | Generic Front | React SPA configured via `GET /api/admin/config`. Consumes REST API. |

---

## 3. Unified Configuration Architecture Design

### A. Hierarchical Layering Model

Configuration flows down from highest precedence to lowest:

$$\text{Active Runtime Overlays (Database / Admin UI)} \gg \text{OS Environment Variables (.env)} \gg \text{Structured File Defaults (config.py)}$$

1. **Layer 0 — Strict Secrets (`.env` / Host Environment):** Credentials that must never exist in git: API tokens, private keys, database passwords.
2. **Layer 1 — Structured System Defaults (`config.py`):** Strongly typed dataclasses defining timeouts, collection names, default rate limits, and fallback paths.
3. **Layer 2 — Dynamic Business Overlays (`SettingsService` / Firestore `settings`):** Operational parameters editable by Super Admin from the UI without application restarts: payout minimums, reward rates, maintenance mode, feature toggles.

### B. Proposed Unified Configuration Schema

```python
# Conceptual Schema Structure (Pure Python / Zero Third-Party Overhead)
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Set

@dataclass(frozen=True)
class StorageConfig:
    use_firestore: bool = True
    firebase_project_id: str = "playorderbot-a371b"
    emulator_host: Optional[str] = None
    allow_mock: bool = False
    collection_prefix: str = ""
    
    # Dynamic collection name resolver
    def get_collection(self, base_name: str) -> str:
        return f"{self.collection_prefix}{base_name}" if self.collection_prefix else base_name

@dataclass(frozen=True)
class SecurityConfig:
    idle_session_timeout_seconds: float = 604800.0        # 7 days
    absolute_session_lifetime_seconds: float = 7776000.0  # 90 days
    nonce_registry_capacity: int = 1000
    nonce_ttl_seconds: float = 600.0
    password_max_attempts: int = 5
    password_lockout_seconds: int = 60
    super_admin_reveal_cooldown_seconds: int = 10
    super_admin_reveal_max_per_hour: int = 100

@dataclass(frozen=True)
class BusinessRulesConfig:
    currency_code: str = "BDT"
    currency_symbol: str = "৳"
    default_reward_minor: int = 6000                     # ৳60.00
    min_payout_minor: int = 30000                        # ৳300.00
    max_payout_minor: int = 2500000                      # ৳25,000.00
    order_eligibility_days: int = 60                     # 2 calendar months
    gpc_coupon_threshold_usd: float = 0.20
    usd_bdt_rate: float = 60.0
    usdt_bdt_rate: float = 129.0
    maintenance_mode: bool = False
    disabled_payment_rails: Set[str] = field(default_factory=lambda: {"CellFin"})

@dataclass(frozen=True)
class NotificationConfig:
    official_channel_username: str = "@about_udayvaiok"
    official_channel_url: str = "https://t.me/about_udayvaiok"
    official_channel_id: Optional[str] = None
    broadcast_rate_limit_per_second: int = 25
    broadcast_max_retries: int = 3

@dataclass(frozen=True)
class MasterAppConfig:
    storage: StorageConfig
    security: SecurityConfig
    business: BusinessRulesConfig
    notifications: NotificationConfig
    # Auth & Provider Tokens (Server-side secrets)
    bot_token: str
    admin_ids: Set[int]
    super_admin_ids: Set[int]
    webhook_secret_token: str
```

---

## 4. Backward Compatibility & Migration Safety

### A. Non-Negotiable Backward Compatibility Guarantees

1. **Zero Database Schema Migrations:** All existing Firestore collections (`orders`, `withdrawals`, `users`, `balances`, `ledger_transactions`, `audit_logs`, `settings`) maintain exact document schemas and field names.
2. **Double-Entry Ledger Integrity:** Existing transactions `TX_ORDER_CREDIT`, `TX_PAYOUT_RESERVE`, `TX_PAYOUT_RELEASE`, and `TX_PAYOUT_SETTLE` remain identical in minor integer precision (`amount_minor`).
3. **Existing Telegram Bot Commands & Menus:** Users experience zero interface changes. Commands (`/start`, `/balance`, `/withdraw`, `/methods`, `/help`) function with identical output.
4. **Admin Panel Authorization:** Existing admin session tokens, passwords, and recovery codes remain 100% valid.
5. **Phase 1 Verified Fixes:** The verified fixes from Phase 1 (Confirmed Order Volume calculation, 7d WAU / 24h DAU calculation, order review status normalization, and ৳300 UI display) are preserved intact.

---

## 5. Phase-by-Phase Execution Roadmap

### Phase 2: Live Financial Ledger & Audit Trail Integration (Next Step)
- **Objective:** Connect Module 6 (Financial Ledger) and Module 11 (Audit Trail, formerly Module 12) to real Firestore collections, completely replacing the static mock arrays identified in the audit. *(Note: Standalone Admin Roles & RBAC was permanently removed from project scope per user decision; Audit Trail is renumbered as Module 11).*
- **Variable-Driven Architecture Actions:**
  1. Wrap `LedgerService` and `AuditService` with generic query methods (`list_ledger_entries_paginated`, `list_audit_logs_paginated`).
  2. Implement backend endpoints `GET /api/admin/ledger` and `GET /api/admin/audit-logs` using configurable pagination limits from `config.server`.
  3. Replace mock JSX in `LedgerPage.jsx` and `AuditTrailPage.jsx` with dynamic API hooks.
  4. Ensure all audit events capture admin user ID, role, action, target entity, and timestamp without sensitive account leakage.

### Phase 3: Super Admin Full Visibility & Role-Based Access Control (RBAC)
- **Objective:** Fulfill the Super Admin requirement for complete operational user profile visibility (unmasked payment details, order history, payout history, referral earnings) while enforcing restrictions on non-super admins.
- **Variable-Driven Architecture Actions:**
  1. Formalize the RBAC Policy engine using configurable permission sets (`SUPER_ADMIN`, `OPERATOR`, `AUDITOR`).
  2. Implement `GET /api/admin/users/{user_id}/full-profile` with role-based masking decisions dictated by `config.security`.
  3. Implement balance adjustment controls backed atomically by `LedgerService.append_entry()`.

### Phase 4: Remaining Operational Services Connection
- **Objective:** Connect Modules 5 (Payment Methods), 7 (Refunds & Disputes), 8 (Broadcast), 9 (Reports & Analytics), and 10 (Bot Settings).
- **Variable-Driven Architecture Actions:**
  1. Connect `SettingsPage.jsx` to live `SettingsService` endpoints (`GET /api/admin/settings`, `POST /api/admin/settings`).
  2. Expose `PDFReportService` via streaming HTTP endpoints for on-demand financial and order reports.
  3. Connect `RefundsPage.jsx` to `SupportService`.
  4. Implement persistent payment method configuration in Firestore `payment_methods` collection.

---

## 6. Master Configuration Variable Reference Catalog

The following catalog provides the single source of truth for all configurable variables across the entire PlayOrderBot ecosystem:

| Variable Name | Environment Key | Type | Default Value | Validation Rule | Secret? | Scope / Purpose |
|---|---|---|---|---|:---:|---|
| **Bot Token** | `TELEGRAM_BOT_TOKEN` | String | *Required* | Non-empty Telegram token regex | **YES** | Authentication with Telegram Bot API |
| **Super Admin IDs** | `SUPER_ADMIN_IDS` / `ADMIN_IDS` | List[int] | `[]` | Comma-separated positive integers | No | Unrestricted Super Admin privilege grant |
| **Server Port** | `PORT` | Integer | `8080` | `1024 <= port <= 65535` | No | Internal HTTP server listening port |
| **Admin Mini App URL** | `ADMIN_WEBAPP_URL` | String | `None` | Valid HTTPS URL | No | URL configured in Telegram chat menu button |
| **Webhook Secret** | `TELEGRAM_WEBHOOK_SECRET` | String | `""` | $\ge 16$ characters if set | **YES** | Header validation on incoming webhooks |
| **Use Firestore** | `USE_FIRESTORE` | Boolean | `true` | `"true"`, `"false"`, `"1"`, `"0"` | No | Persistence switch between Firestore and SQLite |
| **Firebase Project ID** | `FIREBASE_PROJECT_ID` | String | `playorderbot-a371b` | Valid GCP project ID string | No | Target Cloud Firestore project |
| **Default Reward** | `DEFAULT_REWARD_BDT_PAISA` | Integer | `6000` (৳60) | $\ge 100$ paisa (৳1.00) | No | Default reward credited upon order approval |
| **Minimum Payout** | `MIN_PAYOUT_BDT_PAISA` | Integer | `30000` (৳300) | $\ge 1000$ paisa (৳10.00) | No | Minimum allowed withdrawal threshold |
| **Maximum Payout** | `MAX_PAYOUT_BDT_PAISA` | Integer | `2500000` (৳25k)| $\ge$ Minimum payout | No | Maximum allowed single withdrawal amount |
| **Order Eligibility Days**| `ORDER_ELIGIBILITY_DAYS` | Integer | `60` | $1 \le \text{days} \le 365$ | No | Maximum age of eligible purchase receipts |
| **USD/BDT Rate** | `DEFAULT_USD_BDT_RATE` | Float | `60.0` | $> 0.0$ | No | Default currency conversion multiplier |
| **USDT/BDT Rate** | `BINANCE_USDT_BDT_RATE` | Float | `129.0` | $> 0.0$ | No | Binance payout conversion rate |
| **GPC Threshold** | `GPC_COUPON_THRESHOLD_USD` | Float | `0.20` | $\ge 0.0$ | No | SKU price split between GPC and Coupon |
| **Maintenance Mode** | `MAINTENANCE_MODE` | Boolean | `false` | `"true"`, `"false"` | No | Global operational pause for system maintenance|
| **Session Idle Timeout** | `SESSION_IDLE_TIMEOUT` | Float | `604800` (7d) | $\ge 300$ seconds | No | Session expiry after inactivity |
| **Session Absolute Cap** | `SESSION_ABSOLUTE_CAP` | Float | `7776000` (90d)| $\ge$ Idle timeout | No | Hard maximum lifetime for session tokens |
| **Lockout Attempts** | `LOCKOUT_MAX_ATTEMPTS` | Integer | `5` | $3 \le \text{attempts} \le 20$ | No | Second-layer password failed attempt threshold|
| **Lockout Duration** | `LOCKOUT_DURATION_SECONDS` | Integer | `60` | $\ge 10$ seconds | No | Lockout duration after exceeding failed attempts|
| **Dashboard Cache TTL** | `DASHBOARD_CACHE_TTL` | Float | `30.0` | $5.0 \le \text{ttl} \le 300.0$ | No | In-memory aggregate cache time-to-live |
| **Pagination Default** | `PAGINATION_DEFAULT_LIMIT` | Integer | `20` | $1 \le \text{limit} \le 100$ | No | Default page size for directory queries |

---

## 7. Architectural Readiness & Next Steps

This Master Architecture provides the precise framework to systematically execute **Phase 2 (Financial Ledger + Audit Trail)**:
1. Both `ledger_transactions` and `audit_logs` collections already exist in production Firestore.
2. The core service engines (`LedgerService` and `AuditService`) are already implemented.
3. The next phase will connect these verified engines via standard REST endpoints and wire them into the Admin Control Center frontend, completely replacing all mock and static arrays without disrupting any Phase 1 verified logic.

**Awaiting your approval on this architecture blueprint to begin Phase 2.**
