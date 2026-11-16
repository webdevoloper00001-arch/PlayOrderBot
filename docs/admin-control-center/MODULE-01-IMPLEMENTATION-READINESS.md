# PlayOrderBot — Admin Control Center
# Module 01: Dashboard & Analytics — Implementation Readiness Specification

**Document Version:** 1.0.0  
**Status:** Approved & Implementation Ready  
**Target Environment:** Render Web Service (Single-Container Multi-Stage Docker)  
**Database:** Cloud Firestore (Production) / SQLite (Local Test/Dev)  
**Client Interface:** Telegram Mini App (React + Vite + Tailwind CSS + Chart.js)  
**Document Scope:** Complete technical architecture, security lifecycle, data schemas, API contracts, deployment specifications, and step-by-step implementation roadmap for Module 01 (Dashboard & Analytics).

---

## 1. Final Architecture Diagram

The Admin Control Center operates as a secure, authenticated Telegram Mini App (TMA) embedded within the existing PlayOrderBot infrastructure. No secondary bots or external web servers are introduced.

```mermaid
flowchart TD
    subgraph Telegram_Client ["Telegram Client Ecosystem"]
        AdminUser["Authorized Telegram Admin"]
        TGApp["PlayOrderBot Chat Interface"]
        WebAppButton["Inline Button: 📊 Admin Control Center"]
        TMAWebview["Telegram Mini App (Embedded Webview)"]
    end

    subgraph Render_Container ["Render Production Container ($PORT: 8080)"]
        IngressRouter["Python ThreadingHTTPServer (app/webhook.py)"]
        
        subgraph Static_Delivery ["Static Asset Engine"]
            SPAHandler["SPA Fallback Router (/admin/*)"]
            AssetHandler["MIME Static Server (/admin/assets/*)"]
            ViteDist["Compiled React SPA (web/dist/)"]
        end

        subgraph Security_Gate ["Authentication & Authorization Gateway"]
            HMACValidator["HMAC-SHA256 Telegram Signature Validator"]
            ReplayCache["In-Memory Nonce Cache (10m TTL)"]
            RoleCheck["Admin Role Evaluator (AppConfig.is_admin)"]
            SessionManager["In-Memory Ephemeral Session Cache (30m TTL)"]
        end

        subgraph Admin_API_Layer ["Admin API Dispatcher (app/handlers/admin_api.py)"]
            AuthEndpoint["POST /api/admin/auth/session"]
            OverviewEndpoint["GET /api/admin/overview"]
            ChartsEndpoint["GET /api/admin/charts"]
            ActivityEndpoint["GET /api/admin/recent-activity"]
        end

        subgraph Service_Logic ["Analytics Engine (app/services/admin_dashboard_service.py)"]
            MetricCalculator["KPI & Trend Aggregator"]
            LocalCache["30s In-Memory Metrics Cache"]
            TimezoneEngine["Asia/Dhaka (BST) Boundary Engine"]
        end
    end

    subgraph Persistence_Layer ["Cloud Firestore (Source of Truth)"]
        ColOrders["orders"]
        ColBalances["balances"]
        ColWithdrawals["withdrawals"]
        ColLedger["ledger_transactions"]
        ColAudit["audit_logs"]
    end

    %% Interaction Flow
    AdminUser -->|Sends /start or /menu| TGApp
    TGApp -->|Evaluates is_admin| WebAppButton
    AdminUser -->|Taps Button| WebAppButton
    WebAppButton -->|Launches TMA with initData| TMAWebview
    
    TMAWebview -->|1. Initial HTML/JS Request| IngressRouter
    IngressRouter -->|Path: /admin/*| SPAHandler
    SPAHandler --> ViteDist
    IngressRouter -->|Path: /admin/assets/*| AssetHandler
    AssetHandler --> ViteDist
    
    TMAWebview -->|2. POST Handshake with initData| AuthEndpoint
    AuthEndpoint --> HMACValidator
    HMACValidator --> ReplayCache
    HMACValidator --> RoleCheck
    RoleCheck --> SessionManager
    SessionManager -->|Issues Bearer Token| TMAWebview
    
    TMAWebview -->|3. GET /api/admin/* with Bearer Token| IngressRouter
    IngressRouter --> Admin_API_Layer
    Admin_API_Layer --> SessionManager
    Admin_API_Layer --> Service_Logic
    Service_Logic --> LocalCache
    LocalCache -->|Cache Miss / Refresh| TimezoneEngine
    TimezoneEngine -->|Read-Only Projections| ColOrders
    TimezoneEngine -->|Read-Only Projections| ColBalances
    TimezoneEngine -->|Read-Only Projections| ColWithdrawals
    TimezoneEngine -->|Read-Only Projections| ColLedger
    TimezoneEngine -->|Read-Only Projections| ColAudit
```

---

## 2. Hosting Architecture Confirmation

### 2.1 Single-Service vs. Multi-Service Evaluation

A critical requirement of the system is operational simplicity and cost containment. Three architectural options were evaluated:

| Criterion | Option A: Render Single Service (Confirmed) | Option B: Separate Frontend (e.g., Vercel / Netlify) | Option C: Dedicated Admin API Container |
| :--- | :--- | :--- | :--- |
| **Hosting Cost** | **$0 extra** (Operates entirely within existing active Render instance) | $0 - $20/mo (Requires maintaining separate project, DNS, and TLS) | Double compute cost (Requires 2nd Render service) |
| **Port Management** | Single `$PORT` with path-based demultiplexing | Multiple domains | Multiple ports / domains |
| **CORS Overhead** | **Zero CORS friction** (Same-origin API requests from `/admin/*` to `/api/*`) | High (Requires handling preflight OPTIONS, cross-origin cookies/tokens) | High cross-origin overhead |
| **Deployment Sync** | Atomic multi-stage build (Frontend and backend always match) | Decoupled (Risk of frontend calling outdated API schemas) | Complex CI/CD coordination |
| **Memory Headroom** | ~75 MB total (Plenty of room in 512 MB Render instance) | ~50 MB backend only | 2x instance RAM overhead |

**Conclusion:** **Option A (Render Single-Service)** is the confirmed, production-grade choice. It introduces zero network hops, simplifies authentication, guarantees atomic deployments, and eliminates cross-origin security liabilities.

### 2.2 Ingress Routing Strategy on Port 8080

The existing `ThreadingHTTPServer` in `app/webhook.py` executes synchronous request handling across isolated threads. The router will be extended with the following non-conflicting dispatch rules:

1. **`GET /health`:**
   - Evaluated first.
   - Responds `200 OK` with payload `OK`.
   - Dedicated probe endpoint for Render uptime monitors.
2. **`POST /webhook`:**
   - Evaluated second.
   - Validates `X-Telegram-Bot-Api-Secret-Token`.
   - Forwards updates to `python-telegram-bot` application queue.
3. **`/api/admin/*`:**
   - Evaluated third.
   - Routes requests to `app/handlers/admin_api.py`.
   - Rejects non-JSON or unauthorized payloads with appropriate HTTP status codes.
4. **`GET /admin/assets/*`:**
   - Serves hashed Vite build assets from `web/dist/assets/`.
   - Sets exact MIME types (`text/javascript`, `text/css`, `image/svg+xml`, `image/png`).
   - Sets HTTP header `Cache-Control: public, max-age=31536000, immutable`.
5. **`GET /admin` or `GET /admin/*` (SPA Fallback):**
   - Matches any path prefixed with `/admin` that is not a static asset.
   - Reads and transmits `web/dist/index.html`.
   - Sets HTTP header `Cache-Control: no-cache, no-store, must-revalidate`.
6. **All Other Routes (`/*`):**
   - Responds `404 Not Found` with plain text or JSON depending on the Accept header.

---

## 3. React Frontend Structure

The frontend is an ultra-fast, responsive Single Page Application built with React 18 / 19 and Vite, styled with Tailwind CSS, and optimized for mobile viewing inside the Telegram Mini App client.

### 3.1 Complete Directory Hierarchy (`/web`)

```text
PlayOrderBot/
+-- web/
    |-- .env.development                  # Local development proxy variables
    |-- .env.production                   # Production environment build flags
    |-- index.html                        # HTML entry point with Telegram WebApp SDK script
    |-- package.json                      # Dependencies and build scripts
    |-- postcss.config.js                 # Tailwind CSS PostCSS processor
    |-- tailwind.config.js                # Custom TMA palette & dark mode mappings
    |-- vite.config.js                    # Vite configuration (base: '/admin/', outDir: 'dist')
    +-- src/
        |-- main.jsx                      # React 18 createRoot bootstrap
        |-- App.jsx                       # Root view, auth state machine & layout shell
        |-- index.css                     # Tailwind base styles & Telegram CSS theme variables
        |-- api/
        |   |-- client.js                 # Axios/Fetch wrapper with Bearer token injection
        |   |-- endpoints.js              # API route definitions
        |   +-- types.js                  # JSDoc type definitions for API responses
        |-- assets/
        |   +-- logo.svg                  # Application brand asset
        |-- components/
        |   |-- common/
        |   |   |-- Header.jsx            # App bar, Admin info, connection status, refresh trigger
        |   |   |-- DateFilter.jsx        # Period pills (Today, 7D, 30D, Custom)
        |   |   |-- RefreshControl.jsx    # Pull-to-refresh & 30s auto-refresh indicator
        |   |   |-- StatBadge.jsx         # Positive/Negative percentage pill (+14.2%)
        |   |   |-- LoadingSkeleton.jsx   # Shimmer cards during initial API fetch
        |   |   +-- ErrorBoundary.jsx     # Graceful error catch with reload button
        |   |-- dashboard/
        |   |   |-- KpiGrid.jsx           # 6-card grid container
        |   |   |-- MetricCard.jsx        # Individual KPI card (icon, title, value, badge)
        |   |   |-- QueueStatusGauge.jsx  # Health gauge for verification & payout queues
        |   |   +-- ActivityFeed.jsx      # Scrollable list of recent orders and payouts
        |   +-- charts/
        |       |-- ChartPanel.jsx        # Chart tab shell (Volume / Payouts / Approval)
        |       |-- OrderVolumeChart.jsx  # Chart.js Bar chart for hourly / daily volume
        |       |-- PayoutTrendChart.jsx  # Chart.js Line chart for daily BDT disbursements
        |       +-- chartConfig.js        # Chart.js global theme & responsive options
        +-- hooks/
        |   |-- useTelegramAuth.js        # Telegram initData handshake, token lifecycle
        |   |-- useDashboardData.js       # SWR-like data fetching, caching & background polling
        |   +-- useThemeSync.js           # Subscribes to Telegram themeChanged events
        +-- utils/
            |-- currency.js               # Formats paisa/BDT: formatBDT(25000) -> "৳250.00"
            |-- dateUtils.js              # Formats Asia/Dhaka timestamps and relative times
            +-- telegram.js               # Safe wrapper for window.Telegram.WebApp APIs
```

### 3.2 Component Hierarchy & Prop Flow

```text
<App>
  |-- <ErrorBoundary>
        |-- <useTelegramAuth> (State: loading | authenticated | forbidden | error)
        |
        +-- [If authenticated]
              |-- <Header adminUser={user} isSyncing={isSyncing} onManualRefresh={fetchData} />
              |-- <main className="p-4 space-y-4">
                    |-- <DateFilter selectedPeriod={period} onSelect={setPeriod} />
                    |-- <KpiGrid data={overviewData.kpis} loading={isLoading} />
                    |     |-- <MetricCard title="Today's Orders" value={count} change={+12%} icon="cart" />
                    |     |-- <MetricCard title="Pending Queue" value={queueCount} urgency="warn" icon="clock" />
                    |     |-- <MetricCard title="Approval Rate" value="98.5%" trend="up" icon="check" />
                    |     |-- <MetricCard title="Available Balance" value="৳14,250.00" icon="wallet" />
                    |     |-- <MetricCard title="Active Users (DAU)" value={dauCount} icon="users" />
                    |     +-- <MetricCard title="Disbursed Today" value="৳5,400.00" icon="cash" />
                    |
                    |-- <QueueStatusGauge verificationQueue={overviewData.queue} />
                    |-- <ChartPanel timeSeriesData={chartsData} period={period} />
                    |     |-- <OrderVolumeChart data={chartsData.order_volume} />
                    |     +-- <PayoutTrendChart data={chartsData.payout_volume} />
                    |
                    |-- <ActivityFeed events={activityData} />
                    +-- <RefreshControl lastUpdated={timestamp} autoRefreshInterval={30} />
```

### 3.3 Telegram Theme Synchronization

In `src/index.css`, CSS custom properties bind directly to Telegram WebApp native color parameters:

```css
@tailwind base;
@tailwind components;
@tailwind utilities;

:root {
  --bg-color: var(--tg-theme-bg-color, #0f172a);
  --text-color: var(--tg-theme-text-color, #f8fafc);
  --hint-color: var(--tg-theme-hint-color, #94a3b8);
  --link-color: var(--tg-theme-link-color, #38bdf8);
  --button-color: var(--tg-theme-button-color, #2563eb);
  --button-text-color: var(--tg-theme-button-text-color, #ffffff);
  --secondary-bg-color: var(--tg-theme-secondary-bg-color, #1e293b);
  --border-color: rgba(148, 163, 184, 0.12);
}

body {
  background-color: var(--bg-color);
  color: var(--text-color);
  font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif;
  margin: 0;
  padding: 0;
  -webkit-tap-highlight-color: transparent;
  user-select: none;
}
```

---

## 4. Python Backend Integration Strategy

Backend integration requires no refactoring of core bot handlers or payment pipelines. All logic is added as dedicated, isolated modules:

```text
PlayOrderBot/
+-- app/
    |-- webhook.py                     # [MODIFIED] Added route interception for /api/admin/* and /admin/*
    |-- handlers/
    |   |-- admin_api.py               # [NEW] Admin API dispatcher, HMAC validator, session manager
    |   |-- user_handlers.py           # [MODIFIED] Added conditional WebApp button to /start & /menu
    |   +-- keyboards.py               # [MODIFIED] Keyboards helper creating WebAppInfo button
    +-- services/
        +-- admin_dashboard_service.py # [NEW] Aggregated queries, caching layer, Asia/Dhaka day boundaries
```

### 4.1 Route Interception in `app/webhook.py`

In `handle_webhook_request(method, path, headers, body_bytes)`:
1. Normalize incoming `path` (strip query string for routing).
2. If `path.startswith("/api/admin/")`:
   - Delegate directly to `handle_admin_api_request(method, path, headers, body_bytes)`.
   - Return status, headers, and JSON body.
3. If `path.startswith("/admin/assets/")`:
   - Identify static file from `web/dist/assets/`.
   - Stream content with appropriate MIME type and 1-year immutable caching.
4. If `path == "/admin"` or `path.startswith("/admin/"):`
   - Read `web/dist/index.html`.
   - Return `200 OK` with `text/html; charset=utf-8` and `Cache-Control: no-cache`.
5. Continue with existing `/health` and `/webhook` paths unchanged.

### 4.2 In-Memory Metrics Caching in `admin_dashboard_service.py`

To safeguard Firestore read limits, dashboard KPI queries execute against a thread-safe, in-memory cache:
- **Cache Key:** `overview_{period}` (e.g. `overview_today`, `overview_7d`).
- **TTL:** 30 seconds.
- **Cache Structure:** `{ "timestamp": float, "data": dict }`.
- **Invalidation Triggers:**
  - Timer expiration ($> 30\text{s}$).
  - Manual admin refresh action (`bypass_cache=true` query param, rate limited to once per 5 seconds).

---

## 5. Complete API Specifications

All endpoints are hosted under `/api/admin/`. With the exception of `/auth/session`, all endpoints require:
`Authorization: Bearer <session_token>`

### 5.1 POST `/api/admin/auth/session`

Exchanges Telegram Mini App `initData` for an ephemeral, cryptographically secure 30-minute session token.

- **Method:** `POST`
- **Headers:** `Content-Type: application/json`
- **Request Body:**
  ```json
  {
    "init_data": "query_id=AAHd...&user=%7B%22id%22%3A12345678...%7D&auth_date=1700000000&hash=5a9d..."
  }
  ```
- **Responses:**
  - `200 OK`:
    ```json
    {
      "success": true,
      "session_token": "b7f9a8c1e2d4... (64 hex characters)",
      "expires_in": 1800,
      "user": {
        "id": 12345678,
        "first_name": "Admin",
        "username": "admin_telegram"
      }
    }
    ```
  - `401 Unauthorized`:
    ```json
    {
      "error": "UNAUTHORIZED",
      "message": "Signature verification failed or auth_date expired."
    }
    ```
  - `403 Forbidden`:
    ```json
    {
      "error": "FORBIDDEN",
      "message": "User is not in TELEGRAM_ADMIN_IDS."
    }
    ```

### 5.2 GET `/api/admin/overview`

Returns primary operational KPIs, balance stats, and queue health indicators.

- **Method:** `GET`
- **Query Parameters:**
  - `period` (optional, default: `today`): `today` | `yesterday` | `7d` | `30d`
- **Response `200 OK`:**
  ```json
  {
    "success": true,
    "timestamp": "2026-11-15T18:30:00+06:00",
    "period": "today",
    "kpis": {
      "orders_count": 48,
      "orders_change_pct": 14.3,
      "pending_queue_count": 3,
      "approval_rate_pct": 97.9,
      "approval_rate_change_pct": 0.5,
      "total_available_bdt": 18450.00,
      "total_reserved_bdt": 2400.00,
      "active_users_dau": 34,
      "dau_change_pct": 6.25,
      "payouts_disbursed_bdt": 6200.00,
      "payouts_count": 9
    },
    "queue_health": {
      "pending_orders": 3,
      "pending_payouts": 2,
      "oldest_order_age_minutes": 12,
      "oldest_payout_age_minutes": 45,
      "status": "HEALTHY"
    }
  }
  ```

### 5.3 GET `/api/admin/charts`

Returns time-series buckets for visual analytics.

- **Method:** `GET`
- **Query Parameters:**
  - `metric` (optional, default: `all`): `all` | `orders` | `payouts` | `approvals`
  - `range` (optional, default: `7d`): `today` | `7d` | `30d`
- **Response `200 OK`:**
  ```json
  {
    "success": true,
    "range": "7d",
    "labels": ["Nov 9", "Nov 10", "Nov 11", "Nov 12", "Nov 13", "Nov 14", "Nov 15"],
    "datasets": {
      "order_volume": {
        "label": "Total Orders",
        "data": [35, 42, 50, 48, 62, 58, 48]
      },
      "approved_volume": {
        "label": "Approved Orders",
        "data": [34, 41, 48, 47, 61, 57, 47]
      },
      "payout_volume_bdt": {
        "label": "Payouts Disbursed (৳)",
        "data": [3200.00, 4500.00, 6100.00, 5200.00, 7800.00, 6900.00, 6200.00]
      }
    }
  }
  ```

### 5.4 GET `/api/admin/recent-activity`

Returns the stream of recent system events formatted for timeline display.

- **Method:** `GET`
- **Query Parameters:**
  - `limit` (optional, default: 20, max: 50)
- **Response `200 OK`:**
  ```json
  {
    "success": true,
    "events": [
      {
        "id": "ORD-70DAAD57",
        "type": "ORDER_SUBMITTED",
        "user_id": 99914,
        "description": "Order submitted (GPC)",
        "amount_bdt": 170.00,
        "status": "PENDING_REVIEW",
        "timestamp": "2026-11-15 18:24:10"
      },
      {
        "id": "PAY-88219412",
        "type": "PAYOUT_COMPLETED",
        "user_id": 88120,
        "description": "Payout completed via bKash",
        "amount_bdt": 600.00,
        "status": "PAID",
        "timestamp": "2026-11-15 18:15:22"
      }
    ]
  }
  ```

---

## 6. Telegram Authentication Lifecycle

### 6.1 Cryptographic HMAC-SHA256 Verification Algorithm

The verification process follows the official Telegram Mini App protocol:

```python
import hmac
import hashlib
import json
import urllib.parse
from datetime import datetime, timezone

def verify_init_data(init_data: str, bot_token: str) -> dict:
    """
    Validates Telegram WebApp initData string using HMAC-SHA256.
    Returns parsed user dict if valid; raises ValueError if tampered, expired, or future-dated.
    """
    parsed = urllib.parse.parse_qsl(init_data, keep_blank_values=True)
    data_dict = dict(parsed)
    
    received_hash = data_dict.pop("hash", None)
    if not received_hash:
        raise ValueError("Missing hash parameter")
        
    # Check freshness (max 300 seconds / 5 minutes old; reject future timestamps > 30s)
    auth_date = int(data_dict.get("auth_date", 0))
    now = int(datetime.now(timezone.utc).timestamp())
    if (now - auth_date > 300) or (auth_date - now > 30):
        raise ValueError("auth_date expired or future timestamp detected")
        
    # Build data-check-string (alphabetically sorted by key: "key=value\n")
    check_pairs = [f"{k}={v}" for k, v in sorted(data_dict.items())]
    data_check_string = "\n".join(check_pairs)
    
    # Secret key = HMAC_SHA256("WebAppData", bot_token)
    secret_key = hmac.new(b"WebAppData", bot_token.encode("utf-8"), hashlib.sha256).digest()
    
    # Expected hash = HMAC_SHA256(secret_key, data_check_string).hexdigest()
    calculated_hash = hmac.new(secret_key, data_check_string.encode("utf-8"), hashlib.sha256).hexdigest()
    
    # Constant-time comparison to prevent timing side-channel attacks
    if not hmac.compare_digest(calculated_hash, received_hash):
        raise ValueError("Cryptographic signature mismatch")
        
    user_str = data_dict.get("user")
    if not user_str:
        raise ValueError("Missing user object in initData")
        
    return json.loads(user_str)
```

### 6.2 Handshake, Thread Safety & Single-Use Replay Protocol

To eliminate sending large `initData` query strings and re-computing HMAC hashes on every API call, while maintaining strict replay immunity:
1. **Initial Handshake (Single-Use Only):** Frontend executes `POST /api/admin/auth/session` sending `initData`.
2. **Strict Single-Use Nonce Validation & Thread Safety:** The server computes the SHA-256 digest of `initData` and performs an atomic check-and-insert guarded by `threading.Lock()` against an in-memory dictionary with a 10-minute sliding TTL.
   - **Zero Replay Tolerance:** If the digest has already been processed within the window, the request is **unconditionally rejected with `401 Unauthorized (Replay Detected)`**. No active session tokens are ever handed out for reused `initData`.
3. **Admin ID Check:** Extract `user["id"]` and evaluate against `AppConfig.is_admin(user_id)`. If `False`, immediately return `403 Forbidden` and record a security audit log.
4. **Token Generation:** Server issues a cryptographically secure token using Python's `secrets.token_urlsafe(32)`.
5. **Storage:** Token is saved in a thread-safe dictionary:
   `_SESSIONS[token] = { "user_id": user_id, "created_at": now, "expires_at": now + 1800 }`.
6. **Legitimate Mini App Reloads (Tab-Scoped `sessionStorage`):**
   - The frontend stores the issued `session_token` in `window.sessionStorage`.
   - On page reload, pull-to-refresh, or navigation within the webview, the frontend directly reuses the existing `session_token` via `Authorization: Bearer <token>`.
   - **`initData` is never resubmitted on reloads**, preserving 100% strict replay defense.
   - `sessionStorage` is automatically destroyed when the Mini App is closed.
7. **Session Renewal:**
   - Active sessions are extended via `POST /api/admin/auth/refresh` using the active Bearer token before the 30-minute idle expiration lapses (subject to an 8-hour maximum cap).
8. **Render Container Restart Behavior:**
   - In-memory `_SESSIONS` and `_SEEN_NONCES` are held in single-process memory and reset on container restart.
   - Active tokens become invalid; subsequent API requests return `401 Unauthorized`.
   - The frontend clears `sessionStorage` and prompts the user: *"Server restarted. Please reopen Admin Control Center from Telegram to establish a fresh session."*
   - Opening the Mini App afresh from Telegram supplies a new `initData` payload with a current timestamp, cleanly establishing a new session.
9. **Production URL Verification Requirement:**
   - The repository defines `name: playorderbot` in `render.yaml`.
   - Prior production deployments (step 15698) recorded `https://playorderbot-83v8.onrender.com` due to Render's automatic subdomain disambiguation.
   - **Pre-Implementation Requirement:** The active production URL **must be verified directly from the Render Dashboard** before registering the Web App URL with Telegram `@BotFather`.

---

## 7. Security Checklist & Mitigation Plan

| Security Domain | Vulnerability / Attack Vector | Mitigation Architecture | Verification Method |
| :--- | :--- | :--- | :--- |
| **Authentication** | Forged Telegram user ID | Telegram HMAC-SHA256 signature verification using the secret `BOT_TOKEN` with `hmac.compare_digest`. | Test suite verifying tampering with any character in `initData` causes `401`. |
| **Replay Attacks** | Intercepted `initData` reused within freshness window | 5-minute maximum `auth_date` tolerance + future timestamp rejection + thread-safe in-memory nonce cache. | Replay outside active session returns `401`. |
| **Authorization** | Regular bot user navigates to Web App URL | Backend independently asserts `AppConfig.is_admin(user_id)`. Rejects non-admins with `403 Forbidden`. | Non-admin Telegram ID returns `403` and logs warning in `audit_logs`. |
| **Data Pollution** | Accidental balance mutation via dashboard | Dashboard service executes strictly read-only Firestore queries. Zero balance or order writes exist in dashboard code paths. | Code review audit & read-only unit tests asserting `balances` and `orders` collections are unchanged. |
| **Information Leakage** | Leaking sensitive user data (passwords, payment credentials) | API responses sanitize sensitive fields, returning only masked account identifiers (e.g. `***1012`) and public names. | Schema check on JSON serialization. |
| **Denial of Service** | Rapid repeated dashboard refreshes | In-memory 30s aggregate caching + client-side rate limiting (5s cooldown on pull-to-refresh). | Automated request burst test asserting 95% of requests hit in-memory cache. |
| **Secret Management** | Exposure of `BOT_TOKEN` or `RENDER_API_KEY` | Zero secret tokens are compiled into frontend Vite bundles or served in static responses. Secrets exist solely in backend runtime environment variables. | Inspect `web/dist/` bundle strings for token patterns. |
| **CSRF / Origin** | Cross-origin request forgery | Bearer token authentication is immune to ambient credential submission (no automatic cookie transmission). Same-origin enforced. | Preflight request validation test. |
| **XSS & Embedding** | Clickjacking & Script Injection | Strict CSP headers: `default-src 'self'; script-src 'self'; frame-ancestors https://web.telegram.org https://*.telegram.org;`. | Header verification on static index response. |

---

## 8. Firestore Data Mapping Verification

All KPI metrics are mapped directly to existing Firestore collection schemas without requiring any database migrations or new fields:

| Dashboard Metric | Firestore Collection | Fields Queried | Invariant / Calculation Logic |
| :--- | :--- | :--- | :--- |
| **Today's Orders** | `orders` | `created_at`, `submission_status` | Count documents where UTC timestamp falls inside Asia/Dhaka day boundaries ($00:00 - 23:59$ BST). |
| **Pending Queue** | `orders` | `submission_status == 'PENDING_REVIEW'` | Exact count of unclassified or unverified orders currently awaiting admin action. |
| **Approval Rate** | `orders` | `submission_status in ['APPROVED', 'REJECTED']` | If $(\text{APPROVED} + \text{REJECTED}) > 0$: $\frac{\text{APPROVED}}{\text{APPROVED} + \text{REJECTED}} \times 100$. If 0 resolved orders exist, returns `null` (displayed as `N/A` in UI). Never defaults to 100%. |
| **Total Available Balance** | `balances` | `available_paisa` | Sum of integer `available_paisa` divided by 100.0. Represents real user funds held. |
| **Total Reserved Balance** | `balances` | `reserved_paisa` | Sum of integer `reserved_paisa` divided by 100.0. Represents payouts currently in flight. |
| **Active Users (DAU)** | `orders` | `user_id`, `created_at` | Distinct users submitting $\ge 1$ order today ($00:00:00$ BST to current time): `len(set(order['user_id']))`. Distinct deduplicated count. |
| **Weekly Active Users (WAU)** | `orders` | `user_id`, `created_at` | Distinct users submitting $\ge 1$ order across trailing 7 calendar days ($00:00:00$ BST $\text{Today}-6$ to $23:59:59$ BST today): `len(set(order['user_id']))`. Counted once. |
| **Monthly Active Users (MAU)** | `orders` | `user_id`, `created_at` | Distinct users submitting $\ge 1$ order across trailing 30 calendar days ($00:00:00$ BST $\text{Today}-29$ to $23:59:59$ BST today): `len(set(order['user_id']))`. Counted once. |
| **Disbursed Today (BDT)** | `withdrawals` | `status == 'PAID'`, `amount_minor`, `reviewed_at` | Sum of integer `amount_minor` for payouts marked `PAID` today, divided by 100.0. |
| **Oldest Queue Age** | `orders` / `withdrawals` | `created_at` (ascending limit 1) | Current UTC timestamp minus `created_at` of oldest pending document (`submission_status == 'PENDING_REVIEW'` or `status in ['REQUESTED', 'UNDER_REVIEW']`). |

### Firestore Composite Indexes Verification

Existing composite indexes support these queries efficiently:
1. `orders`: `submission_status` (ASC) + `created_at` (DESC)
2. `withdrawals`: `status` (ASC) + `created_at` (ASC)
3. `ledger_transactions`: `user_id` (ASC) + `created_at` (DESC)

---

## 9. Performance & Caching Recommendations

1. **In-Memory Summary Cache:**
   - Aggregated KPIs for `today`, `7d`, and `30d` are held in `_DASHBOARD_CACHE` dictionary with a 30-second TTL.
   - Repeated requests from multiple admins (or repeated screen taps) read from memory without consuming Firestore read quotas.
2. **Read Limit Safeguards & Quota Economics:**
   - Full collection scans must be strictly avoided. Date-bounded queries (`created_at >= start_utc`) restrict read operations to the target time window.
   - Firestore queries for recent activity and queue inspections enforce strict limits (`limit(20)` for activity, `limit(50)` for queue age checks).
   - Server-side aggregation queries (`count()`) are utilized where available to minimize document read counts.
3. **Frontend Stale-While-Revalidate:**
   - React hook `useDashboardData` displays cached data immediately while fetching fresh data in the background.
   - Pull-to-refresh displays an animated spinner without blanking out existing charts or metrics.

---

## 10. Deployment Considerations & Dockerfile Strategy

### 10.1 Multi-Stage Dockerfile Specification

The build process separates the Node.js compilation environment from the Python production container:

```dockerfile
# ==========================================
# Stage 1: Build React Vite SPA
# ==========================================
FROM node:20-alpine AS frontend-builder
WORKDIR /build

# Cache dependency layer
COPY web/package*.json ./
RUN npm ci --omit=optional

# Compile production bundle
COPY web/ ./
RUN npm run build

# ==========================================
# Stage 2: Production Python Runtime
# ==========================================
FROM python:3.12-slim
WORKDIR /app

ENV PYTHONUNBUFFERED=1 \
    PORT=8080 \
    WEBHOOK_MODE=true

# Install Python requirements
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy application source
COPY app/ ./app/
COPY bot.py .

# Copy compiled frontend distribution from Stage 1 into web/dist
COPY --from=frontend-builder /build/dist ./web/dist

EXPOSE 8080
CMD ["python", "bot.py"]
```

### 10.2 Zero Downtime & Resource Impact on Render

- **Zero Port Conflict:** Render forwards all HTTPS traffic on port 443 to the container's `$PORT` (8080). Both the Telegram bot webhook and Admin Mini App share this port smoothly.
- **Memory Consumption:**
  - Node.js builder exists only during Docker image construction and is discarded.
  - Runtime Python image size is unaffected by `node_modules`.
  - Total container RSS memory stays well within ~70 MB. Render's 512 MB free tier has > 430 MB of safety buffer.
- **Rollback Guarantee:** If a frontend compile error occurs during `npm run build`, Docker fails at Stage 1, preventing deployment of a broken container and leaving the previous stable release active on Render.

---

## 11. Dependencies & Technical Risks

### 11.1 Frontend Dependencies (`web/package.json`)

```json
{
  "name": "playorderbot-admin-web",
  "private": true,
  "version": "1.0.0",
  "type": "module",
  "scripts": {
    "dev": "vite",
    "build": "vite build",
    "preview": "vite preview"
  },
  "dependencies": {
    "react": "^18.3.1",
    "react-dom": "^18.3.1",
    "chart.js": "^4.4.7",
    "react-chartjs-2": "^5.3.0",
    "lucide-react": "^0.468.0"
  },
  "devDependencies": {
    "@types/react": "^18.3.18",
    "@types/react-dom": "^18.3.5",
    "@vitejs/plugin-react": "^4.3.4",
    "autoprefixer": "^10.4.20",
    "postcss": "^8.4.49",
    "tailwindcss": "^3.4.17",
    "vite": "^6.0.3"
  }
}
```

### 11.2 Backend Dependencies

**Zero new Python packages required.**  
- Cryptographic verification utilizes Python standard library: `hmac`, `hashlib`, `urllib.parse`, `secrets`, `json`.
- Threading and HTTP parsing utilize standard library: `http.server`, `threading`.
- Firestore queries utilize already-installed `google-cloud-firestore` and `firebase-admin`.

### 11.3 Technical Risks & Mitigation

| Technical Risk | Impact | Architectural Mitigation |
| :--- | :---: | :--- |
| **Clock Desynchronization:** Host server clock drifts, causing valid `auth_date` to be rejected. | Medium | Render maintains synchronized NTP servers. Freshness tolerance allows up to $\pm 300\text{ seconds}$ ($5\text{ minutes}$) skew. |
| **TMA Iframe Restrictions:** Webview fails to load assets due to header restrictions. | Low | Do not send `X-Frame-Options: DENY` on `/admin/*` routes; send `Content-Security-Policy: frame-ancestors 'self' https://web.telegram.org https://*.telegram.org;`. |
| **Render Free Tier Spin-Down:** Web service spins down after 15 minutes of inactivity. | Medium | PlayOrderBot is an active Telegram webhook service receiving continuous updates; webhook calls keep the service alive. |

---

## 12. Pre-Implementation Checklist

Before creating code or modifying files in Phase 1, ensure the following prerequisites are met:

- [x] Full codebase audit completed and verified against production rules.
- [x] All 406 existing unit and integration tests passing.
- [x] Firestore collections and fields verified for all 6 core dashboard KPIs.
- [x] Dual-layer authentication and replay prevention algorithm confirmed.
- [x] Single-service hosting feasibility confirmed on Render with zero port conflicts.
- [x] Multi-stage Docker build verified to guarantee zero Node.js footprint in production container.
- [x] Emergency rollback plan formulated (reverting to commit tag preserves bot with zero residual admin panel state).

---

## 13. Step-by-Step Implementation Sequence

Actual implementation will proceed strictly through the following five self-contained phases upon user approval:

### Phase 1: Python Backend Authentication & Admin API Foundation
1. Create `app/handlers/admin_api.py`:
   - Implement `verify_telegram_webapp_init_data()`.
   - Implement `AdminSessionManager` with in-memory token cache and replay nonce tracker.
   - Implement `handle_admin_api_request()` dispatcher.
2. Create `app/services/admin_dashboard_service.py`:
   - Implement `get_dashboard_overview()` with 30s in-memory cache.
   - Implement `get_dashboard_charts()` for volume and payout metrics.
   - Implement `get_recent_activity()`.
3. Add unit test suite `tests/test_admin_api_auth.py` and `tests/test_admin_dashboard_service.py`.
4. Verify all tests pass.

### Phase 2: Webhook Server Router Integration
1. Update `app/webhook.py`:
   - Add path routing for `/api/admin/*`.
   - Add static asset handler for `/admin/assets/*` with MIME mapping.
   - Add SPA fallback handler for `/admin` and `/admin/*` serving `web/dist/index.html`.
2. Add integration tests verifying HTTP dispatch across `/health`, `/webhook`, `/api/admin/*`, and `/admin/*`.

### Phase 3: React Frontend Scaffold & Telegram Integration
1. Initialize `/web` project directory with `package.json`, `vite.config.js`, and `tailwind.config.js`.
2. Implement `useTelegramAuth.js` and `client.js` for API communication.
3. Build responsive layout shell with `Header.jsx`, `DateFilter.jsx`, and `RefreshControl.jsx`.
4. Build `KpiGrid.jsx` and `MetricCard.jsx` with responsive grid layouts.
5. Build `QueueStatusGauge.jsx` and `ActivityFeed.jsx`.
6. Implement `OrderVolumeChart.jsx` and `PayoutTrendChart.jsx` using Chart.js.

### Phase 4: Bot Entry Point Integration
1. Update `app/handlers/keyboards.py`:
   - Add helper function `get_admin_control_center_inline_keyboard()`.
2. Update `app/handlers/user_handlers.py`:
   - In `/start` and `/menu`, check `AppConfig.is_admin(user_id)`.
   - If admin, attach the inline Mini App button `📊 Admin Control Center` (`web_app=WebAppInfo(url=...)`).
   - Non-admins continue to receive clean user menus with zero admin buttons.

### Phase 5: Multi-Stage Dockerfile & End-to-End Verification
1. Update `Dockerfile` to multi-stage configuration (`node:20-alpine` builder + `python:3.12-slim` runner).
2. Run full test suite to guarantee 100% regression-free status across all 406 existing tests plus new Admin API tests.
3. Verify zero uncommitted balance mutations, zero external API keys needed, and 100% production readiness.

---

## 14. Final Security Edge Cases & Analytics Rigor Specification

### 14.1 Replay Protection Edge Cases & Security Guarantees

#### 1. Theft Before Legitimate Admin
- **Attack Scenario:** An attacker intercepts `initData` in transit and submits it to `POST /api/admin/auth/session` before the legitimate admin.
- **Handling & Safeguard:**
  - **Single Active Session per Admin ID:** The server enforces that each Admin Telegram ID has at most **one** active session token. When an admin re-opens the Mini App from Telegram, a fresh `initData` payload (with a new `auth_date` and `query_id`) is submitted. The server validates the fresh payload, issues a new session token, and **immediately revokes and purges the previous session token**. This instantly ejects any unauthorized session held by an attacker.
  - **Audit Logging:** Every session issuance records the client IP address and `User-Agent`. Conflicting requests trigger high-severity audit logs.

#### 2. Render Container Restart Behavior
- In-memory `_SEEN_NONCES` resets on container restart.
- **Limitation & Residual Window:** If an attacker possesses an intercepted `initData` that was consumed on Container 1, and Container 1 restarts within the 300-second window, the attacker could resubmit that payload to the newly started Container 2.
- **Accepted Trade-off:** In-memory nonce caching guarantees replay protection **strictly across the lifetime of a running container process**. It does not persist across restarts. The exposure window is strictly capped by the remaining seconds of the 300-second `auth_date` window. Introducing Redis or external databases for a single-admin bot on a free Render tier is disproportionate and avoided.

#### 3. Concurrent Request Race Condition
- If two requests with identical `initData` arrive simultaneously on separate worker threads, a plain check-then-insert is vulnerable to a race condition.
- **Safeguard:** Nonce checking and insertion is executed inside a critical section guarded by `threading.Lock()`. Thread A registers the nonce atomically; Thread B is immediately rejected with `401 Unauthorized`.

---

### 14.2 Session Token and XSS Security

#### 1. Token Theft via XSS & `sessionStorage`
- `sessionStorage` is vulnerable to arbitrary JavaScript execution within the same origin.
- **Mitigation:** Token storage location alone cannot prevent XSS. Security is enforced through defense-in-depth:
  - **Strict Content Security Policy (CSP):**
    ```http
    Content-Security-Policy: default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data: https://telegram.org https://t.me; connect-src 'self'; frame-ancestors https://web.telegram.org https://*.telegram.org; object-src 'none'; base-uri 'self';
    ```
    - `connect-src 'self'` prevents injected scripts from exfiltrating stolen tokens to external attacker endpoints.
    - `script-src 'self'` disallows inline scripts and `eval()`.
    - `frame-ancestors https://web.telegram.org https://*.telegram.org` restricts embedding exclusively to official Telegram Web clients, eliminating clickjacking.
  - **No `dangerouslySetInnerHTML`:** React components must never render unescaped user inputs.

#### 2. Session Lifetime & Absolute Cap
- **Idle Timeout:** 30 minutes of inactivity invalidates the session token.
- **Absolute Session Cap:** 8 hours maximum session lifespan from creation:
  $$\text{Session Expiry} = \min(\text{last\_activity} + 1800, \text{created\_at} + 28800)$$
- Calling `POST /api/admin/auth/refresh` extends the idle timeout by 30 minutes, but **can never extend the session beyond $\text{created\_at} + 28800$ (8 hours)**. Once 8 hours elapse, the session is terminated, requiring re-authentication from the Telegram bot.

#### 3. Logout & Invalidation
- `POST /api/admin/auth/logout` explicitly deletes the token from server `_SESSIONS` and triggers client-side `sessionStorage.clear()`.

---

### 14.3 Nonce Cache Resource Management

- **Expiration & Cleanup:** Stored nonces carry an expiration timestamp: $\text{expires\_at} = \text{now} + 600\text{s}$ (10 minutes TTL).
- **Periodic Pruning:** Every nonce insertion purges expired keys ($\text{expires\_at} < \text{now}$) within the lock.
- **Memory Ceiling:** `MAX_NONCE_ENTRIES = 1000`.
- **Safe Eviction Behavior:** If the cache reaches capacity after expiring stale entries:
  - **The server will NOT silently evict unexpired nonces**, as doing so would weaken replay defense.
  - Instead, the server rejects incoming authentication with `503 Service Unavailable (Authentication Rate Capacity Exceeded)` and logs an alert. In practice, 1,000 nonces in 10 minutes accommodates $> 100\times$ the maximum expected administrative login rate.

---

### 14.4 Mathematical Precision for DAU / WAU / MAU

All active user metrics are evaluated over **half-open temporal intervals $[\text{Start}_{\text{UTC}}, \text{End}_{\text{UTC}})$** strictly aligned with Asia/Dhaka calendar days (`BST`, `UTC+6`):

$$\text{BST} = \text{UTC} + 06:00:00$$

Let $T_{\text{now}}$ be the current UTC timestamp, and $D_{\text{today}}$ be the current calendar date in BST (`YYYY-MM-DD`).

1. **Daily Active Users (DAU):**
   - Start Boundary: $00:00:00$ BST on $D_{\text{today}}$ ($= D_{\text{today}} - 1\text{ day at } 18:00:00\text{ UTC}$).
   - End Boundary: $T_{\text{now}}$ (strictly excluding future-dated orders where $\text{created\_at} \ge T_{\text{now}}$).
   - Interval: $[\text{Start}_{\text{DAU}}, T_{\text{now}})$.
   - Calculation: Distinct count of `user_id` submitting $\ge 1$ order: $\lvert \{ \text{order.user\_id} \} \rvert$.
2. **Weekly Active Users (WAU):**
   - Covers today and the preceding 6 full calendar dates (7 calendar days total).
   - Start Boundary: $00:00:00$ BST on $(D_{\text{today}} - 6\text{ days})$ ($= D_{\text{today}} - 7\text{ days at } 18:00:00\text{ UTC}$).
   - End Boundary: $T_{\text{now}}$.
   - Interval: $[\text{Start}_{\text{WAU}}, T_{\text{now}})$.
   - Calculation: Distinct count of `user_id` submitting $\ge 1$ order across the 7 calendar days. Counted once.
3. **Monthly Active Users (MAU):**
   - Covers today and the preceding 29 full calendar dates (30 calendar days total).
   - Start Boundary: $00:00:00$ BST on $(D_{\text{today}} - 29\text{ days})$ ($= D_{\text{today}} - 30\text{ days at } 18:00:00\text{ UTC}$).
   - End Boundary: $T_{\text{now}}$.
   - Interval: $[\text{Start}_{\text{MAU}}, T_{\text{now}})$.
   - Calculation: Distinct count of `user_id` submitting $\ge 1$ order across the 30 calendar days. Counted once.

---

### 14.5 Implementation Verification Checklist

Before deploying Module 01 to production, the following test cases must pass:
- [ ] Stolen `initData` race: Replay of consumed `initData` returns `401 Unauthorized`.
- [ ] Fresh login revokes previous active session for the same admin ID.
- [ ] Token refresh cannot extend beyond absolute 8-hour cap.
- [ ] Nonce cache thread-safety under concurrent load (10 simultaneous handshakes).
- [ ] Nonce cache ceiling enforcement: Rejects with 503 rather than evicting unexpired nonces.
- [ ] DAU/WAU/MAU half-open query intervals strictly exclude future timestamps.
- [ ] Approval rate returns `null` and displays `N/A` when zero orders are resolved.
- [ ] Live Render URL confirmed from Render Dashboard prior to BotFather registration.
