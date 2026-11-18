# PlayOrderBot Environment Variables Reference
**Architecture Foundation:** Centralized & Strongly Typed Registry

---

## 1. Core Bot & Platform Variables

| Variable | Type | Default | Validation / Clamp | Sensitivity | Description |
| :--- | :---: | :---: | :---: | :---: | :--- |
| `TELEGRAM_BOT_TOKEN` | String | *Required* | Non-empty | **Critical Secret** | Production Telegram Bot API Token. |
| `TELEGRAM_ADMIN_IDS` | CSV Integers | `""` | Non-negative integers | Low / Config | Comma-separated list of authorized Admin Telegram IDs. |
| `ADMIN_IDS` | CSV Integers | `""` | Non-negative integers | Low / Config | Backward-compatible alias for `TELEGRAM_ADMIN_IDS`. |
| `SUPER_ADMIN_IDS` | CSV Integers | `""` | Non-negative integers | Low / Config | Comma-separated list of Super Admin Telegram IDs. Defaults to `TELEGRAM_ADMIN_IDS` if unset. |
| `DEFAULT_LANGUAGE` | String | `"en"` | `en` or `bn` | Low / Public | Default bot user language. |
| `OFFICIAL_CHANNEL_USERNAME` | String | `@about_udayvaiok` | Must start with `@` | Low / Public | Channel username required for membership verification. |
| `OFFICIAL_CHANNEL_URL` | String | `https://t.me/about_udayvaiok` | Valid HTTPS URL | Low / Public | Telegram invite link for the official channel. |
| `OFFICIAL_CHANNEL_ID` | String | `None` | Telegram Chat ID | Low / Config | Numeric channel chat ID for direct verification. |
| `PORT` | Integer | `8080` | `1..65535` | Low / Config | Port for Webhook, Health, and Admin API server. |
| `BASE_WEBHOOK_URL` | String | `""` | Valid HTTPS URL | Low / Config | Host URL for incoming Telegram Webhook updates. |
| `WEBHOOK_SECRET_TOKEN` | String | `""` | Hex string | **Secret** | Telegram Webhook secret authentication token header. |
| `TELEGRAM_CONNECT_TIMEOUT` | Float | `15.0` | `5.0..60.0` | Low / Config | Connection timeout for Telegram Bot API requests. |
| `TELEGRAM_READ_TIMEOUT` | Float | `20.0` | `5.0..120.0` | Low / Config | Read timeout for Telegram Bot API requests. |
| `TELEGRAM_WRITE_TIMEOUT` | Float | `20.0` | `5.0..120.0` | Low / Config | Write timeout for Telegram Bot API requests. |
| `TELEGRAM_POOL_TIMEOUT` | Float | `10.0` | `1.0..30.0` | Low / Config | Connection pool timeout for Telegram HTTP client. |

---

## 2. Database & Firestore Variables

| Variable | Type | Default | Validation / Clamp | Sensitivity | Description |
| :--- | :---: | :---: | :---: | :---: | :--- |
| `USE_FIRESTORE` | Boolean | `false` | `true/false`, `1/0` | Low / Config | Enables Google Cloud Firestore persistence. |
| `FIREBASE_PROJECT_ID` | String | `playorderbot-a371b` | Valid GCP Project ID | Low / Config | Primary Firebase project identifier. |
| `GOOGLE_CLOUD_PROJECT` | String | `playorderbot-a371b` | Valid GCP Project ID | Low / Config | GCP Project fallback identifier. |
| `FIRESTORE_EMULATOR_HOST` | String | `""` | `host:port` | Low / Local | Host:port when using local Firestore emulator. |
| `FIRESTORE_ALLOW_MOCK` | Boolean | `false` | `true/false`, `1/0` | Low / Dev | Permits in-memory mock fallback in local dev/tests. |
| `FIRESTORE_COLLECTION_PREFIX` | String | `""` | Alphanumeric + `_` | Low / Config | Dynamic namespace prefix applied to all collections (e.g. `staging_`). |
| `GOOGLE_SERVICE_ACCOUNT_JSON` | String | `""` | Valid JSON | **Critical Secret** | Direct JSON string credentials for Google Cloud services. |
| `GOOGLE_SERVICE_ACCOUNT_FILE` | String | `""` | Valid File Path | **Secret** | Filepath to Google Service Account JSON key. |
| `GOOGLE_APPLICATION_CREDENTIALS` | String | `""` | Valid File Path | **Secret** | Standard ADC credential file path fallback. |

---

## 3. Financial & Business Limits

| Variable | Type | Default | Validation / Clamp | Sensitivity | Description |
| :--- | :---: | :---: | :---: | :---: | :--- |
| `DEFAULT_REWARD_BDT_PAISA` | Integer | `6000` | `0..100000` | Low / Business | Standard order reward (60.00 BDT). |
| `MIN_PAYOUT_BDT_PAISA` | Integer | `30000` | `>= 1000` | Low / Business | Minimum withdrawal threshold (300.00 BDT). |
| `MAX_PAYOUT_BDT_PAISA` | Integer | `2500000` | `>= MIN_PAYOUT` | Low / Business | Maximum single payout threshold (25,000.00 BDT). |
| `SYSTEM_CURRENCY_CODE` | String | `"BDT"` | 3-letter ISO code | Low / Config | Platform base currency code. Also accepts `CURRENCY_CODE`. |
| `SYSTEM_CURRENCY_SYMBOL` | String | `"৳"` | Non-empty string | Low / Config | Platform currency display symbol. Also accepts `CURRENCY_SYMBOL`. |
| `ORDER_ELIGIBILITY_DAYS` | Integer | `60` | `1..365` | Low / Business | Google Play order receipt eligibility window in calendar days. |
| `GPC_COUPON_THRESHOLD_USD` | Float | `0.20` | `>= 0.0` | Low / Business | USD price threshold separating GPC orders from Coupon orders. |
| `DEFAULT_USD_BDT_RATE` | Float | `60.0` | `> 0.0` | Low / Business | Fixed internal exchange rate for USD order calculations. |
| `BINANCE_USDT_BDT_RATE` | Float | `129.0` | `> 0.0` | Low / Business | Internal conversion rate for Binance USDT disbursements. |
| `DISABLED_PAYMENT_RAILS` | CSV Strings | `"CellFin"` | Rail names | Low / Business | Comma-separated list of deactivated payment rails. |
| `SUPPORTED_PAYMENT_RAILS` | CSV Strings | `"bKash,Nagad,Bank,Binance"` | Rail names | Low / Business | Whitelist of active payment methods. |

---

## 4. Admin Security & Session Parameters

| Variable | Type | Default | Validation / Clamp | Sensitivity | Description |
| :--- | :---: | :---: | :---: | :---: | :--- |
| `ADMIN_WEBAPP_URL` | String | `""` | Valid HTTPS URL | Low / Config | Hosted URL for the Telegram Admin Mini App frontend. |
| `ADMIN_SESSION_IDLE_TIMEOUT` | Float | `604800` (7 days) | `300..2592000` | Low / Security | Inactivity window before admin session requires re-authentication. |
| `ADMIN_SESSION_ABSOLUTE_CAP` | Float | `7776000` (90 days)| `>= IDLE_TIMEOUT` | Low / Security | Absolute maximum lifetime of an admin authentication token. |
| `ADMIN_PASSWORD_MAX_ATTEMPTS` | Integer | `5` | `1..20` | Low / Security | Maximum failed password attempts before temporary lockout. |
| `ADMIN_PASSWORD_LOCKOUT_SECONDS`| Integer | `60` | `10..3600` | Low / Security | Lockout duration following exhausted password attempts. |
| `ADMIN_NONCE_TTL_SECONDS` | Integer | `300` | `30..3600` | Low / Security | TTL window for replay protection nonces on initData. |
| `ADMIN_NONCE_REGISTRY_CAPACITY` | Integer | `10000` | `100..1000000` | Low / Security | Maximum nonces retained in memory before LRU eviction. |
| `ADMIN_ACCOUNT_REVEAL_RATE_LIMIT`| Integer | `10` | `1..100` | Low / Security | Maximum sensitive account reveals permitted per 5-minute window. |
| `DASHBOARD_CACHE_TTL_SECONDS` | Float | `30.0` | `5.0..300.0` | Low / Perf | Server-side caching duration for expensive financial analytics. |
| `PAGINATION_DEFAULT_LIMIT` | Integer | `20` | `5..100` | Low / Config | Default page size for administrative data tables. |
| `PAGINATION_MAX_LIMIT` | Integer | `100` | `20..500` | Low / Config | Hard maximum record limit per administrative API query. |
| `BROADCAST_RATE_LIMIT_PER_SECOND`| Integer | `25` | `1..50` | Low / Config | Maximum outgoing Telegram broadcast messages per second. |
| `MAINTENANCE_MODE` | Boolean | `false` | `true/false`, `1/0` | Low / Operations | Toggles maintenance banner and freezes bot state mutations. |

---

## 5. Security Invariants (Non-Configurable Constants)

The following parameters are hardcoded code-level cryptographic and mathematical invariants and CANNOT be modified via environment variables:

- **PBKDF2 Iterations:** `100,000` rounds (`hashlib.pbkdf2_hmac("sha256", password, salt, 100_000)`).
- **Password Salt Length:** `32` cryptographic random bytes (`os.urandom(32)`).
- **Session Token Entropy:** `32` cryptographic random bytes (`secrets.token_bytes(32)`).
- **Telegram WebAppData HMAC Key:** `HMAC_SHA256(key=b"WebAppData", message=bot_token)`.
- **Double-Entry Ledger Integrity:** Total Credits $\equiv$ Total Debits $\pm$ System Balance.
- **Minor Currency Units:** 100 paisa per 1 BDT; 100 cents per 1 USD (integer storage).
