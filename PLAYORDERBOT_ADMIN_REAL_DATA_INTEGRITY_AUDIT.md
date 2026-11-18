# PlayOrderBot Admin Panel — Real Data Integrity & Fake Data Audit

**Project:** PlayOrderBot Admin Control Center  
**Repository Path:** `C:\Users\UseR\PlayOrderBot`  
**Target Environment:** Render Production (`srv-dbqsjcou01pc73d80bjg`)  
**Production URL:** `https://playorderbot-83v8.onrender.com/admin`  
**Audit Date:** November 17, 2026  
**Auditor:** Quality Assurance & System Architecture Auditor  
**Audit Scope:** All 12 Admin Panel Modules, APIs, Services, and Firestore Collections  

---

## Executive Audit Summary & Forensic Verdict

A comprehensive forensic audit of every displayed value and calculation across all 12 modules of the PlayOrderBot Admin Control Center was executed. The audit traced the complete data pipeline:

$$\text{Production Firestore} \longrightarrow \text{Backend Service / Repo} \longrightarrow \text{Admin API Dispatcher} \longrightarrow \text{Frontend React Component}$$

### Critical Findings Overview

> [!CAUTION]
> **Severe Findings Summary:**
> 1. **Financial Metric Misattribution in Dashboard:** The "Confirmed Order Volume" metric card and chart line in `DashboardPage.jsx` do **NOT** display order volume; they are mapped to `total_paid_bdt` (the sum of completed withdrawal payouts)! Withdrawal disbursements are being presented to administrators as earned order revenue.
> 2. **Fabricated WAU Metric:** Weekly Active Users (`wau`) in `DashboardPage.jsx` is hardcoded in `admin_api.py` to simply duplicate Daily Active Users (`"wau": kpis.get("active_users_dau", 0)`).
> 3. **Field Mapping Bug Suppressing Order Actions:** Firestore stores `submission_status`, but `OrdersPage.jsx` checks `order.status`. Because the backend does not alias `submission_status` to `status`, `order.status` is `undefined`, causing action buttons in the review modal to fail to render.
> 4. **Seven Modules Are Completely Fabricated Mock Data:** Modules 5, 6, 7, 8, 9, 11, and 12 display hardcoded static arrays in their frontend JSX. Fictional identities (`@pro_trader`, `@topbuyer`, `bKash Merchant Pool`, `Support Operator A (ID: 987654321)`, `DSP-102`, `LOG-771..769`, `~1,420 users`) are completely invented and have zero connection to production Firestore records.
> 5. **Contradictory Settings Defaults:** `SettingsPage.jsx` displays minimum withdrawal as `৳100 BDT`, whereas the authoritative backend configuration in `SettingsService` enforces `৳300 BDT` (`min_payout_bdt_paisa = 30000`).

---

## 1. Master Data Integrity Classification Matrix (All 12 Modules)

| # | Module Name | UI Component / Metric | Data Source | Classification | Primary Integrity Issue / Evidence |
|---|---|---|---|:---:|---|
| 1 | **Dashboard** | System Status Badge | `queue_health.status` | **`VERIFIED REAL DATA`** | Derived from actual pending orders & payouts count. |
| 1 | **Dashboard** | Confirmed Order Volume | `kpis.total_paid_bdt` | **`INCORRECT DATA`** | **Severe:** Payout disbursements mapped to Order Volume (`admin_api.py:2951`). |
| 1 | **Dashboard** | Total Volume Subtext | `kpis.total_paid_bdt` | **`INCORRECT DATA`** | Duplicates withdrawal disbursements (`admin_api.py:2952`). |
| 1 | **Dashboard** | Pending Orders Queue | `kpis.pending_orders` | **`VERIFIED REAL DATA`** | Real count of `orders` where `submission_status == 'PENDING_REVIEW'`. |
| 1 | **Dashboard** | Pending Withdrawals Count | `kpis.pending_withdrawals` | **`VERIFIED REAL DATA`** | Real count of active status payouts from `withdrawals`. |
| 1 | **Dashboard** | Pending Withdrawals BDT | `kpis.total_reserved_bdt` | **`INCORRECT DATA`** | Uses user reserved vault balance instead of summing pending payout amounts. |
| 1 | **Dashboard** | Active Users DAU | `kpis.active_users_dau` | **`VERIFIED REAL DATA`** | Distinct user IDs with $\ge 1$ order submitted in period. |
| 1 | **Dashboard** | Active Users WAU | `kpis.active_users_dau` | **`INCORRECT DATA`** | Fake metric: `wau` is hardcoded duplicate of `dau` (`admin_api.py:2943`). |
| 1 | **Dashboard** | Total Registered Users | `kpis.total_users` | **`VERIFIED REAL DATA`** | Real document count from `users` collection. |
| 1 | **Dashboard** | User Balances in Vault | `total_user_balance_bdt` | **`PARTIAL / RISK`** | Sum of `balances`, but ignores docs using `balance_minor` field name. |
| 1 | **Dashboard** | Daily Volume Chart | `order_volume_bdt` / `disbursements_bdt` | **`INCORRECT DATA`** | Falls back to plotting withdrawal payouts instead of order revenue. |
| 1 | **Dashboard** | Recent Activity Stream | `get_recent_activity()` | **`VERIFIED REAL DATA`** | Aggregated from real `orders`, `withdrawals`, `audit_logs`. |
| 2 | **Orders** | Order Code, User ID, Date | `repo.list_orders_paginated` | **`VERIFIED REAL DATA`** | Queried from production `orders` collection. |
| 2 | **Orders** | Order Status & Actions | `order.status` | **`INCORRECT DATA`** | Backend returns `submission_status`; frontend checks `order.status` (`undefined`). |
| 2 | **Orders** | Reward Amount (BDT) | `reward_amount_bdt` / `minor` | **`VERIFIED REAL DATA`** | Queried from production `orders` collection. |
| 3 | **Users** | Telegram ID, Name, Username | `repo.list_users_paginated` | **`VERIFIED REAL DATA`** | Queried from production `users` collection. |
| 3 | **Users** | Available & Pending Balance | `get_user_balance()` | **`VERIFIED REAL DATA`** | Queried from production `balances` collection. |
| 3 | **Users** | Saved Payment Methods | `payment_methods_masked` | **`MISSING DATA`** | Masked unconditionally in backend; completely missing from UI. |
| 3 | **Users** | Referral Count & History | *None* | **`MISSING DATA`** | Not exposed in user profile payload or UI. |
| 3 | **Users** | Lifetime Earnings | `lifetime_credited_bdt` | **`MISSING DATA`** | Calculated on backend, but omitted from frontend modal. |
| 4 | **Withdrawals** | Payout Code, User ID, Amount | `repo.list_withdrawals_paginated` | **`VERIFIED REAL DATA`** | Queried from production `withdrawals` collection. |
| 4 | **Withdrawals** | Queue Position (FIFO) | Computed in `admin_api.py` | **`VERIFIED REAL DATA`** | Sorted strictly by `created_at ASC` for pending requests. |
| 4 | **Withdrawals** | Payment Method Badge | `payment_method` normalization | **`VERIFIED REAL DATA`** | Normalized across legacy fields (`method`, `channel`, etc.). |
| 4 | **Withdrawals** | Full Account Reveal | `/reveal-account` | **`VERIFIED REAL DATA`** | Super Admin authenticated, rate-limited, logged to `audit_logs`. |
| 5 | **Payment Methods** | All 4 Gateway Rails & Fees | Hardcoded in JSX | **`MOCK / HARDCODED DATA`** | Static mock array (`PaymentMethodsPage.jsx:8-13`). Zero API calls. |
| 6 | **Financial Ledger** | Ledger Entries (`TX-4901..4899`) | Hardcoded in JSX | **`MOCK / HARDCODED DATA`** | Fictional accounts (`@pro_trader`, `bKash Pool`). Zero API calls. |
| 6 | **Financial Ledger** | "Ledger Balanced" Status | Hardcoded in JSX | **`MOCK / HARDCODED DATA`** | Static green badge. No actual ledger reconciliation performed. |
| 7 | **Refunds & Disputes**| Dispute Case (`DSP-102`) | Hardcoded in JSX | **`MOCK / HARDCODED DATA`** | Fictional case (`ORD-9838`, `@anon_99`). Zero API calls. |
| 8 | **Broadcast** | Target Audience `~1,420` | Hardcoded in JSX | **`MOCK / HARDCODED DATA`** | Static string on button. No connection to real user count. |
| 8 | **Broadcast** | Dispatch Actions | Dead buttons | **`BACKEND/API ERROR`** | No API client or backend handler (`501 Not Implemented`). |
| 9 | **Reports** | Report Cards & "Last Run" | Hardcoded in JSX | **`MOCK / HARDCODED DATA`** | Fake run dates (`Today, 06:00`). "Export" buttons do nothing. |
| 10| **Bot Settings** | Min Withdrawal `৳100` | Hardcoded in JSX | **`INCORRECT DATA`** | Fictional default; backend default is `৳300` (`min_payout_bdt_paisa: 30000`). |
| 10| **Bot Settings** | Maintenance Mode Checkbox | Local React state | **`MOCK / HARDCODED DATA`** | Disconnected from Firestore `settings` collection. Save button dead. |
| 10| **Bot Settings** | Change Admin Password | `/auth/password/change` | **`VERIFIED REAL DATA`** | Real backend verification, hash rotation, session revocation. |
| 11| **Roles & RBAC** | Admin Table (`Zubair`, `Operator A`) | Hardcoded in JSX | **`MOCK / HARDCODED DATA`** | Fictional admin ID `987654321`. Zero API calls. |
| 12| **Audit Trail** | Event Logs (`LOG-771..769`) | Hardcoded in JSX | **`MOCK / HARDCODED DATA`** | Fictional IPs & actors (`Security Guard`, `System Worker`). Zero API calls. |

---

## 2. Deep Forensic Audit by Module

### Module 1: Dashboard (`DashboardPage.jsx`)

#### Data Point 1.1: Confirmed Order Volume & Total Volume Subtext
- **Frontend Code:** [DashboardPage.jsx](file:///C:/Users/UseR/PlayOrderBot/web/src/pages/DashboardPage.jsx#L256-L263)
  ```javascript
  title: 'Confirmed Order Volume',
  value: `৳${(overview.confirmed_volume_bdt || 0).toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 })} BDT`,
  subtext: `Total: ৳${(overview.total_volume_bdt || 0).toLocaleString()} BDT`,
  ```
- **API Response:** `GET /api/admin/overview?period=today`
- **Backend Code:** [admin_api.py](file:///C:/Users/UseR/PlayOrderBot/app/handlers/admin_api.py#L2951-L2955)
  ```python
  "total_volume_bdt": kpis.get("total_paid_bdt", 0.0),
  "confirmed_volume_bdt": kpis.get("total_paid_bdt", 0.0),
  "total_withdrawn_bdt": kpis.get("total_paid_bdt", 0.0),
  ```
- **Backend Service Calculation:** [admin_dashboard_service.py](file:///C:/Users/UseR/PlayOrderBot/app/services/admin_dashboard_service.py#L309-L337)
  ```python
  total_paid_bdt = Decimal("0.0")
  for w in withdrawals:
      status = (w.get("status") or "").upper()
      amt_bdt = Decimal(str(amt_minor)) / Decimal("100")
      if status == "PAID":
          total_paid_bdt += amt_bdt
  ```
- **Classification:** **`INCORRECT DATA`**
- **Root Cause Evidence:** `total_paid_bdt` is the cumulative sum of paid **WITHDRAWALS** (payouts to users), not order volume! The backend dispatcher mapped `confirmed_volume_bdt` and `total_volume_bdt` directly to withdrawal payouts. The dashboard card titled "Confirmed Order Volume" is actually showing user payouts.
- **Required Fix:** Calculate `confirmed_order_volume_bdt` by summing `reward_amount_bdt` or `order_value_usd` from `orders` where `submission_status == 'APPROVED'`.

---

#### Data Point 1.2: Weekly Active Users (WAU)
- **Frontend Code:** [DashboardPage.jsx](file:///C:/Users/UseR/PlayOrderBot/web/src/pages/DashboardPage.jsx#L283-L287)
  ```javascript
  value: `${overview.dau || 0} DAU`,
  subtext: `${overview.wau || 0} WAU • ${(overview.total_users || 0).toLocaleString()} Total`,
  ```
- **API Response:** `GET /api/admin/overview`
- **Backend Code:** [admin_api.py](file:///C:/Users/UseR/PlayOrderBot/app/handlers/admin_api.py#L2942-L2945)
  ```python
  "dau": kpis.get("active_users_dau", 0),
  "wau": kpis.get("active_users_dau", 0),
  "active_users": kpis.get("active_users_dau", 0),
  ```
- **Classification:** **`INCORRECT DATA`**
- **Root Cause Evidence:** The backend never queries or aggregates a 7-day distinct active user window for `wau`. It simply clones the 1-day `active_users_dau` value into `wau`.
- **Required Fix:** Query distinct user IDs submitting orders or interacting with the bot over the rolling 7-day window.

---

#### Data Point 1.3: User Balances in Vault
- **Frontend Code:** [DashboardPage.jsx](file:///C:/Users/UseR/PlayOrderBot/web/src/pages/DashboardPage.jsx#L352)
  ```javascript
  User Balances in Vault: ৳{(overview.total_user_balances_bdt || 0).toLocaleString()} BDT
  ```
- **Backend Service Calculation:** [admin_dashboard_service.py](file:///C:/Users/UseR/PlayOrderBot/app/services/admin_dashboard_service.py#L339-L343)
  ```python
  total_available_paisa = sum(int(b.get("available_paisa") or 0) for b in balances)
  total_reserved_paisa = sum(int(b.get("reserved_paisa") or 0) for b in balances)
  total_available_bdt = float(Decimal(str(total_available_paisa)) / Decimal("100"))
  total_reserved_bdt = float(Decimal(str(total_reserved_paisa)) / Decimal("100"))
  ```
- **Firestore Collection:** `balances`
- **Classification:** **`PARTIAL / FIELD MISMATCH RISK`**
- **Root Cause Evidence:** In `firestore_repo.py` and `admin_api.py:3265`, balances frequently use `balance_minor` and `pending_minor` as field names. In `admin_dashboard_service.py`, it only checks `b.get("available_paisa")` and `b.get("reserved_paisa")`. Any balance document storing `balance_minor` evaluates to `0`, resulting in an under-reported vault balance total.
- **Required Fix:** Normalize `int(b.get("available_paisa") or b.get("balance_minor") or 0)`.

---

#### Data Point 1.4: Volume Velocity Analytics Chart
- **Frontend Code:** [DashboardPage.jsx](file:///C:/Users/UseR/PlayOrderBot/web/src/pages/DashboardPage.jsx#L166-L170)
  ```javascript
  const rawVolumeData = charts?.datasets?.order_volume_bdt || charts?.datasets?.disbursements_bdt;
  ```
- **Backend Code:** [admin_api.py](file:///C:/Users/UseR/PlayOrderBot/app/handlers/admin_api.py#L2987-L2992)
  ```python
  if "order_volume_bdt" not in ds and "disbursements_bdt" in ds:
      ds["order_volume_bdt"] = list(ds["disbursements_bdt"])
  ```
- **Classification:** **`INCORRECT DATA`**
- **Root Cause Evidence:** If `order_volume_bdt` is missing from the charts dataset, `admin_api.py` copies `disbursements_bdt` (withdrawal payouts) into `order_volume_bdt`. The line chart displayed to the user as "Confirmed Volume (BDT)" actually plots withdrawal disbursements.
- **Required Fix:** Ensure `order_volume_bdt` is strictly calculated from approved orders in `admin_dashboard_service.py`.

---

### Module 2: Orders (`OrdersPage.jsx`)

#### Data Point 2.1: Order Table Status & Modal Actions
- **Frontend Code:** [OrdersPage.jsx](file:///C:/Users/UseR/PlayOrderBot/web/src/pages/OrdersPage.jsx#L340-L375)
  ```javascript
  const expired = order.status === 'PENDING_REVIEW' && isOrderExpired(order.purchase_date);
  ...
  <TableCell>{getStatusBadge(order.status)}</TableCell>
  ```
  Modal:
  ```javascript
  {selectedOrder.status === 'PENDING_REVIEW' ? (
    // Render Review Note, Reward Input, Approve, Reject buttons
  ) : (
    // Render Archived Decision
  )}
  ```
- **Backend Handler:** [admin_api.py](file:///C:/Users/UseR/PlayOrderBot/app/handlers/admin_api.py#L3028-L3045)
  ```python
  orders_list, total = repo.list_orders_paginated(...)
  return 200, base_headers, _safe_json_dumps({
      "success": True, "orders": orders_list, "total": total, ...
  })
  ```
- **Firestore Document Fields in `orders` Collection:**
  Stored by `order_service.py:400` as `"submission_status": "PENDING_REVIEW"` or `"APPROVED"`. The field name is `submission_status`, **not** `status`.
- **Classification:** **`INCORRECT DATA / FIELD MAPPING BUG`**
- **Root Cause Evidence:**
  1. `list_orders_paginated()` in `firestore_repo.py` streams documents containing `submission_status`.
  2. `admin_api.py` sends `orders_list` directly to the frontend without aliasing `order["status"] = order.get("submission_status")`.
  3. In `OrdersPage.jsx`, `order.status` evaluates to `undefined`.
  4. In the table, `{getStatusBadge(undefined)}` falls through to the default neutral badge and renders blank.
  5. In the modal, `{selectedOrder.status === 'PENDING_REVIEW'}` evaluates to `false`, causing the review and approve/reject form to **never appear**, locking out order management!
- **Required Fix:** In `admin_api.py`, normalize every order with `o["status"] = o.get("submission_status") or o.get("status")`.

---

### Module 3: Users (`UsersPage.jsx`)

#### Data Point 3.1: User Directory Table
- **Frontend Code:** [UsersPage.jsx](file:///C:/Users/UseR/PlayOrderBot/web/src/pages/UsersPage.jsx#L280-L315)
  - Telegram ID: `u.user_id`
  - Name: `u.first_name` `u.last_name`
  - Username: `@${u.username}`
  - Available Balance: `(u.balance_minor || 0) / 100`
  - Status: `u.status`
- **Backend Query:** [admin_api.py](file:///C:/Users/UseR/PlayOrderBot/app/handlers/admin_api.py#L3249-L3282) calling `repo.list_users_paginated()`
- **Firestore Collections:** `users` and `balances`
- **Classification:** **`VERIFIED REAL DATA`**
- **Evidence:** Real Firestore stream with pagination and live balance lookup.

---

#### Data Point 3.2: Saved Payment Methods (Super Admin Visibility)
- **Frontend Code:** [UsersPage.jsx](file:///C:/Users/UseR/PlayOrderBot/web/src/pages/UsersPage.jsx#L360-L396)
  - The profile modal contains **no elements** rendering saved payment methods.
- **Backend Code:** [admin_api.py](file:///C:/Users/UseR/PlayOrderBot/app/handlers/admin_api.py#L3321-L3334)
  ```python
  p_methods = repo.get_user_payment_methods(target_user_id)
  masked_methods = {k: mask_wallet_account(v) for k, v in p_methods.items() if v}
  u_dict["payment_methods_masked"] = masked_methods
  ```
- **Firestore Collection:** `payment_methods`
- **Classification:** **`MISSING DATA / UNNECESSARY MASKING`**
- **Root Cause Evidence:** The backend masks all payment methods unconditionally, even when requested by a Super Admin, and the frontend completely omits the payment details card.
- **Required Fix:** Return unmasked `payment_methods` for Super Admin and render a dedicated "Saved Payment Rails" card in the UI.

---

#### Data Point 3.3: Referral Network Information
- **Frontend Code:** [UsersPage.jsx](file:///C:/Users/UseR/PlayOrderBot/web/src/pages/UsersPage.jsx)
  - No referral stats, badges, or tabs exist in the UI.
- **Backend Code:** `admin_api.py:3323-3344`
  - Omitted from `u_dict` in `GET /api/admin/users/{user_id}`.
- **Classification:** **`MISSING DATA`**
- **Root Cause Evidence:** `firestore_repo.count_referrals(telegram_id)` exists in Python, but is never invoked by `admin_api.py` for user profiles.

---

### Module 4: Withdrawals (`WithdrawalsPage.jsx`)

#### Data Point 4.1: Queue Position (FIFO)
- **Frontend Code:** [WithdrawalsPage.jsx](file:///C:/Users/UseR/PlayOrderBot/web/src/pages/WithdrawalsPage.jsx)
  - Queue Position Badge (`#1`, `#2`, etc.).
- **Backend Query:** [admin_api.py](file:///C:/Users/UseR/PlayOrderBot/app/handlers/admin_api.py#L3473-L3523)
  ```python
  active_statuses = {"REQUESTED", "UNDER_REVIEW", "APPROVED", "PROCESSING", "PENDING"}
  ...
  w["queue_position"] = offset + idx + 1
  ```
- **Firestore Collection:** `withdrawals`
- **Classification:** **`VERIFIED REAL DATA`**
- **Evidence:** Ordered strictly by `created_at ASC` in `firestore_repo.py:2259`.

---

#### Data Point 4.2: Payment Method Badge & Destination Account
- **Frontend Code:** [WithdrawalsPage.jsx](file:///C:/Users/UseR/PlayOrderBot/web/src/pages/WithdrawalsPage.jsx)
  - Branded badge (`bKash`, `Nagad`, `Bank`, `Binance`, or fallback `Method unavailable`).
  - Masked account with Super Admin Reveal & Copy button.
- **Backend Handlers:** `GET /api/admin/withdrawals` and `POST /api/admin/withdrawals/{payout_code}/reveal-account`
- **Classification:** **`VERIFIED REAL DATA`**
- **Evidence:** Normalized directly from Firestore `withdrawals` records; reveal endpoint enforces Super Admin authorization and logs to `audit_logs`.

---

### Module 5: Payment Methods (`PaymentMethodsPage.jsx`)

#### Data Point 5.1: Payment Gateway Cards
- **Frontend Code:** [PaymentMethodsPage.jsx](file:///C:/Users/UseR/PlayOrderBot/web/src/pages/PaymentMethodsPage.jsx#L8-L13)
  ```javascript
  const methods = [
    { id: 'bkash_merchant', name: 'bKash Merchant Gateway', type: 'Automated Checkout', status: 'active', fee: '1.5%' },
    { id: 'nagad_personal', name: 'Nagad Personal / Manual Send', type: 'Manual Reference Code', status: 'active', fee: '0.0%' },
    { id: 'rocket_manual', name: 'DBBL Rocket', type: 'Manual Reference Code', status: 'active', fee: '0.0%' },
    { id: 'upay_manual', name: 'Upay P2P', type: 'Manual Reference Code', status: 'maintenance', fee: '0.0%' },
  ];
  ```
- **API Call:** None. `web/src/api/client.js` has no payment methods client.
- **Backend Route:** `/api/admin/payment-methods` returns `501 Not Implemented`.
- **Classification:** **`MOCK / HARDCODED DATA`**
- **Root Cause Evidence:** The entire screen is a static array embedded in the JSX file. The buttons "Add Method" and "Configure" have no `onClick` handlers.

---

### Module 6: Financial Ledger (`LedgerPage.jsx`)

#### Data Point 6.1: Double-Entry Ledger Table
- **Frontend Code:** [LedgerPage.jsx](file:///C:/Users/UseR/PlayOrderBot/web/src/pages/LedgerPage.jsx#L8-L12)
  ```javascript
  const entries = [
    { id: 'TX-4901', account: 'User Balance: @pro_trader', type: 'Credit', amountBDT: 1500, ref: 'Order #ORD-9841', balanceBDT: 3450, time: '10m ago' },
    { id: 'TX-4900', account: 'bKash Merchant Pool', type: 'Debit', amountBDT: 1500, ref: 'Order #ORD-9841 Payment', balanceBDT: 142300, time: '10m ago' },
    { id: 'TX-4899', account: 'User Balance: @topbuyer', type: 'Debit', amountBDT: 2000, ref: 'Withdrawal #WTH-201', balanceBDT: 850, time: '3h ago' },
  ];
  ```
- **API Call:** None.
- **Backend Route:** `/api/admin/ledger` returns `501 Not Implemented`.
- **Classification:** **`MOCK / HARDCODED DATA`**
- **Root Cause Evidence:** Fictional accounts (`@pro_trader`, `@topbuyer`, `bKash Merchant Pool`) and hardcoded balances (`142300`, `3450`). The badge claiming "Ledger Balanced (Zero Discrepancy)" is a hardcoded string. Meanwhile, real transactions in the production Firestore collection `ledger_transactions` are never read.

---

### Module 7: Refunds & Disputes (`RefundsPage.jsx`)

#### Data Point 7.1: Disputes Table
- **Frontend Code:** [RefundsPage.jsx](file:///C:/Users/UseR/PlayOrderBot/web/src/pages/RefundsPage.jsx#L9-L11)
  ```javascript
  const disputes = [
    { id: 'DSP-102', orderId: 'ORD-9838', user: '@anon_99', reason: 'Incorrect voucher code received', amountBDT: 1200, status: 'in_review', date: 'Yesterday' },
  ];
  ```
- **API Call:** None.
- **Backend Route:** `/api/admin/disputes` returns `501 Not Implemented`.
- **Classification:** **`MOCK / HARDCODED DATA`**
- **Root Cause Evidence:** Hardcoded mock row with fake IDs `DSP-102`, `ORD-9838`, `@anon_99`. The "Approve Refund" and "Dismiss" buttons have no handlers. Real disputes stored in Firestore collection `disputes` are ignored.

---

### Module 8: Broadcast (`BroadcastPage.jsx`)

#### Data Point 8.1: Audience Target & Dispatch
- **Frontend Code:** [BroadcastPage.jsx](file:///C:/Users/UseR/PlayOrderBot/web/src/pages/BroadcastPage.jsx#L31-L33)
  ```javascript
  { id: 'all', label: 'All Users (~1,420)' },
  { id: 'active', label: 'Active Buyers Only' },
  { id: 'admins', label: 'Admins Only (Test)' },
  ```
- **API Call:** None.
- **Backend Route:** `/api/admin/broadcast` returns `501 Not Implemented`.
- **Classification:** **`MOCK / HARDCODED DATA`**
- **Root Cause Evidence:** The label string `~1,420` is hardcoded into the component. The action buttons "Send Test to Self" and "Dispatch Broadcast" have no `onClick` handlers.

---

### Module 9: Reports & Analytics (`ReportsPage.jsx`)

#### Data Point 9.1: Report Export Cards
- **Frontend Code:** [ReportsPage.jsx](file:///C:/Users/UseR/PlayOrderBot/web/src/pages/ReportsPage.jsx#L8-L11)
  ```javascript
  const reports = [
    { title: 'Daily Revenue & Volume Statement', format: 'PDF / CSV', period: 'Daily 00:00 - 23:59', lastRun: 'Today, 06:00' },
    { title: 'User Payout & Withdrawal Audit', format: 'Excel (XLSX)', period: 'Weekly', lastRun: 'Yesterday' },
    { title: 'BDT Reconciliation & Discrepancy Log', format: 'PDF', period: 'Monthly', lastRun: 'Nov 1, 2026' },
  ];
  ```
- **API Call:** None.
- **Backend Route:** `/api/admin/reports` returns `501 Not Implemented`.
- **Classification:** **`MOCK / HARDCODED DATA`**
- **Root Cause Evidence:** Fictional last run timestamps (`Today, 06:00`, `Yesterday`). The "Export" buttons have no `onClick` handlers. The real PDF generation service in [pdf_service.py](file:///C:/Users/UseR/PlayOrderBot/app/services/pdf_service.py) is unexposed.

---

### Module 10: Bot Settings (`SettingsPage.jsx`)

#### Data Point 10.1: Operational Limits (Min/Max Payout)
- **Frontend Code:** [SettingsPage.jsx](file:///C:/Users/UseR/PlayOrderBot/web/src/pages/SettingsPage.jsx#L10-L12)
  ```javascript
  const [minWithdrawal, setMinWithdrawal] = useState('100');
  const [maxWithdrawal, setMaxWithdrawal] = useState('25000');
  const [maintenanceMode, setMaintenanceMode] = useState(false);
  ```
- **Authoritative Backend Value:** [settings_service.py](file:///C:/Users/UseR/PlayOrderBot/app/services/settings_service.py#L17)
  ```python
  "min_payout_bdt_paisa": "30000",  # Equivalent to 300.00 BDT
  ```
- **Classification:** **`INCORRECT DATA / CONTRADICTORY DEFAULTS`**
- **Root Cause Evidence:** The frontend displays minimum withdrawal as `৳100 BDT`, but the backend bot enforces `৳300 BDT`. The "Save Settings" button has no `onClick` handler. Settings are not read from or saved to Firestore `settings`.

---

#### Data Point 10.2: Admin Password Security Form
- **Frontend Code:** [SettingsPage.jsx](file:///C:/Users/UseR/PlayOrderBot/web/src/pages/SettingsPage.jsx#L46)
  ```javascript
  const res = await passwordApi.change(currentPassword, newPassword, confirmPassword);
  ```
- **API Endpoint:** `POST /api/admin/auth/password/change`
- **Firestore Collections:** `admin_sessions` and `settings`
- **Classification:** **`VERIFIED REAL DATA`**
- **Evidence:** Fully verified backend route validating current password against PBKDF2/argon2 hashes, rotating hashes, and revoking active sessions.

---

### Module 11: Admin Roles & RBAC (`RolesPage.jsx`)

#### Data Point 11.1: Administrators Table
- **Frontend Code:** [RolesPage.jsx](file:///C:/Users/UseR/PlayOrderBot/web/src/pages/RolesPage.jsx#L9-L12)
  ```javascript
  const admins = [
    { id: 1815918735, name: 'Zubair (Owner)', role: 'Super Admin', permissions: 'Full System Access', status: 'active' },
    { id: 987654321, name: 'Support Operator A', role: 'Support Agent', permissions: 'Orders & Disputes Only', status: 'active' },
  ];
  ```
- **API Call:** None.
- **Backend Route:** `/api/admin/roles` returns `501 Not Implemented`.
- **Classification:** **`MOCK / HARDCODED DATA`**
- **Root Cause Evidence:** `Support Operator A` with ID `987654321` is completely fabricated sample data. The "Add Admin" and "Edit Role" buttons do nothing.

---

### Module 12: Audit Trail (`AuditTrailPage.jsx`)

#### Data Point 12.1: Audit Event Logs
- **Frontend Code:** [AuditTrailPage.jsx](file:///C:/Users/UseR/PlayOrderBot/web/src/pages/AuditTrailPage.jsx#L8-L12)
  ```javascript
  const auditLogs = [
    { id: 'LOG-771', admin: 'Zubair (@zubair)', action: 'Approved Withdrawal #WTH-201 (৳2,000)', ip: '103.114.***.***', time: '3h ago', severity: 'info' },
    { id: 'LOG-770', admin: 'System Worker', action: 'Settled Order #ORD-9840 via bKash IPN', ip: 'internal', time: '4h ago', severity: 'info' },
    { id: 'LOG-769', admin: 'Security Guard', action: 'Blocked duplicate replay attempt for non-admin user', ip: '202.4.***.***', time: '6h ago', severity: 'warning' },
  ];
  ```
- **API Call:** None.
- **Backend Route:** `/api/admin/audit-logs` returns `501 Not Implemented`.
- **Classification:** **`MOCK / HARDCODED DATA`**
- **Root Cause Evidence:** Fictional event IDs `LOG-771..769`, fake IP addresses, and mock actors. The real Firestore collection `audit_logs` (which receives records from `aud_svc.log()`) has no query API to serve the frontend.

---

## 3. Financial Data Integrity Analysis

```mermaid
flowchart TD
    subgraph UI_Dashboard["Dashboard UI"]
        UI_Vol["Card: 'Confirmed Order Volume'"]
        UI_Chart["Chart: 'Confirmed Volume (BDT)'"]
        UI_Bal["Label: 'User Balances in Vault'"]
    end

    subgraph Backend_AdminAPI["admin_api.py (Lines 2951, 2989)"]
        BUG_MAP["confirmed_volume_bdt = kpis['total_paid_bdt']"]
        BUG_CHART["order_volume_bdt = disbursements_bdt"]
    end

    subgraph Backend_DashboardService["admin_dashboard_service.py"]
        SVC_WITHDRAW["total_paid_bdt = SUM(withdrawals WHERE status == 'PAID')"]
        SVC_ORDERS["orders: reward_amount_bdt from approved orders (IGNORED)"]
        SVC_BAL["balances: available_paisa (IGNORES balance_minor)"]
    end

    subgraph Firestore_Collections["Production Firestore"]
        FS_WITHDRAW[("Collection: withdrawals")]
        FS_ORDERS[("Collection: orders")]
        FS_BAL[("Collection: balances")]
    end

    FS_WITHDRAW --> SVC_WITHDRAW --> BUG_MAP --> UI_Vol
    SVC_WITHDRAW --> BUG_CHART --> UI_Chart
    FS_BAL --> SVC_BAL --> UI_Bal
    FS_ORDERS -.->|Not Used for Volume Card!| SVC_ORDERS
```

### Financial Audit Key Takeaways:
1. **Order Revenue Disconnect:** The Admin Panel currently has **no metric** displaying real earned order revenue. The values in the "Confirmed Order Volume" card and chart are withdrawal disbursements.
2. **Balance Aggregation Vulnerability:** If any production balance document stores `balance_minor` instead of `available_paisa`, it is omitted from the total vault balance sum.
3. **Double-Entry Ledger Invisibility:** The double-entry ledger is mathematically maintained in `ledger_transactions`, but because `LedgerPage.jsx` renders 3 hardcoded fake rows, financial auditors cannot inspect discrepancies or verify reconciliations.

---

## 4. Root Causes & Required Fixes

### A. Dashboard Revenue Mapping & WAU
- **Root Cause:** In `admin_api.py:2951-2955`, `confirmed_volume_bdt` is mapped to `total_paid_bdt` instead of approved order reward sums. In line 2943, `wau` is cloned from `dau`.
- **Fix:** 
  1. In `admin_dashboard_service.py`, calculate `confirmed_order_volume_bdt = sum(o.get('reward_amount_bdt') or 0 for o in orders if o.get('submission_status') == 'APPROVED')`.
  2. Map `confirmed_volume_bdt` to this new calculation in `admin_api.py`.
  3. Query distinct users over the rolling 7-day period for `wau`.

### B. Orders Status Mapping
- **Root Cause:** In `OrdersPage.jsx:340, 375, 506`, the frontend checks `order.status`. The backend returns Firestore documents with `submission_status`. Because `order.status` is `undefined`, order review buttons fail to render.
- **Fix:** In `admin_api.py:3040`, iterate over `orders_list` and assign `o["status"] = o.get("submission_status") or o.get("status")`.

### C. Replacing Mock Modules (5, 6, 7, 8, 9, 11, 12)
- **Root Cause:** Frontend JSX files were initially built with static placeholder tables, and backend query endpoints were never added to `known_route_prefixes` in `admin_api.py`.
- **Fix:**
  1. **Ledger:** Add `list_all_ledger_entries_paginated()` to `firestore_repo.py`, expose `GET /api/admin/ledger`, and replace static array in `LedgerPage.jsx`.
  2. **Audit Trail:** Add `list_audit_logs_paginated()` to `firestore_repo.py`, expose `GET /api/admin/audit-logs`, and replace static array in `AuditTrailPage.jsx`.
  3. **Disputes:** Expose `SupportService.list_open_disputes()` at `GET /api/admin/disputes`, and connect `RefundsPage.jsx`.
  4. **Reports:** Expose `PDFReportService` at `GET /api/admin/reports/orders.pdf` and `GET /api/admin/reports/payouts.pdf`.
  5. **Settings:** Expose `SettingsService` at `GET /api/admin/settings` and `POST /api/admin/settings`, correcting the `৳100` vs `৳300` discrepancy.
  6. **Payment Methods & Roles:** Create persistent Firestore collections and CRUD endpoints.

---

## 5. Production Safety & Read-Only Audit Statement

- [x] **Zero Production Data Mutations:** The production Firestore database remained 100% read-only throughout this entire investigation.
- [x] **No Test Operations Executed:** No fake or test orders, payouts, balance adjustments, broadcasts, or bans were submitted.
- [x] **No Code Fixes Prematurely Applied:** All code and configuration remain unaltered pending explicit user review and authorization.
- [x] **100% SHA-256 Parity:** Mirror parity between `app/` and `functions/app/` remains strictly intact.
