# Module 01: Dashboard & Analytics — Requirements & Architecture Plan
**Project:** PlayOrderBot Admin Control Center (Telegram Mini App)  
**Document Status:** Planning & Architecture Review  
**Date:** 2026-11-15  
**Version:** 1.0.0  

---

## 1. Executive & Architecture Overview

### 1.1 Project Context & Objectives
PlayOrderBot is an automated Google Play Order verification and disbursement Telegram bot backed by Google Cloud Firestore (production) and SQLite (local testing). This document establishes the architectural foundation and implementation specifications for **Module 01: Dashboard & Analytics** of the completely new **Admin Control Center Web App**.

The Admin Control Center is designed as a **Telegram Mini App (TMA)** running directly inside Telegram (desktop, web, and mobile), connecting directly to the existing PlayOrderBot infrastructure without launching a secondary bot or standalone database.

```mermaid
flowchart TD
    subgraph Telegram_Client["Telegram Client (Mobile / Desktop)"]
        A["Admin User"] -->|Sends /start or /menu| B["PlayOrderBot Chat"]
        B -->|Config: is_admin(user.id) == True| C["Inline / Reply Button:\n📊 Admin Control Center"]
        C -->|Clicks WebApp Button| D["Telegram Mini App (TMA) Webview"]
        D -->|Passes signed window.Telegram.WebApp.initData| E["Admin Control Center Frontend (SPA)"]
    end

    subgraph Backend_Infrastructure["PlayOrderBot Backend (Render Container / Cloud Functions)"]
        E -->|REST API Request + Authorization: tma initData| F["TMA Auth Middleware"]
        F -->|1. HMAC-SHA256 Signature Check\n2. Token Freshness (<24h)\n3. AppConfig.is_admin(telegram_id)| G["Admin Authorization Guard"]
        G -->|Unauthorized (403)| H["Reject / Return 403 Forbidden"]
        G -->|Authorized (200)| I["Admin Dashboard Service"]
        I --> J["Firestore Repository\n(Authoritative Store)"]
    end

    subgraph Data_Layer["Cloud Firestore Collections"]
        J --> K[("users")]
        J --> L[("orders")]
        J --> M[("withdrawals")]
        J --> N[("balances")]
        J --> O[("ledger_transactions")]
        J --> P[("settings")]
    end
```

### 1.2 Core Architectural Principles
1. **Single Bot Architecture:** No separate bot token or admin bot process. The existing PlayOrderBot bot token (`TELEGRAM_BOT_TOKEN`) is the single cryptographic identity used for both bot commands and Telegram Mini App `initData` validation.
2. **Selective UI Exposure:** The entry point button (`📊 Admin Control Center`) is rendered **exclusively** to Telegram user IDs configured in `AppConfig.admin_ids` (`TELEGRAM_ADMIN_IDS`). Standard users never see, receive, or know of the button.
3. **Zero-Trust Backend Verification:** Even if an unauthorized user extracts or brute-forces the Web App URL, the backend API independently validates the cryptographic signature of Telegram's `initData` on every single request. Requests without a valid HMAC signature and verified Admin user ID are rejected with `HTTP 403 Forbidden`.
4. **Single Source of Truth:** Cloud Firestore remains the absolute authoritative database. No separate database or duplicated business logic is introduced.
5. **Strict Financial Safety:** Dashboard calculations distinguish between order counts and monetary BDT values. Balances and transaction totals are read strictly from the established `balances` and `ledger_transactions` collections.

---

## 2. Dashboard Layout Proposal (Fresh Modern Design)

The user interface is designed from scratch specifically for the Telegram Mini App environment, supporting both compact vertical mobile screens and expansive desktop Telegram views.

### 2.1 Design Philosophy
- **Dark-First Modern Aesthetics:** Premium dark mode matching Telegram's native desktop and iOS/Android color palettes (`#0F172A` background, `#1E293B` cards, `#38BDF8` primary accents, `#10B981` success accents, `#EF4444` danger accents).
- **Dense, High-Information Architecture:** Clean data cards, minimal padding, prominent typography, and actionable numbers without clutter.
- **Responsive Grid:** 4-column responsive desktop layout collapsing gracefully to a 1- or 2-column stacked layout on mobile viewports.

### 2.2 Wireframe Layout

```
┌────────────────────────────────────────────────────────────────────────────────────────┐
│ 🛡️ PLAYORDERBOT ADMIN CONTROL CENTER                           [ 🔄 Refresh ] [ Asia/Dhaka ] │
├────────────────────────────────────────────────────────────────────────────────────────┤
│ Quick Filter: [ Today ] [ Last 7 Days ] [ Last 30 Days ] [ Custom Range 📅 ]           │
├────────────────────────────────────────────────────────────────────────────────────────┤
│ SECTION 1: KEY PERFORMANCE INDICATORS (CARDS GRID)                                    │
│ ┌──────────────────────┐┌──────────────────────┐┌──────────────────────┐┌──────────────┐ │
│ │ 👥 USERS             ││ 🧾 ORDERS            ││ 💸 WITHDRAWALS       ││ 💰 FINANCES  │ │
│ │ Total: 1,420         ││ Total: 4,890         ││ Total Reqs: 312      ││ User Balance:│ │
│ │ New Today: +18       ││ Today: 142           ││ Pending: 8 (৳4,200)  ││ ৳84,250.00   │ │
│ │ Active Today: 86     ││ Pending Review: 14   ││ Paid Today: ৳18,500  ││ Paid Total:  │ │
│ │ Active 7D / 30D:     ││ Approval Rate: 94.2% ││ Total Paid:          ││ ৳412,000.00  │ │
│ │ 312 / 680            ││ Rejection Rate: 5.8% ││ ৳412,000.00          ││ Pending Rsv: │ │
│ └──────────────────────┘└──────────────────────┘└──────────────────────┘│ ৳4,200.00    │ │
│                                                                         └──────────────┘ │
├────────────────────────────────────────────────────────────────────────────────────────┤
│ SECTION 2: CHARTS & TREND VISUALIZATIONS                                               │
│ ┌───────────────────────────────────────────┐┌────────────────────────────────────────┐ │
│ │ 📈 Daily Orders & Active Users Trend      ││ 📊 Order & Category Distribution      │ │
│ │ [ Line Chart: Orders Submitted vs DAU ]   ││ [ Donut: GPC vs Coupon ]              │ │
│ │                                           ││ [ Donut: Approved vs Rejected vs Pend] │ │
│ └───────────────────────────────────────────┘└────────────────────────────────────────┘ │
│ ┌────────────────────────────────────────────────────────────────────────────────────┐ │
│ │ 💸 Daily Withdrawal Disbursements Trend (BDT)                                       │ │
│ │ [ Area Chart: Total BDT Paid per day over selected date range ]                    │ │
│ └────────────────────────────────────────────────────────────────────────────────────┘ │
├────────────────────────────────────────────────────────────────────────────────────────┤
│ SECTION 3: QUICK ACTIONS                                                              │
│ [ 🧾 View All Orders ] [ ⏳ Pending Orders (14) ] [ 💸 Withdrawals (8) ]               │
│ [ 👥 Manage Users ]    [ 📑 Generate Reports ]    [ ⚙️ System Settings ]                │
├────────────────────────────────────────────────────────────────────────────────────────┤
│ SECTION 4: RECENT ACTIVITY STREAMS                                                    │
│ ┌───────────────────────────────────────────┐┌────────────────────────────────────────┐ │
│ │ 🧾 Recent Orders (Latest 10)              ││ 💸 Recent Withdrawal Requests (Latest)│ │
│ │ • ORD-8A0FBE61 | User 1001 | GPC | ৳85.00 ││ • PAY-9F2B | ৳500 | bKash | #1 (PEND) │ │
│ │ • ORD-7BB92FAA | User 1042 | CPN | ৳75.00 ││ • PAY-881A | ৳1,200 | Bank | PAID    │ │
│ └───────────────────────────────────────────┘└────────────────────────────────────────┘ │
└────────────────────────────────────────────────────────────────────────────────────────┘
```

---

## 3. Comprehensive KPI & Metrics Definitions

All statistics must be calculated according to strict business logic and exact database field mappings.

### 3.1 User Analytics

| Metric Name | Calculation Method | Firestore Source | Notes |
| :--- | :--- | :--- | :--- |
| **Total Registered Users** | Total count of documents in `users` collection | `users` collection count | Total count of all onboarded accounts. |
| **New Users Today** | Count of users where `created_at` falls within the current Asia/Dhaka day | `users.where('created_at', '>=', start_of_today_utc)` | Uses UTC query range corresponding to BST midnight-to-midnight. |
| **Active Users Today (DAU)** | Count of **distinct** `user_id`s that submitted $\ge 1$ order during today's Asia/Dhaka day | `orders.where('created_at', '>=', start_of_today_utc)` $\rightarrow$ `set(user_id)` | **CRITICAL:** Defined strictly by order submissions. 1 user with 5 orders = 1 active user. Visits or clicks do not count. |
| **Active Users — Last 7 Days (WAU)** | Count of **distinct** `user_id`s that submitted $\ge 1$ order in the trailing 7 Asia/Dhaka days | `orders.where('created_at', '>=', start_7d_utc)` $\rightarrow$ `set(user_id)` | Deduplicated distinct user count across the entire 7-day period. |
| **Active Users — Last 30 Days (MAU)** | Count of **distinct** `user_id`s that submitted $\ge 1$ order in the trailing 30 Asia/Dhaka days | `orders.where('created_at', '>=', start_30d_utc)` $\rightarrow$ `set(user_id)` | Deduplicated distinct user count across the entire 30-day period. |

### 3.2 Order Analytics

| Metric Name | Calculation Method | Firestore Source | Notes |
| :--- | :--- | :--- | :--- |
| **Total Orders** | Total count of documents in `orders` collection | `orders` collection count | Complete lifetime volume. |
| **Orders Submitted Today** | Count of orders where `created_at` falls within the current Asia/Dhaka day | `orders.where('created_at', '>=', start_of_today_utc)` | Order volume submitted today. |
| **Pending Orders** | Count of orders where `submission_status == 'PENDING_REVIEW'` | `orders.where('submission_status', '==', 'PENDING_REVIEW')` | Orders currently requiring manual admin review. |
| **Approved Orders** | Count of orders where `submission_status == 'APPROVED'` | `orders.where('submission_status', '==', 'APPROVED')` | Total verified and credited orders. |
| **Rejected Orders** | Count of orders where `submission_status == 'REJECTED'` | `orders.where('submission_status', '==', 'REJECTED')` | Total rejected orders (expired, invalid, duplicate). |
| **Orders Submitted — Last 7 Days** | Count of orders created within the last 7 Asia/Dhaka days | `orders.where('created_at', '>=', start_7d_utc)` | Trailing 7-day submission volume. |
| **Orders Submitted — Last 30 Days** | Count of orders created within the last 30 Asia/Dhaka days | `orders.where('created_at', '>=', start_30d_utc)` | Trailing 30-day submission volume. |
| **Order Approval Rate** | $\frac{\text{Approved Orders}}{\text{Approved Orders} + \text{Rejected Orders}} \times 100$ | Computed from resolved orders | Reflects verified acceptance quality. If resolved orders == 0, returns null (displayed as N/A in UI). |
| **Order Rejection Rate** | $\frac{\text{Rejected Orders}}{\text{Approved Orders} + \text{Rejected Orders}} \times 100$ | Computed from resolved orders | Complement of approval rate. If resolved orders == 0, returns null (displayed as N/A in UI). |

### 3.3 Withdrawal Analytics

| Metric Name | Calculation Method | Firestore Source | Notes |
| :--- | :--- | :--- | :--- |
| **Total Withdrawal Requests** | Total count of documents in `withdrawals` | `withdrawals` collection count | Lifetime payout request count. |
| **Pending Withdrawals** | Count of withdrawals where `status in ['REQUESTED', 'UNDER_REVIEW', 'APPROVED', 'PROCESSING', 'PENDING']` | `withdrawals.where('status', 'in', active_statuses)` | Active FIFO queue count. |
| **Paid Withdrawals** | Count of withdrawals where `status == 'PAID'` | `withdrawals.where('status', '==', 'PAID')` | Successfully disbursed payouts. |
| **Rejected Withdrawals** | Count of withdrawals where `status == 'REJECTED'` | `withdrawals.where('status', '==', 'REJECTED')` | Rejected/cancelled payouts. |
| **Total Amount Requested** | $\sum \frac{\text{amount\_minor}}{100}$ across all withdrawal documents | `withdrawals.select(['amount_minor'])` | Total gross volume requested by users. |
| **Total Amount Paid** | $\sum \frac{\text{amount\_minor}}{100}$ for withdrawals with `status == 'PAID'` | `withdrawals.where('status', '==', 'PAID')` | Total net BDT successfully transferred to users. |
| **Today's Withdrawal Requests** | Count of withdrawals created today in Asia/Dhaka window | `withdrawals.where('created_at', '>=', start_of_today_utc)` | New payout requests submitted today. |
| **Today's Paid Amount** | $\sum \frac{\text{amount\_minor}}{100}$ for payouts marked `PAID` today | `withdrawals.where('status', '==', 'PAID').where('reviewed_at', '>=', start_of_today_utc)` | Total BDT disbursed by Admin today. |

### 3.4 Financial Overview

| Financial Metric | Calculation Method | Firestore Source | Notes |
| :--- | :--- | :--- | :--- |
| **Total User Available Balance** | $\sum \frac{\text{available\_paisa}}{100}$ across all documents in `balances` | `balances.select(['available_paisa'])` | Authoritative liquid liability owed to users. |
| **Total Paid Withdrawal Amount** | $\sum \frac{\text{lifetime\_paid\_paisa}}{100}$ across all documents in `balances` | `balances.select(['lifetime_paid_paisa'])` | Total cash disbursed across platform lifetime. |
| **Total Pending Withdrawal Amount** | $\sum \frac{\text{reserved\_paisa}}{100}$ across all documents in `balances` | `balances.select(['reserved_paisa'])` | Total funds currently reserved in the active FIFO queue. |
| **Total Rewards Credited** | $\sum \frac{\text{amount\_minor}}{100}$ for `entry_type == 'ORDER_CREDIT'` | `ledger_transactions.where('entry_type', '==', 'ORDER_CREDIT')` | Total lifetime rewards generated from orders. |
| **Total Refunds Deducted** | $\sum \frac{\lvert\text{amount\_minor}\rvert}{100}$ for `entry_type == 'REFUND_DEDUCTION'` | `ledger_transactions.where('entry_type', '==', 'REFUND_DEDUCTION')` | Total clawbacks due to Google Play cancellations. |
| **Financial Balance Reconciliation** | Verified equation:<br>$\text{Total Credited} - \text{Total Refunds} = \text{Available} + \text{Reserved} + \text{Paid}$ | Cross-collection verification | Core accounting integrity invariant. |

---

## 4. Active User Calculation Logic

The definition of an **Active User** is strictly operational:

> **Formal Rule:** An active user on date $D$ is a user who has submitted at least one order whose creation timestamp falls within the boundaries of date $D$ in Bangladesh Standard Time (`Asia/Dhaka`, UTC+6).

### 4.1 Daily Active User (DAU) Algorithm
1. Convert target Bangladesh calendar day $D$ (`YYYY-MM-DD`) into UTC datetime interval:
   $$\text{Start}_{\text{UTC}} = (D - 06:00:00)$$
   $$\text{End}_{\text{UTC}} = (D + 1\text{ day} - 06:00:00 - 1\mu s)$$
2. Execute bounded Firestore query:
   ```python
   orders_ref.where("created_at", ">=", start_utc_str).where("created_at", "<=", end_utc_str).select(["user_id"])
   ```
3. Extract `user_id` from all matching documents into an in-memory set:
   ```python
   active_user_ids = {doc.get("user_id") for doc in matching_docs if doc.get("user_id")}
   dau_count = len(active_user_ids)
   ```
4. Multiple orders from user $U$ within day $D$ produce duplicate entries in the query results, but set deduplication guarantees that user $U$ is counted exactly once.

### 4.2 Multi-Day Active Users (7-Day / 30-Day WAU & MAU)

Active user metrics strictly evaluate **calendar periods** in Bangladesh Standard Time (`Asia/Dhaka`, UTC+6), not continuous sliding hourly windows:
- **DAU (Daily Active Users):** Distinct count of users submitting $\ge 1$ order during today's calendar day ($00:00:00$ BST to current time).
- **WAU (Weekly Active Users):** Distinct count of users submitting $\ge 1$ order across the last 7 full calendar days including today ($00:00:00$ BST on $\text{Today} - 6\text{ days}$ to $23:59:59$ BST today):
  $$\text{WAU} = \lvert \bigcup_{i=0}^{6} \text{ActiveUsers}(D - i) \rvert$$
- **MAU (Monthly Active Users):** Distinct count of users submitting $\ge 1$ order across the last 30 full calendar days including today ($00:00:00$ BST on $\text{Today} - 29\text{ days}$ to $23:59:59$ BST today):
  $$\text{MAU} = \lvert \bigcup_{i=0}^{29} \text{ActiveUsers}(D - i) \rvert$$

**Distinct User Invariant:** A user who submits 1 order on Monday and 10 orders on Friday is counted **exactly once** in that week's WAU and month's MAU. Set deduplication is strictly enforced across all multi-day aggregations.

---

## 5. Charts & Trend Visualizations

| Chart Title | Visual Type | X-Axis / Dimensions | Y-Axis / Values | Supported Filters | Data Source |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **1. Daily Orders & Active Users** | Multi-series Combo (Bar + Line) | Day (`YYYY-MM-DD` in Asia/Dhaka) | Bars: Total Orders<br>Line: Unique Active Users | Today (Hourly), 7D, 30D, Custom | `orders` query aggregated by date and unique `user_id` |
| **2. Daily Active Users Trend** | Area Chart | Day (`YYYY-MM-DD`) | DAU Count | 7D, 30D, Custom | `orders` set aggregation per date |
| **3. GPC vs Coupon Distribution** | Donut Chart | Order Category (`GPC`, `Coupon`) | Count & % share | Today, 7D, 30D, Custom | `orders.item_type` |
| **4. Order Status Distribution** | Donut Chart | Status (`APPROVED`, `REJECTED`, `PENDING_REVIEW`) | Count & % share | Today, 7D, 30D, Custom | `orders.submission_status` |
| **5. Withdrawal Status Distribution** | Donut Chart | Status (`PENDING`, `PAID`, `REJECTED`) | Count & % share | Today, 7D, 30D, Custom | `withdrawals.status` |
| **6. Daily Withdrawal Payments** | Bar / Area Chart | Day (`YYYY-MM-DD` in Asia/Dhaka) | Total Disbursed (BDT) | 7D, 30D, Custom | `withdrawals.where('status', '==', 'PAID')` aggregated on `reviewed_at` |

### 5.1 Date Filter Behavior
- **Today:** From `00:00:00` to current time in `Asia/Dhaka`. For charts with 24 hours, buckets data into 24 one-hour blocks (`00:00` to `23:00`).
- **Last 7 Days:** Trailing 7 full days plus today. Bucketed by day (`YYYY-MM-DD`).
- **Last 30 Days:** Trailing 30 full days plus today. Bucketed by day (`YYYY-MM-DD`).
- **Custom Range:** User selects `startDate` and `endDate` via mini-app date picker. Backend validates $\text{startDate} \le \text{endDate}$ and restricts maximum span to 90 days to avoid query timeouts.

---

## 6. Recent Activity Feeds

### 6.1 Recent Orders Table
Presents the latest 10 to 20 order submissions in reverse chronological order:
- **Order ID:** `order_code` (e.g., `ORD-8A0FBE61`)
- **User Display Name:** `users/{uid}.first_name` or `username`
- **Telegram User ID:** `user_id` (monospace, clickable to filter user history)
- **Order Type / SKU:** `item_type` (`GPC` / `Coupon`) and `product_id`
- **Submission Date:** `created_at` formatted in `Asia/Dhaka` (`YYYY-MM-DD hh:mm A`)
- **Current Status:** Badge colored by status:
  - `APPROVED` (Green)
  - `PENDING_REVIEW` (Amber)
  - `REJECTED` (Rose)

### 6.2 Recent Withdrawal Requests Table
Presents the latest 10 to 20 payout requests:
- **Withdrawal ID:** `payout_code` (e.g., `PAY-9F2B810A`)
- **User Name & Telegram ID:** User identity details
- **Requested Amount:** Formatted BDT (e.g., `৳500.00`)
- **Payment Method & Wallet:** `payment_method` (`bKash`, `Nagad`, `Bank`, `Binance`) and masked/full wallet details
- **Request Date:** `created_at` formatted in `Asia/Dhaka`
- **Current Status:**
  - `REQUESTED` / `UNDER_REVIEW` (Amber with FIFO position badge `#1`, `#2`, etc.)
  - `PAID` (Green with payment reference)
  - `REJECTED` (Rose with reason note)

---

## 7. Quick Actions Navigation

Convenient navigation shortcuts positioned on the dashboard to allow instant transition into administrative workflows:

1. **[ 🧾 View All Orders ]:** Navigates to Module 02 (Order Management) with default filter `All`.
2. **[ ⏳ Pending Orders (N) ]:** Navigates to Module 02 with filter preset to `status == 'PENDING_REVIEW'`. Displays pending badge count.
3. **[ 💸 Withdrawal Requests (N) ]:** Navigates to Module 03 (Withdrawal Queue) showing the live FIFO queue.
4. **[ 👥 View Users ]:** Navigates to Module 04 (User Management).
5. **[ 📑 Generate Reports ]:** Navigates to Module 05 (Reports & PDF Generation).
6. **[ ⚙️ System Settings ]:** Navigates to Module 06 (Dynamic Settings & Rates).

---

## 8. Existing Firestore Data Mapping

This mapping documents the exact Firestore collections and fields utilized by the Dashboard:

| Collection Name | Document ID Convention | Key Dashboard Fields & Types |
| :--- | :--- | :--- |
| **`users`** | `str(user_id)` (e.g. `"12345678"`) | • `id` (`int`): Telegram user ID<br>• `username` (`str` \| `null`): Telegram username<br>• `first_name` (`str`): Display name<br>• `account_status` (`str`): `"ACTIVE"` / `"SUSPENDED"`<br>• `created_at` (`str`): `"YYYY-MM-DD HH:MM:SS"` UTC |
| **`orders`** | `order_code` (e.g. `"ORD-8A0FBE61"`) | • `order_code` (`str`): Unique order code<br>• `user_id` (`int`): Submitter Telegram ID<br>• `developer_reference` (`str`): Google Play order ID (`GPA...`)<br>• `product_id` (`str`): SKU name<br>• `item_type` (`str`): `"GPC"` or `"Coupon"`<br>• `submission_status` (`str`): `"PENDING_REVIEW"`, `"APPROVED"`, `"REJECTED"`<br>• `verification_status` (`str`): Verification state<br>• `financial_status` (`str`): `"NOT_ELIGIBLE"`, `"CREDITED"`, `"REFUNDED"`<br>• `reward_amount_minor` (`int`): Amount in paisa<br>• `created_at` (`str`): Creation UTC timestamp |
| **`withdrawals`** | `payout_code` (e.g. `"PAY-9F2B810A"`) | • `payout_code` (`str`): Unique payout identifier<br>• `user_id` (`int`): Beneficiary Telegram ID<br>• `amount_minor` (`int`): Payout amount in paisa<br>• `payment_method` (`str`): `"bKash"`, `"Nagad"`, `"Bank"`, `"Binance"`, legacy `"CellFin"`<br>• `recipient_wallet` (`str`): Wallet number or bank details<br>• `status` (`str`): `"REQUESTED"`, `"UNDER_REVIEW"`, `"APPROVED"`, `"PROCESSING"`, `"PAID"`, `"REJECTED"`<br>• `reviewed_by` (`int` \| `null`): Admin user ID<br>• `reviewed_at` (`str` \| `null`): Resolution timestamp<br>• `payment_reference` (`str` \| `null`): Transaction ID<br>• `created_at` (`str`): Request creation UTC timestamp |
| **`balances`** | `str(user_id)` | • `user_id` (`int`): Telegram ID<br>• `available_paisa` (`int`): Current available balance<br>• `reserved_paisa` (`int`): Locked in active withdrawal queue<br>• `lifetime_credited_paisa` (`int`): Total credited rewards<br>• `lifetime_paid_paisa` (`int`): Total paid out<br>• `available_gpc` (`int`): Available GPC order count<br>• `available_coupon` (`int`): Available Coupon count<br>• `active_payout_code` (`str` \| `null`): Active payout lock |
| **`ledger_transactions`** | `entry_code` (e.g. `"TX-CRD-..."`) | • `entry_code` (`str`): Transaction code<br>• `user_id` (`int`): Telegram ID<br>• `entry_type` (`str`): `"ORDER_CREDIT"`, `"PAYOUT_RESERVATION"`, `"PAYOUT_COMPLETED"`, `"PAYOUT_RELEASE"`, `"REFUND_DEDUCTION"`<br>• `amount_minor` (`int`): Transaction value in paisa (signed)<br>• `created_at` (`str`): Timestamp |

---

## 9. Backend API Requirements

All endpoints are served from the existing PlayOrderBot container web runtime and enforce strict Telegram WebApp cryptographic verification.

### 9.1 Authentication & Authorization Guard
- **Header:** `Authorization: tma <raw_init_data_string>`
- **Validation Pipeline:**
  1. Extract `hash` from `raw_init_data_string`.
  2. Compute data check string of remaining key-value pairs sorted alphabetically.
  3. Generate HMAC-SHA256 signature using `secret_key = HMAC_SHA256("WebAppData", TELEGRAM_BOT_TOKEN)`.
  4. Compare with `hash` using constant-time string comparison (`hmac.compare_digest`).
  5. Validate `auth_date` is not older than 86,400 seconds (24 hours) to prevent replay attacks.
  6. Extract `user.id` and evaluate `app_config.is_admin(user_id)`.
  7. If invalid or not an admin, immediately return `403 Forbidden`.

```mermaid
sequenceDiagram
    autonumber
    actor Admin as Admin User (TMA)
    participant Client as Admin Mini App Frontend
    participant Server as PlayOrderBot HTTP Server
    participant Auth as TMA Auth Middleware
    participant Repo as Firestore Repository

    Admin->>Client: Opens Admin Control Center
    Client->>Server: GET /api/admin/dashboard/overview<br/>Header: Authorization: tma <initData>
    Server->>Auth: Verify HMAC-SHA256(bot_token, initData)
    alt Invalid Hash or Expired
        Auth-->>Client: 401 Unauthorized
    else Valid Hash, Non-Admin ID
        Auth-->>Client: 403 Forbidden (Access Denied)
    else Valid Hash & is_admin(user.id) == True
        Auth->>Server: Context Authenticated (Admin ID)
        Server->>Repo: Aggregate Dashboard KPIs & Charts
        Repo-->>Server: Return Metrics & Time Series
        Server-->>Client: 200 OK { kpi_data, charts, recent_activity }
        Client-->>Admin: Renders Modern Dashboard
    end
```

### 9.2 Unified API Endpoint Specifications

The canonical routing structure under `/api/admin/` is standardized across all documentation:

#### 1. `POST /api/admin/auth/session`
Exchanges Telegram Mini App `initData` query string for an ephemeral session token.
- **Request Headers:** `Content-Type: application/json`
- **Request Body:**
  ```json
  {
    "init_data": "query_id=AAHd...&user=%7B%22id%22%3A12345678...%7D&auth_date=1700000000&hash=5a9d..."
  }
  ```
- **Response `200 OK`:**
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
- **Error Codes:**
  - `400 Bad Request`: `{"success": false, "error": "MISSING_INIT_DATA"}`
  - `401 Unauthorized`: `{"success": false, "error": "INVALID_SIGNATURE_OR_EXPIRED"}`
  - `403 Forbidden`: `{"success": false, "error": "ACCESS_DENIED_NOT_ADMIN"}`

#### 2. `GET /api/admin/overview`
Returns high-level business KPIs, financial totals, and queue health indicators.
- **Headers:** `Authorization: Bearer <session_token>`
- **Query Parameters:**
  - `period` (optional, default: `"today"`): `"today"` | `"yesterday"` | `"7d"` | `"30d"`
- **Response Format `200 OK`:**
  ```json
  {
    "success": true,
    "timestamp": "2026-11-15T18:00:00+06:00",
    "timezone": "Asia/Dhaka",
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
    "breakdown": {
      "users": {
        "total_registered": 1420,
        "new_today": 18,
        "active_today": 34,
        "active_7d": 312,
        "active_30d": 680
      },
      "orders": {
        "total_orders": 4890,
        "submitted_today": 48,
        "pending_review": 3,
        "approved": 4608,
        "rejected": 268,
        "approval_rate_percent": 97.9,
        "rejection_rate_percent": 2.1
      },
      "withdrawals": {
        "pending_queue": 3,
        "paid_total_count": 284,
        "rejected_total_count": 20,
        "paid_amount_today_bdt": 6200.00,
        "paid_count_today": 9
      },
      "finances": {
        "total_user_available_bdt": 18450.00,
        "total_pending_reservations_bdt": 2400.00,
        "total_paid_withdrawals_bdt": 412000.00
      }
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

#### 3. `GET /api/admin/charts`
Returns aggregated time-series buckets for visualization.
- **Headers:** `Authorization: Bearer <session_token>`
- **Query Parameters:**
  - `metric` (optional, default: `"all"`): `"all"` | `"orders"` | `"payouts"` | `"approvals"`
  - `range` (optional, default: `"7d"`): `"today"` | `"7d"` | `"30d"` | `"custom"`
  - `start_date`: Optional ISO date (`YYYY-MM-DD`)
  - `end_date`: Optional ISO date (`YYYY-MM-DD`)
- **Response Format `200 OK`:**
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

#### 4. `GET /api/admin/recent-activity`
Returns feeds of recent orders and withdrawal events formatted for the activity feed.
- **Headers:** `Authorization: Bearer <session_token>`
- **Query Parameters:**
  - `limit`: Integer (default 20, max 50)
- **Response Format `200 OK`:**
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

## 10. Performance, Scaling & Security

### 10.1 Avoiding Firestore Full-Collection Scans
In production with thousands of orders, iterating every document on every dashboard page view would exhaust Firestore quotas and introduce significant latency.

**Recommended Mitigation Strategy:**
1. **Targeted Range Queries:** Always bound temporal queries with `created_at >= start_utc` and `created_at <= end_utc`.
2. **Projections (`select` fields):** Restrict retrieved fields to minimal identifiers (`select(["user_id", "created_at"])` for DAU calculation, `select(["submission_status"])` for order status).
3. **Short-Term Memory Caching:** Implement an in-memory TTL cache (e.g., 60 seconds) on the dashboard overview endpoint. Multiple refreshes or simultaneous admin sessions within 60 seconds hit memory, reducing Firestore read operations by >90%.
4. **Native Aggregation Queries:** Leverage Google Cloud Firestore's native aggregation functions (`count()`, `sum()`) where supported by the SDK, fetching exact sums with zero document download overhead.

### 10.2 Timezone Normalization (`Asia/Dhaka`)
All business concepts of "Today" and calendar boundaries are strictly governed by Bangladesh Standard Time (`BST`, `UTC+6`):
- Offset is fixed at $+06:00$ (no Daylight Saving Time adjustments).
- Conversion Formula:
  $$\text{UTC DateTime} = \text{BST DateTime} - 6\text{ hours}$$
- When aggregating time-series charts, UTC timestamps stored in documents are shifted by $+6\text{ hours}$ before grouping into day string buckets (`YYYY-MM-DD`).

### 10.3 Security & Permission Isolation
1. **No External URL Exposure:** The Telegram Mini App operates inside Telegram's sandboxed webview.
2. **Replay & Freshness Protection:** `auth_date` from `initData` is compared against current server epoch time. Any payload older than 300 seconds (5 minutes) or more than 30 seconds into the future is rejected. An in-memory atomic nonce cache prevents reuse within the freshness window on a per-instance basis.
3. **No Direct Firestore Access from WebApp:** The webview client has **0** direct Firestore credentials or API keys. All reads pass strictly through backend API middleware.
4. **Admin ID Authorization Matrix:** Only Telegram numeric IDs matching `AppConfig.admin_ids` can access the API. Non-admin users are strictly blocked with `403 Forbidden`.

---

## 11. Missing Data & Implementation Gaps

| Identified Gap | Underlying Reason in Existing Codebase | Risk / Impact | Safest Recommended Solution |
| :--- | :--- | :--- | :--- |
| **1. Historical User Activity Rollups** | Firestore currently stores individual orders without a separate pre-aggregated `daily_metrics` or `user_daily_activity` collection. | Querying 30 days of distinct users requires reading recent order documents to extract unique `user_id` sets. | **Phase 1:** Query `orders.where('created_at', '>=', start_30d).select(['user_id', 'created_at'])` with in-memory caching (60s TTL).<br>**Phase 2:** Introduce a lightweight rollup document `daily_stats/{YYYY-MM-DD}` written during order creation. |
| **2. Global Financial Totals Counter** | Total liquid balance is distributed across individual documents in `balances/{user_id}` (`available_paisa`, `reserved_paisa`). | Summing total user available balance requires an aggregation query across all user balance records. | Use Firestore SDK `balances.aggregate(sum('available_paisa'), sum('reserved_paisa'))` which executes server-side in Firestore without downloading individual document payloads. |
| **3. WebApp Hosting on Render** | The Render container currently executes `CMD ["python", "bot.py"]`. In webhook mode, it runs `app/webhook.py` which only accepts `/health` and `/webhook`. | Standard Telegram Mini Apps require serving static frontend assets (HTML, CSS, JS) and REST endpoints. | Expand `app/webhook.py` router or serve the static SPA from Firebase Hosting (`playorderbot-a371b.web.app`) while routing `/api/admin/*` to the existing container backend. |
| **4. User Full Name in Orders** | `orders` collection documents currently store `user_id` (Telegram ID) but do not denormalize `user_name` or `first_name`. | Displaying user display names in "Recent Orders" table requires joining with the `users` collection. | Batch-resolve `users` documents for the 10–20 recent order submitters via `firestore_repo.get_user_by_id`, or denormalize `first_name` and `username` into order documents during creation. |

---

## 12. Recommended Implementation Sequence

To ensure smooth, non-disruptive execution in future phases:

```mermaid
flowchart LR
    P1["Phase 1:\nBackend Service & TMA Auth Middleware"] --> P2["Phase 2:\nFirestore Aggregations & Query APIs"]
    P2 --> P3["Phase 3:\nAdmin Mini App Frontend Architecture"]
    P3 --> P4["Phase 4:\nTelegram Bot Entrypoint Integration"]
    P4 --> P5["Phase 5:\nEnd-to-End Testing & Verification"]
```

1. **Phase 1: Backend Infrastructure & TMA Auth Middleware**
   - Implement `TelegramInitDataValidator` in `app/services/auth_service.py`.
   - Add constant-time cryptographic HMAC verification and `AppConfig.is_admin` enforcement.
2. **Phase 2: Dashboard Analytics Service & API Endpoints**
   - Create `app/services/admin_dashboard_service.py` with caching and time-zone conversions.
   - Implement `/api/admin/auth/session`, `/api/admin/overview`, `/api/admin/charts`, and `/api/admin/recent-activity`.
   - Ensure 100% mirror parity between `app/` and `functions/app/`.
3. **Phase 3: Admin Web App Frontend (SPA)**
   - Build clean, modern responsive UI (HTML5/Tailwind/Chart.js or Vue/React lightweight build).
   - Integrate Telegram WebApp SDK (`Telegram.WebApp.ready()`, `expand()`).
   - Connect to `/api/admin/dashboard/*` with error states and auto-refresh.
4. **Phase 4: Bot Entry Point Integration**
   - Update `app/handlers/user_handlers.py`: When an admin sends `/start` or `/menu`, render an inline button with `web_app=WebAppInfo(url=ADMIN_WEBAPP_URL)`.
   - Ensure non-admin users receive standard user menus without any admin controls.
5. **Phase 5: Automated Testing & Verification**
   - Unit tests for TMA auth validation (valid tokens, expired tokens, tampered signatures, non-admin IDs).
   - Unit tests for KPI calculations and DAU deduplication.
   - End-to-end integration tests.

---

## 13. Testing Requirements

A comprehensive test suite must be prepared prior to deployment:

1. **Authentication Tests:**
   - Valid Telegram `initData` from authorized admin returns `200 OK`.
   - Valid Telegram `initData` from non-admin user returns `403 Forbidden`.
   - Altered or forged `initData` returns `401 Unauthorized`.
   - Expired `auth_date` (>24 hours) returns `401 Unauthorized`.
   - Missing Authorization header returns `401 Unauthorized`.
2. **KPI Calculation Tests:**
   - Single user submitting 5 orders on day $D$ produces DAU = 1.
   - Two users submitting orders on day $D$ produces DAU = 2.
   - User submitting order yesterday and today counts once yesterday and once today.
   - Asia/Dhaka timezone conversion correctly maps midnight boundaries ($00:00$ BST = $18:00$ UTC-1).
   - Approval rate handles edge cases (e.g., 0 orders returns 100%, 0 approved + 10 rejected returns 0%).
3. **Financial Safety & Isolation Tests:**
   - Total available balance strictly matches sum of `balances.available_paisa`.
   - Order counts are never confused with currency balances.
   - Read-only operations produce 0 balance modifications or state mutations.

---

## 14. Final Architecture Decisions & Pre-Implementation Review

### 14.1 Confirmed Technology Stack & Decision Sign-Off

The following core technology decisions have been validated against existing project constraints and are confirmed as the final technical baseline for Module 01:

| Layer | Selected Technology | Architecture Justification |
| :--- | :--- | :--- |
| **Hosting** | Existing Render Web Service | Runs concurrently on the active Docker container hosting `bot.py`, eliminating secondary deployment costs, separate domains, and cross-service latency. |
| **Frontend** | React 18 / 19 + Vite | High-performance Single Page Application (SPA), zero-overhead asset bundling, lightning-fast HMR in development, and ultra-compact static production build (<1.5 MB). |
| **Styling** | Tailwind CSS | Utility-first CSS compiling to a microscopic purge-pruned stylesheet, with native CSS variable support dynamically synchronizing with Telegram WebApp theme palettes. |
| **Data Visualization** | Chart.js (`react-chartjs-2`) | Lightweight canvas-based charting engine ensuring buttery smooth 60 FPS rendering on mobile devices, low memory overhead compared to D3/Recharts, and responsive resizing. |
| **Backend API** | Existing Python Backend (`app/webhook.py`) | Extends the production `ThreadingHTTPServer` to natively handle Admin REST endpoints alongside Telegram webhooks and health probes with zero architectural fragmentation. |
| **Database** | Google Cloud Firestore | Source of truth for production orders, balances, ledger transactions, and audit logs. Zero schema alterations required; read-only projections guarantee zero balance mutation risk. |
| **Entry Point** | Existing Telegram Bot (`@PlayOrderBot`) | Seamless native Mini App launch button displayed exclusively to authorized Telegram Admin IDs. Regular users never see or receive the Web App trigger. |
| **Client Interface** | Telegram Mini App (TMA) | Embedded web view directly inside Telegram clients (iOS, Android, Desktop, Web) featuring cryptographic `initData` signature validation. |
| **Access Control** | Dual-Layer HMAC + Server-Side Session Cache | Strict authentication verifying Telegram bot token signature, user ID authorization against `AppConfig.is_admin`, and 30-minute in-memory session tokens. |

---

### 14.2 Single-Service Hosting Architecture & Request Coexistence

The production application on Render operates as a single Docker container exposing a single `$PORT` (default 8080).

#### 14.2.1 Unified Port Routing Table

The existing `ThreadingHTTPServer` dispatch mechanism in `app/webhook.py` (`handle_webhook_request`) will inspect incoming HTTP requests and route them across four discrete domains without port collisions:

```text
+-------------------------------------------------------------------------------------------------+
|                               Render Ingress Router ($PORT: 8080)                               |
+-------------------------------------------------------------------------------------------------+
           |
           +---> GET  /health                   --> Render Health Check (200 OK, 'OK')
           |
           +---> POST /webhook                  --> Telegram Bot Webhook (Secret Token Validation)
           |
           +---> /api/admin/*                   --> Admin Control Center REST API Handler
           |     |-- POST /api/admin/auth/session   (Exchanges TMA initData for 30m Session Token)
           |     |-- GET  /api/admin/overview       (Aggregated KPI metrics & Queue summary)
           |     |-- GET  /api/admin/charts         (Hourly & Daily order/payout time-series)
           |     +-- GET  /api/admin/recent-activity (Polled real-time stream of latest events)
           |
           +---> GET  /admin/assets/*           --> Static Assets (MIME-typed .js, .css, .svg, Cache: 1y)
           |
           +---> GET  /admin/*                  --> SPA Fallback (Serves web/dist/index.html, Cache: no-cache)
           |
           +---> * (Unmatched Routes)           --> 404 Not Found (JSON for /api/*, text for web)
```

#### 14.2.2 Feasibility & Memory Safety Audit

1. **Concurrency Model:** The Python server runs `ThreadingHTTPServer`, spawning worker threads per connection. Serving static assets (Vite bundle ~1.5 MB total) involves local disk reads, introducing negligible CPU latency to Telegram webhook ingestion.
2. **Memory Footprint (Theoretical Estimate):** 
   - Baseline Python Bot Runtime: ~48 MB - 80 MB RAM.
   - gRPC & Firestore Client: ~30 MB - 60 MB RAM.
   - Static Asset Buffer (cached or disk-streamed): ~5 MB RAM.
   - Aggregate Analytics Cache: ~2 MB RAM.
   - Estimated Total Container RSS: **~85 MB - 145 MB RAM** (Theoretical projection; not a measured production benchmark), safely below Render's 512 MB free tier ceiling.
3. **Zero Node.js Runtime in Production:** By utilizing a Docker multi-stage build, the Node.js compiler and `node_modules` are completely excluded from the final production container, preventing memory bloat and vulnerability exposure.

---

### 14.3 Advanced Telegram Mini App Security Architecture

#### 14.3.1 Cryptographic HMAC-SHA256 Verification Lifecycle

Telegram Mini Apps provide context via `Telegram.WebApp.initData`, a URL-encoded query string containing user identity and a cryptographic signature. Module 01 implements a hardened two-phase authentication lifecycle:

```text
[Telegram Client]                   [Python Webhook Server]               [Firestore Repository]
       |                                      |                                     |
  1. Opens Mini App                           |                                     |
  2. Retrieves initData                       |                                     |
  3. POST /api/admin/auth/session             |                                     |
     (Body: { init_data: "..." })             |                                     |
       |------------------------------------->|                                     |
       |                                      | 4. Validate auth_date (< 5 min)     |
       |                                      | 5. Verify HMAC-SHA256 signature     |
       |                                      | 6. Check Nonce (Replay protection)  |
       |                                      | 7. Check AppConfig.is_admin(user_id)|
       |                                      | 8. Generate 30m Session Token       |
       |                                      | 9. Store token in in-memory cache   |
       |<-------------------------------------|                                     |
  10. Receives { session_token: "..." }       |                                     |
      (Kept strictly in React memory)         |                                     |
       |                                      |                                     |
  11. GET /api/admin/overview                 |                                     |
      (Header: Authorization: Bearer <token>) |                                     |
       |------------------------------------->| 12. Validate Active Session Token   |
       |                                      | 13. Serve Cached / Projected KPIs   |
       |                                      |     (Read-Only Firestore Queries)   |
       |                                      |------------------------------------>|
       |                                      |<------------------------------------|
       |<-------------------------------------|                                     |
  14. Renders Dashboard Charts & KPIs         |                                     |
```

#### 14.3.2 Replay Defense, Session Storage & Reload Lifecycle

1. **Strict Single-Use initData Enforcement:**
   - `initData` is treated strictly as a **single-use authentication ticket**.
   - Upon successful verification at `POST /api/admin/auth/session`, its SHA-256 hash is atomically recorded in a thread-safe in-memory nonce cache (`threading.Lock`).
   - **Any duplicate or replayed submission of the same `initData` is unconditionally rejected with `401 Unauthorized (Replay Detected)`**, regardless of whether an active session exists for that admin. Returning active sessions on reused `initData` is prohibited because it would allow attackers holding intercepted `initData` to hijack the active session.
2. **Legitimate Mini App Reloads via Tab-Scoped `sessionStorage`:**
   - On initial handshake, the frontend saves the issued `session_token` in `window.sessionStorage`.
   - When an admin reloads or refreshes the Mini App within the webview, the frontend retrieves the existing `session_token` from `sessionStorage` and immediately issues authenticated API requests (`Authorization: Bearer <token>`).
   - The frontend does **not** resubmit `initData` on page reloads, keeping replay protection 100% intact.
   - `sessionStorage` is strictly scoped to the active webview tab and is automatically destroyed when the Mini App is closed.
3. **Session Renewal via Bearer Token:**
   - To extend an active session beyond 30 minutes of idle time without re-authenticating with `initData`, the client calls `POST /api/admin/auth/refresh` using the active Bearer token.
   - The server validates the existing token and extends the idle expiration by 30 minutes (subject to an absolute 8-hour cap).
4. **Render Container Restart Behavior:**
   - On container restart (deployments or container recycling), the server-side in-memory session and nonce caches are reset.
   - Existing session tokens become immediately invalid.
   - When the Mini App makes an API request, the server returns `401 Unauthorized (Session Invalidated)`.
   - The frontend clears `sessionStorage` and displays a clean message: *"Server restarted. Please reopen Admin Control Center from Telegram to start a fresh session."*
   - Reopening the Mini App from the bot button provides a brand-new `initData` payload with a current timestamp, cleanly establishing a fresh session without data corruption.
5. **Production URL Verification Requirement:**
   - Service name in `render.yaml` is `playorderbot`.
   - While the base template references `https://playorderbot.onrender.com`, prior deployment configurations (e.g. step 15698) recorded `https://playorderbot-83v8.onrender.com` due to Render's automatic random suffixing for existing subdomains.
   - **Pre-Implementation Requirement:** The active production Mini App URL **must be confirmed directly from the Render Dashboard** before registering the Web App URL with Telegram `@BotFather`.
6. **Session Token Storage Trade-off (Session Storage vs HttpOnly Cookies):**
   - *Why Cookies Are Avoided in TMA:* In Telegram Mini Apps loaded via Telegram Web (`web.telegram.org`), the app runs inside a cross-origin `<iframe>`. Modern browser privacy policies (Safari ITP, Chrome third-party cookie restrictions, Brave) block third-party cookies by default, causing `HttpOnly` cookies to be dropped. Using `Authorization: Bearer <token>` in `fetch()` headers is immune to iframe cookie blocking and inherently CSRF-immune.
   - *Security Scope:* `sessionStorage` prevents passive storage scraping (`localStorage`), but does **not** prevent active XSS exfiltration. Real XSS protection is achieved via strict Content Security Policy (CSP), avoiding `dangerouslySetInnerHTML`, and sanitizing user-supplied strings.

---

### 14.4 Frontend Architecture & UI Design Specifications

#### 14.4.1 Repository Layout (`web/`)

The React application resides in a dedicated `/web` root directory to maintain strict separation from Python backend logic:

```text
PlayOrderBot/
|-- web/
|   |-- package.json               # React 18, Vite, Tailwind, Chart.js dependencies
|   |-- vite.config.js             # Vite configuration with base: '/admin/' and build.outDir: 'dist'
|   |-- tailwind.config.js         # Tailwind config mapped to TMA CSS theme variables
|   |-- postcss.config.js          # PostCSS configuration
|   |-- index.html                 # HTML entry point loading Telegram WebApp SDK script
|   +-- src/
|       |-- main.jsx               # React DOM bootstrapping
|       |-- App.jsx                # Session initialization, layout orchestration, error boundaries
|       |-- index.css              # Tailwind directives and TMA theme variable declarations
|       |-- api/
|       |   +-- client.js          # Axios/fetch client injecting Bearer token and handling 401s
|       |-- components/
|       |   |-- common/
|       |   |   |-- Header.jsx         # App title, Admin avatar, quick refresh button, online badge
|       |   |   |-- DateFilter.jsx     # Period selector (Today, 7D, 30D, Custom)
|       |   |   |-- RefreshControl.jsx # Pull-to-refresh & auto-refresh status (30s countdown)
|       |   |   +-- StatBadge.jsx      # Trend indicators (+12% vs yesterday, color-coded)
|       |   |-- dashboard/
|       |   |   |-- KpiGrid.jsx        # 6-card responsive grid of primary operational metrics
|       |   |   |-- MetricCard.jsx     # Reusable individual KPI card with icon, title, value, delta
|       |   |   |-- QueueStatusGauge.jsx# Visual health meter for pending verification & payout queues
|       |   |   +-- ActivityFeed.jsx   # Live event timeline showing latest order & payout events
|       |   +-- charts/
|       |       |-- ChartPanel.jsx     # Container with tab toggles (Volume vs BDT vs Approval Rate)
|       |       |-- OrderVolumeChart.jsx# Bar chart showing hourly / daily order counts
|       |       +-- PayoutTrendChart.jsx# Line chart showing daily payout volume in BDT
|       +-- hooks/
|           |-- useTelegramAuth.js     # Manages TMA initData extraction, session handshake, and errors
|           +-- useDashboardData.js    # SWR-style data fetching, background polling, and cache sync
```

#### 14.4.2 Dynamic Telegram Mini App Theme Synchronization

To ensure the Admin Control Center looks natively integrated across Telegram iOS, Android, and Desktop clients in both Dark and Light modes, CSS variables are dynamically mapped from `Telegram.WebApp.themeParams`:

```css
:root {
  --bg-color: var(--tg-theme-bg-color, #0f172a);
  --text-color: var(--tg-theme-text-color, #f8fafc);
  --hint-color: var(--tg-theme-hint-color, #94a3b8);
  --link-color: var(--tg-theme-link-color, #38bdf8);
  --button-color: var(--tg-theme-button-color, #2563eb);
  --button-text-color: var(--tg-theme-button-text-color, #ffffff);
  --secondary-bg-color: var(--tg-theme-secondary-bg-color, #1e293b);
  --card-border: rgba(148, 163, 184, 0.12);
}
```

---

### 14.5 Backend Implementation Specifications & File Plan

During implementation, modifications will be cleanly encapsulated into distinct modules without altering core bot business logic:

1. **`app/handlers/admin_api.py` (New File):**
   - `verify_telegram_webapp_init_data(init_data: str) -> dict`: Cryptographic HMAC-SHA256 signature verification and replay prevention.
   - `AdminSessionManager`: Thread-safe in-memory session cache holding token -> `{user_id, created_at, expires_at}`.
   - `handle_admin_api_request(method: str, path: str, headers: dict, body_bytes: bytes) -> tuple[int, dict, str]`: Dispatcher parsing requests, validating bearer tokens, calling dashboard service, and returning JSON responses.
2. **`app/services/admin_dashboard_service.py` (New File):**
   - `get_dashboard_overview(period: str) -> dict`: Computes aggregated metrics with a 30-second thread-safe in-memory cache to conserve Firestore read quotas.
   - `get_dashboard_charts(metric: str, days: int) -> dict`: Assembles daily/hourly buckets for order volume, payouts, and verification success rates.
   - `get_recent_activity(limit: int = 20) -> list[dict]`: Fetches recent orders, audit logs, and payout events formatted for UI consumption.
3. **`app/webhook.py` (Extension):**
   - Route interceptor delegating `/api/admin/*` to `handle_admin_api_request`.
   - Static file handler serving `/admin/assets/*` with appropriate MIME types (`application/javascript`, `text/css`, etc.) and HTTP `Cache-Control: public, max-age=31536000, immutable`.
   - SPA fallback serving `web/dist/index.html` for any `/admin/*` route not matched by static assets.
4. **`app/handlers/user_handlers.py` & `app/handlers/keyboards.py` (Extension):**
   - Add inline Web App button `📊 Admin Control Center` (`web_app=WebAppInfo(url=ADMIN_WEBAPP_URL)`) to the `/menu` and `/start` response, strictly gated behind `AppConfig.is_admin(user_id)`.

---

### 14.6 Production Docker Multi-Stage Build Specification

To compile the React Vite bundle without introducing Node.js runtime bloat or security risks into the production Python container, the production `Dockerfile` will be updated to a multi-stage configuration:

```dockerfile
# ==========================================
# Stage 1: Build Frontend SPA
# ==========================================
FROM node:20-alpine AS frontend-builder
WORKDIR /build
COPY web/package*.json ./
RUN npm ci --omit=optional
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

# Install runtime dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy application backend source
COPY app/ ./app/
COPY bot.py .

# Copy compiled frontend distribution from Stage 1
COPY --from=frontend-builder /build/dist ./web/dist

EXPOSE 8080
CMD ["python", "bot.py"]
```

---

### 14.7 Final Technical Risk & Mitigation Matrix

| Risk Category | Specific Risk Scenario | Severity | Mitigation & Architectural Safeguard |
| :--- | :--- | :---: | :--- |
| **Security** | Attacker intercepts `initData` and replays to unauthorized API calls. | High | 5-minute strict freshness window + in-memory one-time nonce tracking + ephemeral 30m session tokens kept only in React state. |
| **Security** | Non-admin user discovers Web App URL in browser. | High | Backend independently validates HMAC signature and checks `user_id` against `AppConfig.is_admin`. Returns `403 Forbidden` with audit log alert. |
| **Performance** | Frequent dashboard refreshes exhaust Firestore free read quotas. | Medium | 30-second in-memory aggregate KPI caching with thread-safe timestamp invalidation. Aggregation queries used where supported. |
| **Reliability** | Large static asset requests block incoming Telegram webhook updates. | Medium | `ThreadingHTTPServer` serves requests asynchronously on separate threads. Vite build assets are compressed (<1.5 MB total) with immutable caching. |
| **Data Integrity** | Dashboard calculations conflict with real balance ledger. | Critical | Metrics are strictly read-only projections. Dashboard never mutates balances. Currency is sourced strictly from `balances` and `ledger_transactions`. |
| **Deployments** | React build failures take down entire Render deployment. | Medium | Multi-stage Docker build halts at Stage 1 if frontend build fails, preventing broken runtime deployment. |

---

## 15. Final Security Edge Cases & Analytics Rigor Review

### 15.1 initData Replay Edge Cases & Security Guarantees

#### 1. Theft Before Legitimate Admin
- **Attack Scenario:** If an attacker intercepts `initData` in transit before the admin's client submits it, the attacker could theoretically execute `POST /api/admin/auth/session` first.
- **Consequence:** The server accepts the stolen `initData`, issues a session token to the attacker, and records the nonce. When the admin's client subsequently attempts authentication, it is rejected with `401 Unauthorized (Replay Detected)`.
- **Mitigation & Safeguard:**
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

### 15.2 Session Token and XSS Security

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

### 15.3 Nonce Cache Resource Management

- **Expiration & Cleanup:** Stored nonces carry an expiration timestamp: $\text{expires\_at} = \text{now} + 600\text{s}$ (10 minutes TTL).
- **Periodic Pruning:** Every nonce insertion purges expired keys ($\text{expires\_at} < \text{now}$) within the lock.
- **Memory Ceiling:** `MAX_NONCE_ENTRIES = 1000`.
- **Safe Eviction Behavior:** If the cache reaches capacity after expiring stale entries:
  - **The server will NOT silently evict unexpired nonces**, as doing so would weaken replay defense.
  - Instead, the server rejects incoming authentication with `503 Service Unavailable (Authentication Rate Capacity Exceeded)` and logs an alert. In practice, 1,000 nonces in 10 minutes accommodates $> 100\times$ the maximum expected administrative login rate.

---

### 15.4 Mathematical Precision for DAU / WAU / MAU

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

### 15.5 Implementation Verification Checklist

Before deploying Module 01 to production, the following test cases must pass:
- [ ] Stolen `initData` race: Replay of consumed `initData` returns `401 Unauthorized`.
- [ ] Fresh login revokes previous active session for the same admin ID.
- [ ] Token refresh cannot extend beyond absolute 8-hour cap.
- [ ] Nonce cache thread-safety under concurrent load (10 simultaneous handshakes).
- [ ] Nonce cache ceiling enforcement: Rejects with 503 rather than evicting unexpired nonces.
- [ ] DAU/WAU/MAU half-open query intervals strictly exclude future timestamps.
- [ ] Approval rate returns `null` and displays `N/A` when zero orders are resolved.
- [ ] Live Render URL confirmed from Render Dashboard prior to BotFather registration.
