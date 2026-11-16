# PlayOrderBot — Admin Control Center
# Module 01: Dashboard & Analytics — Implementation Master Checklist

**Document Version:** 1.0.0  
**Target Environment:** Render Web Service (Single Container, Docker Multi-Stage)  
**Database:** Cloud Firestore (Production) / SQLite (Local Test)  
**Client Interface:** Telegram Mini App (React + Vite + Tailwind CSS + Chart.js)  
**Precondition:** Architecture Approved with Verdict B (Ready for Phase 1 implementation after specified safeguards)  
**Document Status:** Execution-Ready Master Checklist  

---

## 1. Executive Summary & Implementation Rules

This document establishes the step-by-step implementation plan for **Module 01: Dashboard & Analytics** of the PlayOrderBot Admin Control Center. It converts the approved architecture decisions, technical audit findings, and security safeguards into ordered, testable phases.

### Core Implementation Rules
1. **Zero Bot Interruption:** Existing bot polling/webhook operations, `/start`, order submission, and payout workflows must remain 100% operational at every step.
2. **Single Service Architecture:** The entire Admin Control Center (SPA + REST APIs + Webhook + Health check) operates within the existing single Render container on `$PORT` (8080). No second Render service or separate admin bot is introduced.
3. **Zero Financial Mutation:** Dashboard APIs execute strictly read-only queries. Zero write operations to `balances`, `orders`, or `withdrawals` exist in any dashboard service code path.
4. **Incremental Phase Verification:** Each phase must be verified by passing unit/integration tests before proceeding to the subsequent phase.
5. **No Blind Deployments:** Local test suites (406 existing tests + new Admin tests) must pass with zero failures before building or deploying.

---

## 2. Master Phase Breakdown

```mermaid
flowchart TD
    P1["Phase 1: Backend Routing & Ingress Foundation"] --> P2["Phase 2: TMA Cryptographic Authentication"]
    P2 --> P3["Phase 3: Session Management & Replay Defense"]
    P3 --> P4["Phase 4: React + Vite Frontend Scaffold"]
    P4 --> P5["Phase 5: Tailwind CSS & TMA Theme Integration"]
    P5 --> P6["Phase 6: Dashboard Overview API & Models"]
    P6 --> P7["Phase 7: Firestore Analytics & Temporal Boundaries"]
    P7 --> P8["Phase 8: Chart.js Integration & Visualizations"]
    P8 --> P9["Phase 9: Recent Activity Timeline Stream"]
    P9 --> P10["Phase 10: UX States: Loading, Error & Empty Views"]
    P10 --> P11["Phase 11: Security & Concurrency Test Suite"]
    P11 --> P12["Phase 12: End-to-End Integration & Bot Regression"]
    P12 --> P13["Phase 13: Multi-Stage Dockerfile & Production Prep"]
```

---

### Phase 1: Backend Foundation & Routing Demultiplexer

**Objective:** Extend `app/webhook.py` to route `/api/admin/*`, `/admin/assets/*`, and `/admin/*` without disrupting `/health` or Telegram `/webhook`.

- [x] **Task 1.1:** Inspect `handle_webhook_request()` in `app/webhook.py`.
- [x] **Task 1.2:** Implement path routing for `/api/admin/*`:
  - Route all `GET`, `POST`, `OPTIONS` requests starting with `/api/admin/` to `app/handlers/admin_api.py`.
- [x] **Task 1.3:** Implement static asset routing for `/admin/assets/*`:
  - Map requested path to local `web/dist/assets/` directory.
  - Determine Content-Type based on extension (`.js` $\rightarrow$ `application/javascript`, `.css` $\rightarrow$ `text/css`, `.svg` $\rightarrow$ `image/svg+xml`).
  - Set HTTP header: `Cache-Control: public, max-age=31536000, immutable`.
- [x] **Task 1.4:** Implement SPA fallback routing for `/admin` and `/admin/*`:
  - For any path prefixed with `/admin` that is not a static asset, serve `web/dist/index.html`.
  - Set HTTP header: `Cache-Control: no-cache, no-store, must-revalidate`.
  - Inject security headers: Content-Security-Policy (CSP), X-Content-Type-Options (`nosniff`), Referrer-Policy (`strict-origin-when-cross-origin`).
- [x] **Task 1.5:** Ensure `/health` and `/webhook` routes execute with unmodified priority and timing.

- **Files Affected:**
  - `app/webhook.py` (Modified)
  - `tests/test_admin_routing.py` (New test file)
- **Dependencies:** None.
- **Tests Required:**
  - `GET /health` returns `200 OK` (`HEALTH_JSON`).
  - `POST /webhook` validates secret token and accepts Telegram updates.
  - `GET /admin/assets/test.js` returns proper MIME type and immutable cache header.
  - `GET /admin/overview` (SPA fallback) returns `web/dist/index.html` with no-cache headers.
  - `GET /unknown` returns `404 Not Found`.
- **Acceptance Criteria:** Ingress router cleanly demultiplexes requests across all 4 path prefixes.
- **Rollback Consideration:** Revert additions to `app/webhook.py`; webhook server returns to baseline `/health` and `/webhook` routing.

---

### Phase 2: Telegram Mini App Cryptographic Authentication

**Objective:** Implement HMAC-SHA256 signature verification and payload parsing for `Telegram.WebApp.initData` in `app/handlers/admin_api.py`.

- [x] **Task 2.1:** Create module `app/handlers/admin_api.py`.
- [x] **Task 2.2:** Implement `verify_telegram_webapp_init_data(init_data_str: str, bot_token: str) -> dict`:
  - Parse `initData` query string into sorted key-value pairs using `urllib.parse.parse_qsl`.
  - Extract and detach `hash`.
  - Validate presence of mandatory fields: `auth_date`, `user`.
  - Compute secret key: $\text{HMAC\_SHA256}(b\text{"WebAppData"}, \text{BOT\_TOKEN})$.
  - Construct data check string: `key=value\n...` sorted alphabetically.
  - Compute expected hash: $\text{HMAC\_SHA256}(\text{secret\_key}, \text{data\_check\_string}).\text{hexdigest}()$.
  - Compare hashes using constant-time `hmac.compare_digest()`.
- [x] **Task 2.3:** Implement timestamp freshness and future-date validation:
  - Check: $\text{now} - \text{auth\_date} \le 300\text{ seconds}$ ($5\text{ minutes}$).
  - Reject future timestamps: $\text{auth\_date} - \text{now} > 30\text{ seconds}$.
- [x] **Task 2.4:** Implement admin authorization validation:
  - Parse `user` JSON payload.
  - Assert `AppConfig.is_admin(user["id"]) == True`.
  - Reject non-admin users with `403 Forbidden` and log a security audit event.

- **Files Affected:**
  - `app/handlers/admin_api.py` (New file)
  - `tests/test_tma_auth.py` (New test file)
- **Dependencies:** Phase 1, `config.py` (`AppConfig.is_admin`, `TELEGRAM_BOT_TOKEN`).
- **Tests Required:**
  - Valid `initData` from authorized admin passes and returns parsed user dict.
  - Tampered hash or modified user ID raises `401 Unauthorized`.
  - `auth_date` older than 300 seconds raises `401 Unauthorized`.
  - `auth_date` more than 30 seconds into the future raises `401 Unauthorized`.
  - Valid `initData` from non-admin Telegram ID raises `403 Forbidden`.
- **Acceptance Criteria:** Cryptographic signature and admin role validation passes 100% of test cases.
- **Rollback Consideration:** Delete `app/handlers/admin_api.py`.

---

### Phase 3: Session Management & Replay Defense

**Objective:** Implement single-use nonce tracking, thread-safe session caching, 8-hour absolute caps, and token lifecycle management in `app/handlers/admin_api.py`.

- [x] **Task 3.1:** Implement `NonceRegistry` class:
  - Synchronized via `threading.Lock()`.
  - TTL: 600 seconds (10 minutes) per entry.
  - `MAX_NONCE_ENTRIES = 1000`.
  - Atomic check-and-insert method: `register_nonce(init_data_hash: str) -> bool`.
  - Safe capacity handling: If capacity is reached after pruning expired entries, reject with `503 Service Unavailable (Authentication Capacity Exceeded)`. Never silently evict unexpired nonces.
- [x] **Task 3.2:** Implement `AdminSessionManager` class:
  - Synchronized via `threading.Lock()`.
  - In-memory session store: `_SESSIONS[session_token] = { "user_id": uid, "created_at": ts, "last_activity": ts }`.
  - **Mandatory Single Active Session Safeguard:** Enforce one active session per admin Telegram ID. When a new session is created for `user_id`, immediately delete any existing session token for that `user_id`.
  - Idle timeout check: 1800 seconds (30 minutes).
  - Absolute session cap: $\text{created\_at} + 28800$ (8 hours).
- [x] **Task 3.3:** Implement `POST /api/admin/auth/session` endpoint:
  - Calls `verify_telegram_webapp_init_data()`.
  - Calls `nonce_registry.register_nonce()`. Rejects duplicate `initData` with `401 Unauthorized (Replay Detected)`.
  - Issues token via `secrets.token_urlsafe(32)`.
  - Saves in `AdminSessionManager`.
  - Returns `{"success": true, "session_token": "...", "expires_in": 1800, "user": {...}}`.
- [x] **Task 3.4:** Implement `POST /api/admin/auth/refresh` endpoint:
  - Validates active Bearer token.
  - Checks if $\text{now} - \text{created\_at} \ge 28800$. If so, reject with `401 Unauthorized (Max Session Duration Exceeded)`.
  - Otherwise, extends `last_activity` by 1800 seconds and returns `{"success": true, "expires_in": 1800}`.
- [x] **Task 3.5:** Implement `POST /api/admin/auth/logout` endpoint:
  - Revokes active session token from `AdminSessionManager`. Returns `{"success": true}`.
- [x] **Task 3.6:** Implement Bearer token authorization middleware:
  - `authenticate_admin_request(headers: dict) -> Tuple[bool, Optional[int], Optional[str]]`.

- **Files Affected:**
  - `app/handlers/admin_api.py` (Extended)
  - `tests/test_session_security.py` (New test file)
- **Dependencies:** Phase 2.
- **Tests Required:**
  - Replayed `initData` returns `401 Replay Detected`.
  - Two concurrent handshake requests with same `initData` result in exactly 1 success and 1 rejection.
  - New session creation for same admin ID revokes the prior session token.
  - Token refresh extends idle timeout, but is rejected after 8 hours.
  - Nonce registry rejects with 503 when reaching 1000 active entries without evicting unexpired nonces.
  - Logout immediately invalidates token.
- **Acceptance Criteria:** Full authentication lifecycle enforces replay defense, concurrency safety, and session boundaries.
- **Rollback Consideration:** Revert `app/handlers/admin_api.py` to Phase 2 state.

---

### Phase 4: React + Vite Frontend Foundation

**Objective:** Initialize the `/web` Single Page Application structure with Vite and React 18, configuring Telegram WebApp SDK bindings and development proxying.

- [ ] **Task 4.1:** Initialize directory `web/` with `package.json`:
  - `react`: `^18.3.1`, `react-dom`: `^18.3.1`
  - `chart.js`: `^4.4.7`, `react-chartjs-2`: `^5.3.0`
  - `lucide-react`: `^0.468.0`
- [ ] **Task 4.2:** Create `web/vite.config.js`:
  - Set `base: '/admin/'`.
  - Set `build.outDir: 'dist'`.
  - Configure development proxy forwarding `/api/*` to `http://localhost:8080`.
- [ ] **Task 4.3:** Create `web/index.html`:
  - Include Telegram WebApp SDK script: `<script src="https://telegram.org/js/telegram-web-app.js"></script>`.
  - Configure viewport: `<meta name="viewport" content="width=device-width, initial-scale=1.0, user-scalable=no" />`.
- [ ] **Task 4.4:** Implement `web/src/utils/telegram.js`:
  - Safe wrapper checking `window.Telegram?.WebApp`.
  - Call `Telegram.WebApp.ready()` and `Telegram.WebApp.expand()`.
  - Extract `Telegram.WebApp.initData`.
- [ ] **Task 4.5:** Implement `web/src/hooks/useTelegramAuth.js`:
  - Checks tab-scoped `window.sessionStorage.getItem('admin_session_token')`.
  - If token exists, uses it directly (supports page reloads without resubmitting `initData`).
  - If no token exists, posts `initData` to `POST /api/admin/auth/session`.
  - Saves token to `sessionStorage`.
  - Handles 401 session expiration by prompting clean re-open from Telegram.
- [ ] **Task 4.6:** Implement `web/src/api/client.js`:
  - Fetch wrapper automatically attaching `Authorization: Bearer <token>`.

- **Files Affected:**
  - `web/package.json` (New)
  - `web/vite.config.js` (New)
  - `web/index.html` (New)
  - `web/src/main.jsx` (New)
  - `web/src/App.jsx` (New)
  - `web/src/utils/telegram.js` (New)
  - `web/src/hooks/useTelegramAuth.js` (New)
  - `web/src/api/client.js` (New)
- **Dependencies:** Phase 3.
- **Tests Required:**
  - `npm run build` generates `web/dist/index.html` and `web/dist/assets/*.js`.
  - Mocked Telegram webview executes handshake, persists token in `sessionStorage`, and retrieves it on simulated reload.
- **Acceptance Criteria:** Frontend builds cleanly and authenticates with backend via Telegram SDK.
- **Rollback Consideration:** Delete `web/` directory.

---

### Phase 5: Tailwind CSS & TMA Theme Integration

**Objective:** Configure Tailwind CSS to adapt dynamically to Telegram light/dark mode palettes using native CSS variables.

- [ ] **Task 5.1:** Install & configure Tailwind CSS in `web/tailwind.config.js` and `web/postcss.config.js`.
- [ ] **Task 5.2:** Create `web/src/index.css`:
  - Map Tailwind color classes to `var(--tg-theme-*)` CSS variables (`bg_color`, `text_color`, `hint_color`, `link_color`, `button_color`, `secondary_bg_color`).
  - Define custom scrollbar and mobile tap highlight rules.
- [ ] **Task 5.3:** Implement `web/src/hooks/useThemeSync.js`:
  - Listen for `Telegram.WebApp.onEvent('themeChanged')`.
  - Dynamically update CSS custom properties on `document.documentElement`.
- [ ] **Task 5.4:** Create layout shell `web/src/components/common/Header.jsx`:
  - Display admin avatar, name, live connection badge, and manual refresh trigger.
- [ ] **Task 5.5:** Create `web/src/components/common/DateFilter.jsx`:
  - Period selector pills: `Today`, `7D`, `30D`.

- **Files Affected:**
  - `web/tailwind.config.js` (New)
  - `web/postcss.config.js` (New)
  - `web/src/index.css` (New)
  - `web/src/hooks/useThemeSync.js` (New)
  - `web/src/components/common/Header.jsx` (New)
  - `web/src/components/common/DateFilter.jsx` (New)
- **Dependencies:** Phase 4.
- **Tests Required:**
  - Visual verification that changing Telegram theme from Light to Dark automatically updates UI colors.
  - Component unit tests for `Header` and `DateFilter`.
- **Acceptance Criteria:** UI adheres 100% to Telegram client theme aesthetics.
- **Rollback Consideration:** Revert Tailwind configuration files.

---

### Phase 6: Dashboard Overview API & Models

**Objective:** Create `app/services/admin_dashboard_service.py` and expose `GET /api/admin/overview`.

- [ ] **Task 6.1:** Create module `app/services/admin_dashboard_service.py`.
- [ ] **Task 6.2:** Implement in-memory aggregate cache:
  - `_DASHBOARD_CACHE = {}` with a 30-second TTL.
  - Cache key: `overview_{period}`.
  - Support manual cache invalidation (`bypass_cache=true`, rate limited to once per 10s per admin).
- [ ] **Task 6.3:** Implement `get_dashboard_overview(period: str = "today") -> dict`:
  - Return standardized schema:
    ```json
    {
      "success": true,
      "timestamp": "ISO_TIMESTAMP",
      "timezone": "Asia/Dhaka",
      "period": "today",
      "kpis": {
        "orders_count": 0,
        "orders_change_pct": 0.0,
        "pending_queue_count": 0,
        "approval_rate_pct": null,
        "approval_rate_change_pct": null,
        "total_available_bdt": 0.0,
        "total_reserved_bdt": 0.0,
        "active_users_dau": 0,
        "dau_change_pct": 0.0,
        "payouts_disbursed_bdt": 0.0,
        "payouts_count": 0
      },
      "queue_health": {
        "pending_orders": 0,
        "pending_payouts": 0,
        "oldest_order_age_minutes": 0,
        "oldest_payout_age_minutes": 0,
        "status": "HEALTHY"
      }
    }
    ```
- [ ] **Task 6.4:** Connect endpoint in `app/handlers/admin_api.py`:
  - Register `GET /api/admin/overview`.
  - Enforce `authenticate_admin_request()`.

- **Files Affected:**
  - `app/services/admin_dashboard_service.py` (New)
  - `app/handlers/admin_api.py` (Extended)
  - `tests/test_admin_overview_api.py` (New test file)
- **Dependencies:** Phase 3.
- **Tests Required:**
  - Valid Bearer token returns 200 OK with expected JSON envelope.
  - Missing or expired Bearer token returns 401 Unauthorized.
  - Second request within 30 seconds serves from in-memory cache.
- **Acceptance Criteria:** Endpoint returns verified overview schema.
- **Rollback Consideration:** Delete `app/services/admin_dashboard_service.py`.

---

### Phase 7: Firestore Analytics Queries & Temporal Boundaries

**Objective:** Implement date-bounded, zero-mutation Firestore aggregation queries in `admin_dashboard_service.py` adhering to Asia/Dhaka calendar days.

- [ ] **Task 7.1:** Implement Asia/Dhaka timezone boundary helper:
  - `get_dhaka_calendar_boundaries(days_back: int = 0) -> Tuple[datetime, datetime]`:
  - Shift UTC time to BST ($+06:00:00$).
  - Determine calendar midnight $00:00:00$ BST.
  - Shift back to UTC for Firestore queries: $[\text{Start}_{\text{UTC}}, T_{\text{now}}_\text{UTC})$.
- [ ] **Task 7.2:** Implement mathematically precise DAU, WAU, and MAU queries:
  - **DAU:** Half-open interval $[D_{\text{today}}\text{ 00:00 BST}, T_{\text{now}})$. Query: `orders.where("created_at", ">=", start_utc).where("created_at", "<", now_utc).select(["user_id"])`. Compute: `len(set(doc.get("user_id")))`.
  - **WAU:** Half-open interval $[(D_{\text{today}}-6)\text{ 00:00 BST}, T_{\text{now}})$. Set deduplication across 7 calendar days.
  - **MAU:** Half-open interval $[(D_{\text{today}}-29)\text{ 00:00 BST}, T_{\text{now}})$. Set deduplication across 30 calendar days.
  - **Future Order Exclusion:** The upper bound $< T_{\text{now}}$ strictly excludes any order where `created_at >= now_utc`.
- [ ] **Task 7.3:** Implement Order counts and Approval Rate:
  - Query: `orders.where("submission_status", "==", "PENDING_REVIEW")` for pending queue.
  - Count approved and rejected orders in reporting period.
  - **Approval Rate Rule:**
    - If $(\text{approved} + \text{rejected}) > 0$: $\text{round}(\frac{\text{approved}}{\text{approved} + \text{rejected}} \times 100, 1)$.
    - If 0 resolved orders exist: return `None` (`null` in JSON). Never return 100.0%.
- [ ] **Task 7.4:** Implement Financial Balances:
  - Sum `available_paisa` across `balances` divided by 100.0.
  - Sum `reserved_paisa` across `balances` divided by 100.0.
- [ ] **Task 7.5:** Implement Payouts Disbursed:
  - Sum `amount_minor` where `status == 'PAID'` and `reviewed_at >= start_of_today_utc`, divided by 100.0.

- **Files Affected:**
  - `app/services/admin_dashboard_service.py` (Extended)
  - `tests/test_firestore_analytics_queries.py` (New test file)
- **Dependencies:** Phase 6, `firestore_repo.py`.
- **Tests Required:**
  - DAU correctly counts 1 user submitting 5 orders as 1 active user.
  - WAU counts user active across multiple days exactly once.
  - Future-dated order (`created_at = now + 1 hour`) is strictly excluded.
  - Approval rate returns `null` when resolved orders $= 0$.
  - Approval rate correctly computes $\frac{9}{10} = 90.0\%$ when 9 approved and 1 rejected.
  - Currency totals match `available_paisa / 100.0`.
- **Acceptance Criteria:** Queries adhere to Firestore schema without performing unbounded collection scans.
- **Rollback Consideration:** Revert additions to `admin_dashboard_service.py`.

---

### Phase 8: Chart.js Integration & Visualizations

**Objective:** Implement `GET /api/admin/charts` backend endpoint and render responsive Chart.js visual panels in the React frontend.

- [ ] **Task 8.1:** Implement `get_dashboard_charts(metric: str, range: str) -> dict` in `admin_dashboard_service.py`:
  - Aggregate orders into hourly buckets for `today` or daily buckets for `7d`/`30d`.
  - Aggregate payouts into daily BDT totals.
  - Return standardized labels and datasets matching Chart.js format.
- [ ] **Task 8.2:** Expose `GET /api/admin/charts` in `app/handlers/admin_api.py`.
- [ ] **Task 8.3:** Create `web/src/components/charts/chartConfig.js`:
  - Configure Chart.js global defaults (responsive auto-resize, font family, transparent backgrounds).
  - Map gridline colors to `var(--border-color)`.
- [ ] **Task 8.4:** Create `web/src/components/charts/OrderVolumeChart.jsx`:
  - Bar chart showing total order volume and approved order volume.
- [ ] **Task 8.5:** Create `web/src/components/charts/PayoutTrendChart.jsx`:
  - Line chart showing BDT disbursements over time.
- [ ] **Task 8.6:** Create `web/src/components/charts/ChartPanel.jsx`:
  - Tabbed wrapper toggling between Order Volume and Payout Trends.

- **Files Affected:**
  - `app/services/admin_dashboard_service.py` (Extended)
  - `app/handlers/admin_api.py` (Extended)
  - `web/src/components/charts/*` (New components)
  - `tests/test_charts_api.py` (New test file)
- **Dependencies:** Phase 5, Phase 7.
- **Tests Required:**
  - `GET /api/admin/charts?range=7d` returns 7 labels and corresponding data arrays.
  - Chart renders properly on canvas without DOM overflow on mobile viewport (360px width).
- **Acceptance Criteria:** Smooth, responsive chart rendering at 60 FPS on mobile webview.
- **Rollback Consideration:** Delete chart components from `web/src/components/charts/`.

---

### Phase 9: Recent Activity Timeline Stream

**Objective:** Implement `GET /api/admin/recent-activity` and render a real-time event feed in the dashboard.

- [ ] **Task 9.1:** Implement `get_recent_activity(limit: int = 20) -> list[dict]` in `admin_dashboard_service.py`:
  - Fetch latest orders sorted by `created_at` DESC (`limit = 10`).
  - Fetch latest payouts sorted by `created_at` DESC (`limit = 10`).
  - Interleave and sort by timestamp DESC.
  - Sanitize user names (prevent unescaped string rendering).
  - Mask account numbers (e.g. `***1012`).
- [ ] **Task 9.2:** Expose `GET /api/admin/recent-activity` in `app/handlers/admin_api.py`.
- [ ] **Task 9.3:** Create `web/src/components/dashboard/ActivityFeed.jsx`:
  - Render list of event cards with icon, description, amount, status badge, and relative time.

- **Files Affected:**
  - `app/services/admin_dashboard_service.py` (Extended)
  - `app/handlers/admin_api.py` (Extended)
  - `web/src/components/dashboard/ActivityFeed.jsx` (New)
  - `tests/test_activity_api.py` (New test file)
- **Dependencies:** Phase 6.
- **Tests Required:**
  - Returns maximum requested limit of events.
  - Sensitive account data is masked.
- **Acceptance Criteria:** Activity feed displays recent orders and payouts in real-time.
- **Rollback Consideration:** Revert activity feed additions.

---

### Phase 10: UX States: Loading, Error & Empty Views

**Objective:** Implement visual skeleton screens, error boundaries, pull-to-refresh cooldowns, and empty states.

- [ ] **Task 10.1:** Create `web/src/components/common/LoadingSkeleton.jsx`:
  - Shimmer cards for MetricGrid and Chart panels during data fetching.
- [ ] **Task 10.2:** Create `web/src/components/common/ErrorBoundary.jsx`:
  - Catch render errors; display recovery button without crashing entire Mini App.
- [ ] **Task 10.3:** Implement `web/src/components/common/RefreshControl.jsx`:
  - Pull-to-refresh trigger with a mandatory 5-second cooldown debounce to protect Firestore quotas.
- [ ] **Task 10.4:** Implement Session Expired Modal:
  - On 401 error, prompt: *"Session Expired. Please reopen Admin Control Center from Telegram."*
- [ ] **Task 10.5:** Assemble complete dashboard view in `web/src/App.jsx`.

- **Files Affected:**
  - `web/src/components/common/LoadingSkeleton.jsx` (New)
  - `web/src/components/common/ErrorBoundary.jsx` (New)
  - `web/src/components/common/RefreshControl.jsx` (New)
  - `web/src/components/dashboard/KpiGrid.jsx` (New)
  - `web/src/components/dashboard/MetricCard.jsx` (New)
  - `web/src/components/dashboard/QueueStatusGauge.jsx` (New)
  - `web/src/App.jsx` (Updated)
- **Dependencies:** Phase 5, Phase 8, Phase 9.
- **Tests Required:**
  - Simulated network drop renders ErrorBoundary with retry action.
  - Rapid pull-to-refresh enforces 5-second cooldown.
- **Acceptance Criteria:** Robust UX handling all network and lifecycle edge cases.
- **Rollback Consideration:** Revert frontend component additions.

---

### Phase 11: Security & Concurrency Test Suite

**Objective:** Write and execute automated security tests validating HMAC verification, replay rejection, race conditions, and role isolation.

- [ ] **Task 11.1:** Create `tests/test_admin_security_suite.py`:
  - Test Case 1: Tampered `initData` returns 401.
  - Test Case 2: Replayed `initData` returns 401.
  - Test Case 3: Expired `auth_date` (> 300s) returns 401.
  - Test Case 4: Future `auth_date` (> 30s) returns 401.
  - Test Case 5: Non-admin Telegram ID returns 403.
  - Test Case 6: Concurrent handshake race condition (10 threads with same payload: exactly 1 succeeds, 9 fail with 401).
  - Test Case 7: Nonce registry capacity limit (1001 entries returns 503; unexpired entries never evicted).
  - Test Case 8: Refresh token cannot extend session beyond 8 hours.
  - Test Case 9: New login for admin ID revokes previous session token.
  - Test Case 10: CSP headers verified on `/admin` and `/admin/*`.
- [ ] **Task 11.2:** Execute test suite via `& .venv\Scripts\python -m unittest tests/test_admin_security_suite.py`.

- **Files Affected:**
  - `tests/test_admin_security_suite.py` (New)
- **Dependencies:** Phase 3, Phase 6.
- **Acceptance Criteria:** 10/10 security test cases pass with zero failures.
- **Rollback Consideration:** Fix failing test assertions.

---

### Phase 12: End-to-End Integration & Bot Regression

**Objective:** Integrate the Mini App button into the Telegram Bot and run the complete regression suite.

- [ ] **Task 12.1:** Update `app/handlers/keyboards.py`:
  - Add helper `get_admin_webapp_button(url: str) -> InlineKeyboardButton`:
    `InlineKeyboardButton("📊 Admin Control Center", web_app=WebAppInfo(url=url))`
- [ ] **Task 12.2:** Update `app/handlers/user_handlers.py`:
  - In `/start` and `/menu`, check `AppConfig.is_admin(user_id)`.
  - If admin, attach the inline Mini App button.
  - Ensure non-admin users receive standard user menus with zero admin controls.
- [ ] **Task 12.3:** Run full repository regression test suite:
  `& .venv\Scripts\python -m unittest discover -s tests`
  - Assert that all 406 existing tests plus all new Admin tests pass.

- **Files Affected:**
  - `app/handlers/keyboards.py` (Modified)
  - `app/handlers/user_handlers.py` (Modified)
  - `tests/test_admin_bot_integration.py` (New test file)
- **Dependencies:** Phase 10, Phase 11.
- **Tests Required:**
  - Admin user sending `/menu` receives Mini App inline button.
  - Regular user sending `/menu` does NOT receive Mini App button.
  - Full test suite passes: $> 420$ tests passed, 0 failures, 0 errors.
- **Acceptance Criteria:** Native bot entry point functions cleanly without altering user flows.
- **Rollback Consideration:** Revert changes in `keyboards.py` and `user_handlers.py`.

---

### Phase 13: Build & Deployment Preparation

**Objective:** Update `Dockerfile` to multi-stage configuration and verify local production builds.

- [ ] **Task 13.1:** Update `Dockerfile` to multi-stage configuration:
  - Stage 1: `FROM node:20-alpine AS frontend-builder` (runs `npm run build` in `/build`).
  - Stage 2: `FROM python:3.12-slim` (copies `/build/dist` into `/app/web/dist`).
- [ ] **Task 13.2:** Execute local production build test:
  - `cd web && npm run build`
  - Verify `web/dist/index.html` and `web/dist/assets/` exist.
- [ ] **Task 13.3:** Verify static asset serving locally via Python server:
  - Start test server, request `http://localhost:8080/admin`, verify `index.html` is returned with CSP headers.
- [ ] **Task 13.4:** Pre-Deployment Render Dashboard Checklist:
  - Verify active Render production URL from Render Dashboard (`https://playorderbot-83v8.onrender.com` vs other suffix).
  - Verify environment variable `ADMIN_WEBAPP_URL` is set to the confirmed URL.
  - Document BotFather registration steps for user execution.

- **Files Affected:**
  - `Dockerfile` (Modified in Phase 13 only)
- **Dependencies:** All previous phases.
- **Acceptance Criteria:** Docker image builds cleanly with zero Node.js footprint in runtime layer.
- **Rollback Consideration:** Revert `Dockerfile` to single-stage Python build.

---

## 3. Exact File Structure Inventory

```text
PlayOrderBot/
|-- app/
|   |-- webhook.py                             # [MODIFIED] Added route interception for /api/admin/* and /admin/*
|   |-- handlers/
|   |   |-- admin_api.py                       # [NEW] REST dispatcher, HMAC verification, session & nonce manager
|   |   |-- user_handlers.py                   # [MODIFIED] Added conditional WebApp button to /start & /menu
|   |   +-- keyboards.py                       # [MODIFIED] WebAppInfo inline button helper
|   +-- services/
|       +-- admin_dashboard_service.py         # [NEW] Read-only analytics queries, caching, Asia/Dhaka day boundaries
|
|-- web/                                       # [NEW DIRECTORY]
|   |-- package.json                           # React 18, Vite, Tailwind, Chart.js dependencies
|   |-- vite.config.js                         # Base: '/admin/', outDir: 'dist', dev proxy
|   |-- tailwind.config.js                     # TMA theme variable color bindings
|   |-- postcss.config.js                      # PostCSS plugins
|   |-- index.html                             # Entry HTML with Telegram SDK script
|   +-- src/
|       |-- main.jsx                           # React DOM entry point
|       |-- App.jsx                            # Shell layout, auth state machine
|       |-- index.css                          # Tailwind directives & TMA CSS variables
|       |-- api/
|       |   +-- client.js                      # Fetch client with Bearer token injection
|       |-- components/
|       |   |-- common/
|       |   |   |-- Header.jsx                 # App bar, admin profile, sync badge
|       |   |   |-- DateFilter.jsx             # Period selector (Today, 7D, 30D)
|       |   |   |-- RefreshControl.jsx         # Pull-to-refresh with 5s cooldown
|       |   |   +-- LoadingSkeleton.jsx        # Shimmer cards during API fetch
|       |   |-- dashboard/
|       |   |   |-- KpiGrid.jsx                # Responsive 6-card KPI container
|       |   |   |-- MetricCard.jsx             # Individual metric card
|       |   |   +-- QueueStatusGauge.jsx       # Visual queue health status
|       |   |-- charts/
|       |   |   |-- ChartPanel.jsx             # Tabbed chart container
|       |   |   |-- OrderVolumeChart.jsx       # Bar chart for orders
|       |   |   |-- PayoutTrendChart.jsx       # Line chart for BDT payouts
|       |   |   +-- chartConfig.js             # Global Chart.js theme options
|       |   +-- activity/
|       |       +-- ActivityFeed.jsx           # Recent orders and payouts stream
|       |-- hooks/
|       |   |-- useTelegramAuth.js             # initData handshake, sessionStorage token management
|       |   +-- useThemeSync.js                # Syncs Telegram themeChanged events
|       +-- utils/
|           |-- currency.js                    # Formats minor paisa into BDT strings (৳)
|           +-- dateUtils.js                   # Formats Asia/Dhaka timestamps
|
|-- tests/
|   |-- test_admin_routing.py                  # [NEW] Tests /health, /webhook, /api/admin, /admin routing
|   |-- test_tma_auth.py                       # [NEW] Tests HMAC verification and admin ID authorization
|   |-- test_session_security.py               # [NEW] Tests replay rejection, session lifecycle, 8h cap
|   |-- test_admin_overview_api.py             # [NEW] Tests /api/admin/overview schema & caching
|   |-- test_firestore_analytics_queries.py    # [NEW] Tests DAU/WAU/MAU intervals & approval rate
|   |-- test_charts_api.py                     # [NEW] Tests /api/admin/charts buckets
|   |-- test_activity_api.py                   # [NEW] Tests /api/admin/recent-activity masking
|   |-- test_admin_security_suite.py           # [NEW] Automated security edge-case suite
|   +-- test_admin_bot_integration.py          # [NEW] Tests bot inline button visibility for admins
|
|-- Dockerfile                                 # [MODIFIED in Phase 13] Multi-stage build
|-- docs/admin-control-center/
    |-- module-01-dashboard-analytics.md       # [DOCUMENTATION]
    |-- MODULE-01-IMPLEMENTATION-READINESS.md  # [DOCUMENTATION]
    |-- MODULE-01-FINAL-TECHNICAL-AUDIT.md     # [DOCUMENTATION]
    +-- MODULE-01-IMPLEMENTATION-MASTER-CHECKLIST.md # [THIS FILE]
```

---

## 4. Mandatory Security Safeguards Specification

| Safeguard | Implementation Mechanism | Enforcement Location |
| :--- | :--- | :--- |
| **Single Active Session per Admin ID** | `AdminSessionManager` purges any prior session token for `user_id` when a new valid handshake is executed. | `app/handlers/admin_api.py` |
| **Atomic Nonce Registration** | Check-and-insert into `_SEEN_NONCES` is synchronized using `threading.Lock()`. | `app/handlers/admin_api.py` |
| **Nonce Capacity Limit** | `MAX_NONCE_ENTRIES = 1000`. Returns `503 Service Unavailable` on overflow. Never silently evicts unexpired nonces. | `app/handlers/admin_api.py` |
| **initData Freshness** | Validates $\text{now} - \text{auth\_date} \le 300\text{s}$. Rejects future timestamps $> 30\text{s}$. | `app/handlers/admin_api.py` |
| **Constant-Time Comparison** | Uses `hmac.compare_digest()` for all hash and secret comparisons. | `app/handlers/admin_api.py` |
| **Session Expiration** | 30-minute idle timeout. Absolute 8-hour session cap enforced on refresh. | `app/handlers/admin_api.py` |
| **Tab-Scoped Reloads** | Frontend reuses `sessionStorage` Bearer token on reload; `initData` is never resubmitted. | `web/src/hooks/useTelegramAuth.js` |
| **Strict Content Security Policy** | Delivers CSP header with `connect-src 'self'`, `script-src 'self'`, and `frame-ancestors https://*.telegram.org`. | `app/webhook.py` |
| **Admin Authorization Check** | Every protected endpoint asserts `AppConfig.is_admin(session.user_id)`. Non-admins receive `403`. | `app/handlers/admin_api.py` |
| **Zero Balance Writes** | Dashboard service executes read-only Firestore queries. Zero write methods called. | `app/services/admin_dashboard_service.py` |
| **Process Restart Limitation** | Acknowledged in documentation: in-memory state resets on container restart; admin re-authenticates via bot button. | System architecture |

---

## 5. Existing System Protection & Invariants

The following invariants must be verified after every phase:
1. **Telegram Webhook:** `POST /webhook` continues to validate `X-Telegram-Bot-Api-Secret-Token` and forward updates with $< 2\text{ms}$ dispatch latency.
2. **Health Probe:** `GET /health` responds immediately with `200 OK` (`HEALTH_JSON`).
3. **Database Records:** Zero documents in `balances`, `orders`, `withdrawals`, or `ledger_transactions` are created, updated, or deleted by dashboard calls.
4. **User Experience:** Regular bot users never receive or see the `📊 Admin Control Center` button.
5. **Existing Test Suite:** All 406 existing unit and integration tests remain 100% passing.

---

## 6. Pre-Deployment Sign-Off Checklist

Before any code is deployed to Render or released to production:

- [ ] All 13 phases completed and checked off.
- [ ] All 10 security test cases in `tests/test_admin_security_suite.py` pass.
- [ ] All 406 baseline regression tests pass (`python -m unittest discover -s tests`).
- [ ] Active Render production URL verified from Render Dashboard (`playorderbot-83v8.onrender.com` vs default).
- [ ] `npm run build` produces clean distribution in `web/dist/`.
- [ ] Docker multi-stage build verified locally.
- [ ] Mini App URL configured in Telegram `@BotFather` using verified domain.
- [ ] Admin verification performed inside Telegram client on iOS, Android, and Desktop.
