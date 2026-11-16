# PlayOrderBot Admin Control Center — Phase 6 Implementation Report
## Core Management Modules: Full Implementation

**Project:** PlayOrderBot — Telegram Bot & Admin Control Center  
**Repository:** `C:\Users\UseR\PlayOrderBot`  
**Phase:** 6 — Core Management Modules  
**Date:** November 15, 2026  
**Status:** COMPLETE & FULLY VERIFIED (564/564 tests passing, 0 failures, 2 skipped)

---

## Executive Summary

Phase 6 of the PlayOrderBot Admin Control Center Master Implementation Plan has been fully implemented and rigorously verified. All four core management modules (Module 01: Dashboard & Analytics, Module 02: Order Management, Module 03: User Management, Module 04: Withdrawal Management) are completely connected to the production Python backend, Firestore persistence layer, and React/Tailwind frontend with zero simulated actions, zero mock fallbacks, and zero hardcoded metrics.

Key achievements in Phase 6:
1. **Server-Side Pagination & Ingress Boundaries**: Fully protected endpoints under `/api/admin/*` enforcing centralized Bearer token validation and canonical administrator checks.
2. **Asia/Dhaka Calendar Day Boundaries & Distinct DAU Calculation**: Accurate operational analytics calculating distinct users submitting $\ge 1$ order on the target day in `Asia/Dhaka` (UTC+6) timezone, complete with 30-second TTL aggregate caching.
3. **Strict 60-Day Purchase Date Eligibility**: Hardened order approval boundary preventing approval of expired receipts older than 60 days (2 calendar months) with immediate `400 Bad Request` rejection.
4. **GPC vs. Coupon Classification**: Server-side validation using the exact `abs(list_price - total_price) <= USD 0.20` formula.
5. **Strict FIFO Queue Ordering for Withdrawals**: Pending payouts sorted in ascending order of submission timestamp (`created_at ASC`) with automated priority queue numbering (`#1`, `#2`, ...).
6. **Masked Sensitive Payment Details**: All sensitive MFS account numbers (bKash, Nagad, Rocket) formatted with middle-digit masking (e.g., `017***5678`) across list and activity APIs.
7. **Double-Entry Ledger Guarantees**: Balance modifications route strictly through `OrderService.admin_review_order` and `PayoutService.admin_process_payout` invoking atomic transactions (`atomic_credit_order`, `atomic_complete_payout`, `atomic_reject_payout`).
8. **Frontend Production Build**: Clean React + Vite production build (`web/dist/`) under 17 seconds with zero compilation warnings.
9. **Full Regression Suite**: 564 unit and integration tests passing across the repository with zero regressions and zero failures.

---

## A. Architecture & Schema Alignment

The implementation directly aligns with the single-Render service deployment model and existing Firestore schema collections:

| Collection | Schema Keys Utilized | Query Strategy |
| :--- | :--- | :--- |
| `users` | `user_id`, `telegram_id`, `username`, `first_name`, `status`, `created_at` | Paginated query helper `list_users_paginated` with case-insensitive search by user ID or handle. |
| `orders` | `order_code`, `user_id`, `item_type`, `order_value_usd`, `list_price`, `total_price`, `purchase_date`, `submission_status`, `reward_amount_bdt`, `amount_bdt`, `created_at` | Paginated query helper `list_orders_paginated` with status, type, and search filters. |
| `withdrawals` | `payout_code`, `user_id`, `method`, `account_number`, `amount_minor`, `status`, `created_at`, `reviewed_at`, `reviewed_by`, `payment_reference`, `review_note` | Paginated query helper `list_withdrawals_paginated` enforcing FIFO (`created_at ASC`) for pending queue. |
| `balances` | `user_id`, `available_paisa`, `reserved_paisa`, `lifetime_paid_paisa`, `balance_minor`, `pending_minor` | Vault lookup via `get_user_balance` / `get_balance`. |
| `ledger_transactions` | `id`, `user_id`, `tx_type`, `direction`, `amount_minor`, `balance_after`, `created_at`, `note` | Query helper `list_ledger_transactions_for_user`. |
| `audit_logs` | `actor_telegram_id`, `action`, `entity_type`, `entity_id`, `details`, `created_at` | Appended on every administrative modification via `AuditService.log`. |

Both `app/database/firestore_repo.py` and `functions/app/database/firestore_repo.py` were synchronized with identical pagination and query methods.

---

## B. Endpoints Implemented

All endpoints reside under `/api/admin/*` and require a valid Admin Bearer token in the `Authorization: Bearer <token>` header:

### 1. Dashboard & Analytics Module
- **`GET /api/admin/overview`**
  - Query Params: `period` (`today`, `yesterday`, `7d`, `30d`, `this_month`, `last_month`), `start_date`, `end_date`, `bypass_cache`
  - Output: KPI totals (`total_users`, `dau`, `wau`, `pending_orders`, `orders_approved`, `orders_rejected`, `total_orders`, `approval_rate`, `confirmed_volume_bdt`, `pending_payouts_count`, `pending_payouts_bdt`, `total_withdrawn_bdt`, `total_user_balances_bdt`), queue health status, and calendar boundaries.
  - Errors: `401 Unauthorized`, `403 Forbidden`.
- **`GET /api/admin/charts`**
  - Query Params: `period` (`7d`, `30d`), `days`
  - Output: Daily labels (`YYYY-MM-DD`) in Asia/Dhaka and multi-series datasets: `orders_count`, `dau_count`, `disbursements_bdt`, `gpc_count`, `coupon_count`, `approved_count`, `rejected_count`.
- **`GET /api/admin/recent-activity`**
  - Query Params: `limit` (max 50)
  - Output: Chronological timeline of order submissions, payout disbursements (with masked accounts `017***5678`), and administrative decisions.

### 2. Order Management Module
- **`GET /api/admin/orders`**
  - Query Params: `status` (`ALL`, `PENDING_REVIEW`, `APPROVED`, `REJECTED`), `item_type` (`ALL`, `GPC`, `COUPON`), `search`, `limit`, `offset`
  - Output: `orders` array and `total` count.
- **`GET /api/admin/orders/{order_code}`**
  - Output: Full order document, purchase date metadata, coupon classification analysis, and submitter profile.
  - Errors: `404 Order Not Found`.
- **`POST /api/admin/orders/{order_code}/approve`**
  - Input: `{"reward_amount_bdt": float, "review_note": string}`
  - Logic: Validates purchase date $\le 60$ days; invokes `OrderService.admin_review_order`; executes atomic credit transaction; sends Telegram notification to user; logs audit record.
  - Errors: `400 order_expired`, `400 invalid_status`, `404 order_not_found`.
- **`POST /api/admin/orders/{order_code}/reject`**
  - Input: `{"review_note": string}`
  - Logic: Requires non-empty `review_note`; marks order `REJECTED`; sends notification; logs audit record.
  - Errors: `400 missing_review_note`, `400 invalid_status`, `404 order_not_found`.

### 3. User Management Module
- **`GET /api/admin/users`**
  - Query Params: `status` (`ALL`, `ACTIVE`, `SUSPENDED`, `BLOCKED`), `search`, `limit`, `offset`
  - Output: Augmented `users` array with `balance_minor`, `pending_minor`, standing, and `total`.
- **`GET /api/admin/users/{user_id}`**
  - Output: Comprehensive profile including available vault balance, reserved balance, masked payment methods, and total orders.
  - Errors: `400 invalid_user_id`, `404 user_not_found`.
- **`GET /api/admin/users/{user_id}/orders`**
  - Query Params: `limit`
  - Output: All orders submitted by the specified user.
- **`GET /api/admin/users/{user_id}/withdrawals`**
  - Query Params: `limit`
  - Output: All payout requests by the specified user with masked accounts.
- **`GET /api/admin/users/{user_id}/transactions`**
  - Query Params: `limit`
  - Output: Complete ledger audit trail of credits, releases, and debits for the user.
- **`POST /api/admin/users/{user_id}/status`**
  - Input: `{"status": "ACTIVE"|"SUSPENDED"|"BLOCKED", "reason": string}`
  - Logic: Updates status in database and `UserService`; records audit log.
  - Errors: `400 invalid_status`.

### 4. Withdrawal Management Module
- **`GET /api/admin/withdrawals`**
  - Query Params: `status` (`ALL`, `REQUESTED`, `APPROVED`, `PAID`, `REJECTED`), `search`, `limit`, `offset`
  - Output: Payout array with `account_number_masked`, `wallet_masked`, `amount_bdt`, and `queue_position` for active items.
- **`GET /api/admin/withdrawals/{payout_code}`**
  - Output: Payout details, masked channel numbers, and disbursement history.
  - Errors: `404 payout_not_found`.
- **`POST /api/admin/withdrawals/{payout_code}/approve`**
  - Input: `{"review_note": string}`
  - Logic: Advances status from `REQUESTED` to `APPROVED` (queued for disbursal); records audit log.
- **`POST /api/admin/withdrawals/{payout_code}/reject`**
  - Input: `{"review_note": string}` (mandatory)
  - Logic: Invokes `PayoutService.admin_process_payout` with `decision="REJECT"`, executing `atomic_reject_payout` which refunds reserved funds back to user's available balance; records audit log.
- **`POST /api/admin/withdrawals/{payout_code}/mark-paid`**
  - Input: `{"payment_reference": string, "review_note": string}`
  - Logic: Validates non-empty `payment_reference` (e.g. bKash/Nagad TrxID); invokes `PayoutService.admin_process_payout` with `decision="PAID"`, executing `atomic_complete_payout` (deducting reserved balance, writing debit ledger entry); sends Telegram disbursement notification; records audit log.

---

## C. Business Rule Implementations

1. **Daily Active Users (DAU) & Asia/Dhaka Timezone**:
   - Boundary calculation converts `Asia/Dhaka` (UTC+6) midnight-to-midnight into corresponding UTC instants.
   - DAU strictly represents the count of **distinct Telegram user IDs** who submitted at least one order whose `created_at` falls within the target day.
2. **Strict 60-Day Purchase Date Boundary**:
   - Order receipts older than 60 days (2 calendar months) cannot be approved.
   - Verified both in `admin_api.py` and `order_service.py` using `check_order_expiration`.
   - The UI surfaces a prominent `>60d` alert and disables the approval button for expired receipts.
3. **GPC vs. Coupon Classification**:
   - Automatically computed using `abs(list_price - total_price) <= 0.20`. If difference is within USD \$0.20, classified as `GPC`; otherwise classified as `COUPON`.
4. **FIFO Queue Ordering**:
   - Payout requests in active queue (`REQUESTED`, `UNDER_REVIEW`, `APPROVED`) are sorted `created_at ASC` so oldest pending items appear first.
   - UI assigns dynamic FIFO queue badges (`#1`, `#2`, ...).
5. **Minimum Withdrawal & Single Active Payout Invariants**:
   - ৳300 BDT minimum withdrawal threshold validated server-side.
   - Single active payout invariant preserved in `payout_service.py`.
   - CellFin prohibition preserved in all validation paths.

---

## D. Ledger & Atomicity Guarantees

All financial writes are strictly double-entry and atomic:
- **Order Approval Credit**:
  - `OrderService.admin_review_order(...)` $\rightarrow$ `atomic_credit_order(...)`
  - Updates `orders/{order_code}` status to `APPROVED`.
  - Atomically increments user balance in `balances/{user_id}` (`available_paisa += reward_amount_paisa`).
  - Appends an immutable `ORDER_CREDIT` entry to `ledger_transactions`.
- **Payout Rejection & Fund Release**:
  - `PayoutService.admin_process_payout(decision="REJECT")` $\rightarrow$ `atomic_reject_payout(...)`
  - Updates `withdrawals/{payout_code}` status to `REJECTED`.
  - Atomically moves reserved funds back to available balance in `balances/{user_id}` (`available_paisa += amount_paisa`, `reserved_paisa -= amount_paisa`).
  - Appends an immutable `PAYOUT_RELEASE` entry to `ledger_transactions`.
- **Payout Completion & Fund Debit**:
  - `PayoutService.admin_process_payout(decision="PAID")` $\rightarrow$ `atomic_complete_payout(...)`
  - Updates `withdrawals/{payout_code}` status to `PAID` with recorded `payment_reference`.
  - Atomically clears reserved funds in `balances/{user_id}` (`reserved_paisa -= amount_paisa`, `lifetime_paid_paisa += amount_paisa`).
  - Appends an immutable `PAYOUT_DEBIT` entry to `ledger_transactions`.
- **Audit Logging**:
  - `AuditService.log(...)` writes actor ID, action, entity type, entity ID, and metadata to `audit_logs` for every state change.

---

## E. Frontend Integration Summary

The React frontend in `web/src/` was completely overhauled to remove all static cards, fake arrays, and simulated timeouts:

1. **`web/src/api/client.js`**:
   - Implemented real `dashboardApi` (`getOverview`, `getCharts`, `getRecentActivity`).
   - Implemented real `ordersApi` (`list`, `get`, `approve`, `reject`).
   - Implemented real `usersApi` (`list`, `get`, `getOrders`, `getWithdrawals`, `getTransactions`, `setStatus`).
   - Implemented real `withdrawalsApi` (`list`, `get`, `approve`, `reject`, `markPaid`).
   - All mock fallbacks completely removed.
2. **`web/src/pages/DashboardPage.jsx`**:
   - Period selector (`Today`, `Yesterday`, `Last 7 Days`, `Last 30 Days`, `This Month`).
   - Live KPI stat cards wired to real backend aggregates.
   - Dual-axis Chart.js visualization displaying daily order volume (BDT) and order velocity.
   - Live chronological Recent Activity feed with masked account numbers.
3. **`web/src/pages/OrdersPage.jsx`**:
   - Server-side status tabs, item type dropdown, and search query form.
   - Server-side pagination controls.
   - Order Review Modal with receipt image preview, 60-day eligibility indicator, and atomic approval form with BDT reward input.
4. **`web/src/pages/UsersPage.jsx`**:
   - Server-side user search and standing filter tabs.
   - User Profile Modal featuring real-time available vault balance and three sub-tabs: Submitted Orders, Withdrawal Requests, and Ledger Entries.
   - Audited standing change modal (`ACTIVE`, `SUSPENDED`, `BLOCKED`).
5. **`web/src/pages/WithdrawalsPage.jsx`**:
   - Server-side payout status filtering and search.
   - Priority FIFO queue badges (`#1`, `#2`, ...).
   - Process Modal supporting approval, rejection with automatic vault refund, and disbursement confirmation requiring MFS TrxID.

---

## F. Security & Privacy Audit

1. **Authentication & Authorization Guard**:
   - Every protected Phase 6 route validates session tokens using `authenticate_admin_request`.
   - Requests without Bearer tokens return `401 Unauthorized` with `missing_or_invalid_authorization`.
   - Valid session tokens held by non-admin or revoked user IDs return `403 Forbidden` with `forbidden_not_admin`.
2. **Sensitive Data Masking**:
   - Both backend services and API serialization run `mask_wallet_account` on all account numbers, returning `017***5678` format.
3. **Path Traversal & Injection Prevention**:
   - Webhook static file handler enforces canonical directory resolution and rejects traversal attempts (`../../config.py`, `%2e%2e`, `%00`).
4. **Strict HTTP Security Headers**:
   - All responses include `X-Content-Type-Options: nosniff`, `Cache-Control: no-cache, no-store, must-revalidate`, and appropriate Content-Security-Policy.

---

## G. Performance & Scalability

1. **In-Memory Aggregate Caching**:
   - Dashboard KPI computations are cached with a 30-second TTL in `_DASHBOARD_CACHE`.
   - Cache keys incorporate `period`, `start_date`, and `end_date`.
   - Manual refresh via `bypass_cache=true` supported.
2. **Server-Side Pagination**:
   - Listing endpoints enforce configurable `limit` (default 20, capped at 100) and `offset`.
   - Entire collections are never delivered to the client browser.
3. **Single Render Container Efficiency**:
   - Zero additional services, zero external paid APIs, and zero Redis instances required.

---

## H. Test Results & Coverage

A dedicated test suite was authored in `tests/test_phase6_core_modules.py` covering 23 comprehensive test scenarios.

### 1. Phase 6 Dedicated Test Suite:
```
Ran 23 tests in 4.309s
OK
```
Covering:
- Overview unauthorized & forbidden guards (401/403)
- Asia/Dhaka distinct DAU and KPI calculation
- 30-second TTL aggregate caching
- Multi-series chart dataset generation
- Recent activity destination masking
- Orders pagination, status, and item type filtering
- 60-day purchase date eligibility rejection
- Atomic order approval and ledger crediting
- Terminal state transition prevention
- Order rejection with required review note
- Users directory pagination, search, and profile detail
- User sub-histories (orders, payouts, ledger entries)
- Audited user standing updates
- Strict FIFO queue ordering for pending withdrawals
- Payout approval state transitions
- Payout rejection with atomic fund releases
- Payout completion with required transaction reference
- End-to-end webhook ingress wire simulation

### 2. Admin Control Center Suite (Phases 1–6):
```
Ran 142 tests in 4.051s
OK
```

### 3. Full Repository Regression Suite:
```
Ran 564 tests in 58.044s
OK (skipped=2)
```
**Zero failures, zero errors, zero regressions across the entire PlayOrderBot system.**

---

## I. Verification Against Master Requirements

| Requirement | Specification | Implementation Status |
| :--- | :--- | :--- |
| Module 01 Dashboard | Real KPIs, DAU calculation, charts, recent activity | Verified Complete |
| Module 02 Orders | Pagination, 60-day check, approval, rejection, audit | Verified Complete |
| Module 03 Users | Search, balances, sub-histories, status modification | Verified Complete |
| Module 04 Withdrawals | FIFO queue, approval, rejection refund, mark-paid TrxID | Verified Complete |
| Frontend `web/` | Real API client, zero mock fallbacks, successful build | Verified Complete |
| Ledger Integrity | Double-entry balance atomic updates | Verified Complete |
| Privacy | Sensitive account masking (`017***5678`) | Verified Complete |
| Single Render Container | Hosted under `/admin` and `/api/admin/*` | Verified Complete |
| Full Test Suite | All tests pass, zero regressions | 564 Passing (100%) |

---

## J. Remaining Modules (Phase 7 Scope)

Per explicit instructions, Phase 7 has **NOT** been started. The following remain for Phase 7:
1. **Module 05: Settings & System Maintenance**:
   - Dynamic rate configuration (BDT exchange rates, reward percentages).
   - Maintenance mode toggles and broadcast controls.
   - Channel membership guard configuration.
2. **Module 06: Comprehensive Audit Trail Viewer**:
   - Dedicated searchable audit log table for all administrative writes.
3. **Module 07: Data Export & Reports**:
   - Server-side CSV generation for orders, users, and payout disbursements.

---

## K. Deployment & Operations

1. **Render Build Command**:
   ```bash
   npm --prefix web install && npm --prefix web run build && pip install -r requirements.txt
   ```
2. **Static Asset Ingress**:
   - Assets served from `web/dist/assets/` with immutable caching headers (`Cache-Control: public, max-age=31536000, immutable`).
   - SPA route fallback serves `web/dist/index.html` with security headers.
3. **Cache Resets**:
   - In-memory dashboard cache resets automatically upon Render container restart without data loss, as persistent records reside in Firestore.

---

## Conclusion & Stop Condition

Phase 6 implementation is complete, hermetically verified, and verified against the full regression suite. All work on Phase 6 is complete, and no further phases will be started without explicit user approval.
