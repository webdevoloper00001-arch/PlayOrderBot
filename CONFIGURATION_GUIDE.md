# PlayOrderBot Configuration Guide
**Architecture Principle:** *Build Once, Configure Anywhere.*

---

## 1. Overview & Philosophy

The PlayOrderBot system is engineered around the principle of total configurability, reusability, and environment isolation. No business limits, currency units, timeout thresholds, or collection namespaces are hardcoded into application business logic. 

The application loads configuration through a single authoritative, thread-safe configuration layer located in `config.py`.

```
┌────────────────────────────────────────────────────────┐
│                   config.AppConfig                     │
│               Authoritative Singleton                  │
├────────────────────────────────────────────────────────┤
│ • Strong Typing (dataclass)                            │
│ • Fail-Closed Validation & Safe Clamping               │
│ • Zero Secret Leakage in Logs                          │
│ • Thread-Safe Singleton Access (get_config)            │
└───────────────▲────────────────────────▲───────────────┘
                │                        │
       Environment Variables      Code Defaults & Constants
```

---

## 2. Configuration Precedence & Layers

The configuration hierarchy resolves settings in strict order:

1. **Environment Variables (`os.environ`)**: Deployment-specific overrides (Render, Cloud Run, Local `.env`).
2. **Server-Side Secret Stores**: Mounted secret files (e.g., `/etc/secrets/google-service-account.json`) or inline JSON credentials (`GOOGLE_SERVICE_ACCOUNT_JSON`).
3. **Application Structured Defaults**: Sensible, production-hardened defaults defined in `AppConfig`.
4. **Code-Level Immutable Invariants**: Non-configurable mathematical/cryptographic constants (e.g., PBKDF2 100,000 iterations, WebAppData HMAC-SHA256, double-entry ledger equations).

---

## 3. Python Configuration API

All modules access configuration via `config.get_config()`. Raw `os.getenv()` calls across domain services are prohibited.

### Basic Usage

```python
from config import get_config

cfg = get_config()

# Currency and business rules
currency = cfg.currency_code             # "BDT"
symbol = cfg.currency_symbol             # "৳"
eligibility_days = cfg.order_eligibility_days  # 60

# Financial limits (in minor paisa units)
min_payout_paisa = cfg.min_payout_bdt_paisa  # 30,000 paisa (300 BDT)
max_payout_paisa = cfg.max_payout_bdt_paisa  # 2,500,000 paisa (25,000 BDT)

# Dynamic Firestore collection resolution
orders_collection = cfg.get_collection("orders")  # e.g. "staging_orders" or "orders"

# Super Admin Authorization check
is_super = cfg.is_super_admin(user_telegram_id)
```

### Hermetic Testing & Lifecycle

In unit tests, the configuration can be mocked, overridden, or reset without polluting process-wide state:

```python
from config import AppConfig, set_config, reset_config

# Set custom config for a specific test
custom_cfg = AppConfig(
    collection_prefix="test_",
    currency_code="USD",
    order_eligibility_days=30,
)
set_config(custom_cfg)

# Tear down and revert to environment-derived singleton
reset_config()
```

---

## 4. Multi-Tenant & Environment Prefixing

To allow multiple environments (e.g. `dev`, `staging`, `prod`) or multiple applications to share a single Google Cloud Firestore database without collision, `FirestoreRepository` and `AppConfig` support dynamic collection namespace prefixes and custom mapping.

### Prefixing via Environment

Setting `FIRESTORE_COLLECTION_PREFIX="staging_"` prefixes all standard collections:
- `orders` → `staging_orders`
- `users` → `staging_users`
- `ledger_transactions` → `staging_ledger_transactions`
- `withdrawals` → `staging_withdrawals`
- `audit_logs` → `staging_audit_logs`

### Custom Mapping

Specific collections can be routed to alternative names without affecting others:

```python
cfg = AppConfig(
    collection_prefix="app1_",
    custom_collection_names={
        "orders": "legacy_play_orders_v1",
        "audit_logs": "centralized_audit_trail",
    }
)
```

---

## 5. Payment Rails Configuration

Supported payment rails are configurable via environment variables:

| Rail Name | Adapter Class | Destination Account Format | Validation Rule |
| :--- | :--- | :--- | :--- |
| `bkash` | `BkashRailAdapter` | Bangladeshi 11-digit mobile number | `^01[3-9]\d{8}$` |
| `nagad` | `NagadRailAdapter` | Bangladeshi 11-digit mobile number | `^01[3-9]\d{8}$` |
| `bank` | `BankRailAdapter` | Bank Account Number | 6 to 34 characters |
| `binance` | `BinanceRailAdapter` | Binance Pay ID or Email | 8-10 digits or valid email |

Rails can be disabled globally by setting `DISABLED_PAYMENT_RAILS="CellFin,bank"` without code modifications.

---

## 6. Mirror Parity Enforcement

PlayOrderBot maintains dual execution runtimes:
1. **Container / VM Runtime:** `app/` and root `config.py`.
2. **Google Cloud Functions Runtime:** `functions/app/` and `functions/config.py`.

Any configuration or code change MUST maintain 100% SHA-256 byte-for-byte mirror parity:

```bash
# Verify parity
python scripts/sync_functions_mirror.py --check

# Synchronize app/ and config.py to functions/
python scripts/sync_functions_mirror.py --sync
```
