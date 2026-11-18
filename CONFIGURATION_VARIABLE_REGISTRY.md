# PlayOrderBot — Configuration Variable Registry

**Philosophy:** Build Once, Configure Anywhere  
**Repository Path:** `C:\Users\UseR\PlayOrderBot`  
**Target Environment:** Cross-Platform (Render Production, Cloud Run, Local Container, Serverless)  
**Author:** Principal System Architect & Quality Assurance Lead (`code-reviewer-agent`)  
**Status:** **AUTHORITATIVE VARIABLE REGISTRY (READ-ONLY SPECIFICATION)**  
**Reference Report:** [ARCHITECTURE_REVIEW_REPORT.md](file:///C:/Users/UseR/PlayOrderBot/ARCHITECTURE_REVIEW_REPORT.md)

---

## Centralized Configuration Architecture

The PlayOrderBot ecosystem utilizes a **3-tier hierarchical configuration model**:

$$\text{Tier 2: Runtime Database Overlays (SettingsService)} \gg \text{Tier 1: OS Environment Variables (.env)} \gg \text{Tier 0: Built-in Defaults (config.py)}$$

1. **Tier 0 — Strict Secrets & Infrastructure (Host Environment):** Credentials, private keys, database connection strings, server port, and webhook secrets. Never stored in source control.
2. **Tier 1 — Deployment & Integration Settings (File / Env Defaults):** Timeout policies, Google Play package names, collection prefixes, and base URLs.
3. **Tier 2 — Dynamic Business Overlays (Firestore `settings`):** Operational rules editable by authorized Super Admins via the Admin Panel without restarting the bot or web server.

---

## Authoritative Master Variable Registry

| Variable Name | Env / Settings Key | Data Type | Default Value | Required? | Secret? | Validation Rules | Consuming Modules | Scope & Purpose |
|---|---|---|---|:---:|:---:|---|---|---|
| **Bot Token** | `TELEGRAM_BOT_TOKEN` | String | *None* | **YES** | **YES** | Format: `^\d+:[A-Za-z0-9_-]{35,}$` | Telegram Bot, Admin Auth (MFA DM), Keyboards | Core Telegram Bot API authentication token. |
| **Super Admin IDs** | `SUPER_ADMIN_IDS` / `ADMIN_IDS` | List[int] | `[]` | Optional | No | Comma-separated positive integers ($\ge 1$) | RBAC, Admin API, Keyboards | Grants unrestricted Super Admin access to Admin Panel and Telegram commands. |
| **Server Port** | `PORT` | Integer | `8080` | Optional | No | $1024 \le \text{port} \le 65535$ | Server Runner, Health Check | Local HTTP listener port for Webhook and Admin API. |
| **Firestore Switch** | `USE_FIRESTORE` / `ENABLE_FIRESTORE` | Boolean | `true` | Optional | No | `"true"`, `"false"`, `"1"`, `"0"` | Persistence Layer, Repository | Switches between Cloud Firestore and SQLite fallback. |
| **Firebase Project ID** | `FIREBASE_PROJECT_ID` | String | `playorderbot-a371b`| Optional | No | Valid GCP Project ID string | Persistence Layer, Admin API | Target Cloud Firestore project identifier. |
| **Firestore Emulator Host**| `FIRESTORE_EMULATOR_HOST` | String | `None` | Optional | No | `host:port` string | Local Test Harness, CI/CD | Reroutes Firestore calls to local emulator. |
| **Allow Mock Fallback**| `FIRESTORE_ALLOW_MOCK` | Boolean | `false` | Optional | No | `"true"`, `"false"`, `"1"`, `"0"` | Repository, Test Suite | Permits in-memory mock repo when Firestore is unreachable. |
| **Collection Prefix** | `FIRESTORE_COLLECTION_PREFIX` | String | `""` | Optional | No | Alphanumeric with optional trailing `_` | Repository, All Services | Dynamic collection namespace prefix for multi-tenant bots. |
| **Google Service Account JSON** | `GOOGLE_SERVICE_ACCOUNT_JSON` | String (JSON) | *None* | Optional* | **YES** | Valid JSON containing `client_email` & `private_key` | Order Verification, Cloud Firestore | Service account JSON string for Render production secrets. |
| **Google Service Account File** | `GOOGLE_SERVICE_ACCOUNT_FILE` / `GOOGLE_APPLICATION_CREDENTIALS` | String (Path) | `secrets/google-service-account.json` | Optional* | **YES** | Valid existing filesystem path | Order Verification, Cloud Firestore | Secret file path fallback for local dev or Render mount. |
| **Webhook Mode Switch**| `WEBHOOK_MODE` | Boolean | `false` | Optional | No | `"true"`, `"false"`, `"1"`, `"0"` | Webhook Runner, Bot Main | Switches bot between HTTP Webhook and long polling. |
| **Telegram Webhook Secret** | `TELEGRAM_WEBHOOK_SECRET` / `WEBHOOK_SECRET_TOKEN` | String | `""` | Optional | **YES** | Length $\ge 16$ characters if enabled | Webhook Runner, Security Guard | Validates `X-Telegram-Bot-Api-Secret-Token` on updates. |
| **Webhook Lock Lease** | `WEBHOOK_LEASE_SECONDS` | Integer | `65` | Optional | No | $15 \le \text{lease} \le 600$ seconds | Webhook Runner, Distributed Lock | Lease duration for preventing duplicate webhook handling. |
| **Admin Mini App URL** | `ADMIN_WEBAPP_URL` / `ADMIN_MINI_APP_URL` | String (URL) | `None` | Optional | No | Valid HTTPS URL (no userinfo/credentials) | Keyboards, Common Handlers | URL bound to Telegram chat menu button for Admin Panel. |
| **Admin Web Dist Directory** | `ADMIN_WEB_DIST_DIR` | String (Path) | `web/dist` | Optional | No | Valid filesystem directory path | HTTP Server, Static Asset Server | Path to compiled React Vite production SPA assets. |
| **Default Reward (Minor)** | `default_reward_bdt_paisa` / `DEFAULT_REWARD_BDT_PAISA` | Integer | `6000` (৳60) | Optional | No | Integer $\ge 100$ paisa (৳1.00) | Orders, Ledger, User Service | Reward credited to user balance upon order approval. |
| **Minimum Payout (Minor)** | `min_payout_bdt_paisa` / `MIN_PAYOUT_BDT_PAISA` | Integer | `30000` (৳300)| Optional | No | Integer $\ge 1000$ paisa (৳10.00) | Withdrawals, Settings, Handlers | Minimum allowed user balance for withdrawal requests. |
| **Maximum Payout (Minor)** | `max_payout_bdt_paisa` / `MAX_PAYOUT_BDT_PAISA` | Integer | `2500000` (৳25k)| Optional | No | Integer $\ge \text{min\_payout}$ | Withdrawals, Settings, Handlers | Maximum allowed single withdrawal payout amount. |
| **Currency Code** | `currency_code` / `SYSTEM_CURRENCY_CODE` | String | `"BDT"` | Optional | No | 3-letter ISO 4217 currency code | Ledger, Payouts, Reports, UI | System primary operating currency identifier. |
| **Currency Symbol** | `currency_symbol` / `SYSTEM_CURRENCY_SYMBOL` | String | `"৳"` | Optional | No | Unicode symbol string ($\le 4$ chars) | Messages, Keyboards, Admin UI | Display symbol prepended to monetary amounts. |
| **Order Eligibility Window**| `order_eligibility_days` / `ORDER_ELIGIBILITY_DAYS` | Integer | `60` | Optional | No | Integer $1 \le \text{days} \le 365$ | Orders, Admin API, Dashboard | Maximum elapsed days allowed for receipt purchase date. |
| **GPC Price Threshold**| `gpc_coupon_threshold_usd` / `GPC_COUPON_THRESHOLD_USD` | Float | `0.20` | Optional | No | Float $\ge 0.0$ USD | Order Service, GPC Classifier | SKU price boundary distinguishing GPC from Coupon. |
| **USD/BDT Exchange Rate**| `default_usd_bdt_rate` / `DEFAULT_USD_BDT_RATE` | Float | `60.0` | Optional | No | Float $> 0.0$ | Orders, Financial Reporting | Conversion multiplier for USD purchase receipts. |
| **USDT/BDT Exchange Rate**| `binance_usdt_bdt_rate` / `BINANCE_USDT_BDT_RATE` | Float | `129.0` | Optional | No | Float $> 0.0$ | Withdrawals, User Handlers | Conversion rate applied for Binance crypto payouts. |
| **Google Play Auto-Verify**| `google_play_auto_verify` / `GOOGLE_PLAY_AUTO_VERIFY` | Boolean | `true` | Optional | No | `"true"`, `"false"`, `"1"`, `"0"` | Orders, Google Play Service | Enables automated server-to-server receipt checks. |
| **Owned Package Names**| `GOOGLE_PLAY_OWNED_PACKAGES` | Set[str] | `com.imagefiletoolkit.image_file_toolkit` | Optional | No | Comma-separated Java package identifiers | Orders, Google Play Service | Whitelisted Android app package names. |
| **Allowed Product SKUs**| `GOOGLE_PLAY_ALLOWED_SKUS` | Set[str] | `""` (All) | Optional | No | Comma-separated SKU strings | Orders, Google Play Service | Optional whitelist of permitted in-app product IDs. |
| **Official Channel User**| `official_channel_username` / `OFFICIAL_CHANNEL_USERNAME` | String | `@about_udayvaiok` | Optional | No | Valid `@username` or Telegram channel ID | Channel Guard, Messages | Telegram channel users must join before using bot. |
| **Official Channel URL** | `official_channel_url` / `OFFICIAL_CHANNEL_URL` | String (URL) | `https://t.me/about_udayvaiok` | Optional | No | Valid HTTPS Telegram channel link | Keyboards, Welcome Messages | Direct link presented on channel join gate. |
| **Official Channel ID** | `official_channel_id` / `OFFICIAL_CHANNEL_ID` | String | `None` | Optional | No | Numeric Telegram channel ID string | Channel Guard, Bot API | Numeric chat identifier used for `get_chat_member`. |
| **Default Language** | `default_language` / `DEFAULT_LANGUAGE` | String | `"bn"` | Optional | No | `"bn"` (Bengali) or `"en"` (English) | Localization, Welcome Handler | Fallback language for users with unspecified locale. |
| **Disabled Payment Rails**| `disabled_payment_rails` | Set[str] | `["CellFin"]` | Optional | No | Array/Set of rail names | Payout Service, Admin UI | Payment rails temporarily or permanently suspended. |
| **Supported Payment Rails**| `supported_payment_rails` | Set[str] | `["bKash", "Nagad", "Bank", "Binance"]` | Optional | No | Array/Set of rail names | Payout Service, Admin UI | Authorized active payment rails in the system. |
| **Maintenance Mode** | `maintenance_mode` / `MAINTENANCE_MODE` | Boolean | `false` | Optional | No | `"true"`, `"false"`, `"1"`, `"0"` | Middleware, Handlers, Admin UI | Globally pauses new order submissions and payouts. |
| **Session Idle Timeout** | `session_idle_timeout_seconds` / `SESSION_IDLE_TIMEOUT` | Float | `604800.0` (7d)| Optional | No | Float $\ge 300.0$ seconds | Admin API, Session Security | Revokes inactive admin session tokens. |
| **Session Absolute Cap** | `session_absolute_cap_seconds` / `SESSION_ABSOLUTE_CAP` | Float | `7776000.0` (90d)| Optional | No | Float $\ge \text{idle\_timeout}$ | Admin API, Session Security | Hard maximum lifespan for admin session tokens. |
| **Password Max Attempts**| `password_max_attempts` / `LOCKOUT_MAX_ATTEMPTS` | Integer | `5` | Optional | No | Integer $3 \le \text{attempts} \le 20$ | Admin Password Service | Threshold of consecutive failures before lockout. |
| **Password Lockout Time**| `password_lockout_seconds` / `LOCKOUT_DURATION_SECONDS` | Integer | `60` | Optional | No | Integer $\ge 10$ seconds | Admin Password Service | Cooldown duration for second-layer password entry. |
| **Account Reveal Rate Limit**| `reveal_rate_limit_capacity` | Integer | `30` | Optional | No | Integer $5 \le \text{capacity} \le 200$ | Admin API, Withdrawals | Max unmasked account reveals permitted per 60s window. |
| **Dashboard Cache TTL** | `dashboard_cache_ttl_seconds` / `DASHBOARD_CACHE_TTL` | Float | `30.0` | Optional | No | Float $5.0 \le \text{ttl} \le 300.0$ | Dashboard Service, Admin API | In-memory cache validity for dashboard KPI aggregates. |
| **Pagination Default Limit**| `pagination_default_limit` | Integer | `20` | Optional | No | Integer $1 \le \text{limit} \le 100$ | Admin API, All List Endpoints | Default page size for directory queries. |
| **Pagination Max Limit** | `pagination_max_limit` | Integer | `100` | Optional | No | Integer $\ge \text{default\_limit}$ | Admin API, All List Endpoints | Hard ceiling on requested page size. |
| **Broadcast Rate Limit** | `broadcast_rate_limit_per_sec` | Integer | `25` | Optional | No | Integer $1 \le \text{rate} \le 30$ msg/s | Broadcast Service, Bot API | Rate limit conforming to Telegram Bot broadcast rules. |

*\*Note: Either `GOOGLE_SERVICE_ACCOUNT_JSON` or `GOOGLE_SERVICE_ACCOUNT_FILE` is required if automated Google Play verification or production Firestore ADC is active.*

---

## Secret Management Rules

1. **Zero Secret Leakage in Frontend:**  
   Frontend Admin Panel SPAs (`web/src/`) must never receive `bot_token`, service account private keys, webhook secrets, or salt hashes. Endpoints exposing system settings (`GET /api/admin/settings` and `GET /api/admin/config`) must filter out sensitive keys.
2. **Zero Plaintext Secrets in Audit Trail:**  
   When updating settings, `AuditService` logs must record modified keys and value hashes, never raw private keys or credentials.
3. **Safe Diagnostics:**  
   Health check endpoints (`/health`) report only configuration source status (e.g. `"credential_source": "JSON environment variable"`), never the credentials themselves.
