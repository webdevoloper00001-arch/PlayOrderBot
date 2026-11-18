# PlayOrderBot Architecture Foundation Guide
**Core Principle:** *Build Once, Configure Anywhere.*

---

## 1. Architectural Vision & Layering

PlayOrderBot is engineered as a reusable, modular core that isolates platform-agnostic business logic from concrete integration targets (Telegram, Google Cloud Firestore, MFS Payment Rails). This design allows the core platform to power future bots, mobile backends, and administrative systems without rewriting logic.

### Layered Architecture Diagram

```mermaid
flowchart TD
    subgraph L5 ["Layer 5: Presentation & Delivery"]
        TelegramBot["Telegram Bot Handlers (PTB v20)"]
        AdminMiniApp["Admin Mini App (React + Vite)"]
        HealthAPI["Health & Monitoring Endpoints"]
    end

    subgraph L4 ["Layer 4: Integration Adapters (app/common)"]
        IDAdapters["IIdentityProvider (Telegram, Discord, Web)"]
        NotifyAdapters["INotificationDispatcher (Telegram, SMS, Email)"]
        PaymentAdapters["IPaymentRailAdapter (bKash, Nagad, Bank, Binance)"]
        OrderAdapters["IOrderVerifier (Google Play GPA, Apple, Stripe)"]
    end

    subgraph L3 ["Layer 3: Core Domain Services"]
        OrderSvc["Order Processing Service"]
        PayoutSvc["Withdrawal & Payout Service"]
        LedgerSvc["Double-Entry Financial Ledger Engine"]
        AuditSvc["Audit Trail & Governance Engine"]
        AdminAuthSvc["Admin Auth & Session Engine"]
    end

    subgraph L2 ["Layer 2: Database Abstraction & Persistence"]
        PrefixedClient["_PrefixedFirestoreClient (Proxy)"]
        Repo["FirestoreRepository (Dynamic Resolver)"]
        SQLiteFallback["SQLite Memory/Disk Fallback"]
    end

    subgraph L0 ["Layer 0: Authoritative Configuration"]
        AppConfig["AppConfig Singleton (config.py)"]
        Env["Environment & Secrets"]
    end

    L5 --> L4
    L4 --> L3
    L3 --> L2
    L2 --> L0
    L3 --> L0
    L5 --> L0
```

---

## 2. Standard Interface Protocols (`app/common/interfaces.py`)

All cross-boundary external integrations are governed by Python `typing.Protocol` interfaces with `@runtime_checkable` enforcement.

### 2.1 Identity Provider (`IIdentityProvider`)

Decouples internal user representations from Telegram-specific numeric IDs.

```python
@runtime_checkable
class IIdentityProvider(Protocol):
    def parse_actor_id(self, raw_id: Union[str, int]) -> Tuple[str, str]: ...
    def format_actor_id(self, provider: str, native_id: Union[str, int]) -> str: ...
    def format_mention(self, actor_id: str, display_name: Optional[str] = None) -> str: ...
    def get_user_identity(self, actor_id: str) -> Optional[Dict[str, Any]]: ...
```

- **Canonical Format:** `<provider>:<native_id>` (e.g. `telegram:12345678`, `web:admin_alice`).
- **Default Adapter:** `TelegramIdentityProvider`.

### 2.2 Notification Dispatcher (`INotificationDispatcher`)

Abstracts message delivery and broadcasting across chat platforms and communication channels.

```python
@runtime_checkable
class INotificationDispatcher(Protocol):
    def send_notification(self, recipient_id: str, message: str, **kwargs) -> bool: ...
    def broadcast(self, recipient_ids: List[str], message: str, **kwargs) -> Dict[str, Any]: ...
```

- **Default Adapter:** `TelegramNotificationDispatcher`.

### 2.3 Payment Rail Adapter (`IPaymentRailAdapter`)

Provides validation, masking, and formatting across diverse financial settlement methods.

```python
@runtime_checkable
class IPaymentRailAdapter(Protocol):
    @property
    def rail_name(self) -> str: ...
    @property
    def display_name(self) -> str: ...
    def validate_account(self, account_number: str) -> Tuple[bool, Optional[str]]: ...
    def mask_account(self, account_number: str) -> str: ...
    def format_amount(self, amount_minor: int, currency: str = "BDT") -> str: ...
```

- **Included Adapters:**
  - `BkashRailAdapter`: Validates 11-digit `01[3-9]...`, masks `017****5678`.
  - `NagadRailAdapter`: Validates 11-digit `01[3-9]...`, masks `018****5678`.
  - `BankRailAdapter`: Validates length 6-34 chars, masks all but last 4 (`***5678`).
  - `BinanceRailAdapter`: Validates Binance Pay ID (8-10 digits) or Email, masks accordingly.
- **Factory:** `get_payment_rail_adapter(rail_name: str) -> Optional[IPaymentRailAdapter]`.

### 2.4 Order Verifier (`IOrderVerifier`)

Decouples purchase order ingestion and verification from specific store implementations.

```python
@runtime_checkable
class IOrderVerifier(Protocol):
    def verify_order(self, order_payload: Dict[str, Any]) -> Tuple[bool, Optional[str], Optional[Dict[str, Any]]]: ...
```

- **Default Adapter:** `GooglePlayOrderVerifier` (validates `GPA.xxxx-xxxx-xxxx-xxxxx`, purchase tokens, and package names).

---

## 3. Dynamic Collection Resolver & Proxy Pattern

To eliminate hardcoded database collection references without rewriting 89 direct Firestore `.collection(...)` calls across legacy services, `FirestoreRepository` implements the **Transparent Proxy Pattern**:

```
repo.client.collection("orders")
             │
             ▼
[_PrefixedFirestoreClient.collection]
             │
             ▼ Intercepts & Resolves via get_collection_name()
             │
             ▼
[Native FirestoreClient.collection("staging_orders")]
```

### Resolver Rules:
1. If `custom_collection_names` defines an override for `base_name`, that name is used.
2. If `collection_prefix` is configured (e.g. `staging_`), returns `f"{prefix}{base_name}"`.
3. Otherwise, returns `base_name` (100% backward-compatible with production data).

---

## 4. Canonical Identity Abstraction

Legacy modules historically used `user_id: int` or `actor_telegram_id: int`. Foundation Alignment upgrades these to canonical strings (`actor_id`, `account_id`) while preserving complete backward compatibility:

1. **Audit Service (`AuditService.log`):**
   - Accepts `actor_telegram_id: Optional[int] = None` and `actor_id: Optional[str] = None`.
   - Populates both `actor_id` (`"telegram:12345"`) and `actor_telegram_id` (`12345`).
   - Legacy callers passing only `actor_telegram_id` continue working unchanged.

2. **Ledger Service (`LedgerService.append_entry`):**
   - Accepts `user_id: int` and `account_id: Optional[str] = None`.
   - Populates both `account_id` (`"telegram:12345"`) and `user_id` (`12345`).
   - Enables multi-account ledgers, sub-accounts, and non-Telegram identities in future phases.

---

## 5. Dual Runtime Mirror Synchronization

PlayOrderBot runs on both containerized servers (`app/`) and Google Cloud Functions (`functions/app/`). The dedicated CLI synchronization script `scripts/sync_functions_mirror.py` prevents drift:

| Command | Action | Parity Assurance |
| :--- | :--- | :--- |
| `python scripts/sync_functions_mirror.py --check` | Compares all 31 files and `config.py` | Exits 0 if identical; exits 1 on mismatch |
| `python scripts/sync_functions_mirror.py --sync` | Copies changed/new files to mirror | Restores 100% SHA-256 parity |
| `python -m unittest tests/test_mirror_parity.py` | Automated CI/test suite verification | Guarantees zero code drift across builds |
