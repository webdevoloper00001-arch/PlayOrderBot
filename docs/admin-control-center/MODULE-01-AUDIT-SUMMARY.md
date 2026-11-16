# Admin Control Center — Module 01: Architecture Audit Summary

**Project:** PlayOrderBot Admin Control Center  
**Module:** Module 01 — Dashboard & Analytics  
**Date:** 2026-11-15  
**Document Status:** Complete Architecture & Planning Audit  

---

## 1. Executive Summary
This document provides an executive architectural audit for **Module 01: Dashboard & Analytics** of the new **PlayOrderBot Admin Control Center**. 

The Admin Control Center will be implemented as a **Telegram Mini App (TMA)** embedded within the existing Telegram Bot environment, powered by the current Python backend and using Cloud Firestore as the single authoritative datastore. No separate bot, external database, or third-party paid services will be introduced.

---

## 2. Key Architecture Findings

1. **Current Application Architecture:**
   - **Production Execution:** Runs on Render as a containerized web service with `WEBHOOK_MODE=true` and `USE_FIRESTORE=true` (`render.yaml`, `Dockerfile`, `app/webhook.py`).
   - **Persistence Layer:** Dual-architecture with `FirestoreRepository` (Google Cloud Firestore in production) and SQLite (`Database` with WAL mode in local development/tests).
   - **Admin Management:** Configured via `AppConfig.admin_ids` (`TELEGRAM_ADMIN_IDS` environment variable). The method `AppConfig.is_admin(telegram_id: int)` validates administrative permissions.
   - **Entrypoint:** Single bot process (`bot.py`) running python-telegram-bot v22+.

2. **Admin Entry Point Architecture:**
   - The bot will conditionally provide an inline or menu button (`📊 Admin Control Center`) with `web_app=WebAppInfo(url=...)` exclusively when `config.is_admin(user.id)` is True.
   - Standard users will never see, receive, or be exposed to the Admin Panel button.
   - When opened, Telegram passes cryptographic authentication parameters via `window.Telegram.WebApp.initData`.

3. **Zero-Trust Backend Security:**
   - The backend validates Telegram's cryptographic HMAC-SHA256 signature using `TELEGRAM_BOT_TOKEN`.
   - The user ID extracted from `initData` is validated against `AppConfig.is_admin`.
   - Any unauthenticated, expired (>24 hours), or non-admin request is rejected with `HTTP 401 Unauthorized` or `HTTP 403 Forbidden`. Even if a user discovers the Web App URL, they cannot access any data or APIs.

---

## 3. Data Mapping & KPI Calculation Matrix

| Dashboard Section | Core KPIs | Authoritative Firestore Source | Calculation Logic |
| :--- | :--- | :--- | :--- |
| **User Analytics** | Total Users, New Users Today, DAU, WAU (7D), MAU (30D) | `users`, `orders` | **DAU Rule:** Unique users submitting $\ge 1$ order on a given day in `Asia/Dhaka` ($00:00 - 23:59$). Set deduplication guarantees 1 user with multiple orders counts as 1. |
| **Order Analytics** | Total, Today, Pending, Approved, Rejected, 7D, 30D, Approval Rate, Rejection Rate | `orders` | Statuses: `submission_status` (`PENDING_REVIEW`, `APPROVED`, `REJECTED`). Approval rate calculated over resolved orders. |
| **Withdrawal Analytics** | Total Requests, Pending Queue, Paid Count, Rejected Count, Total BDT Requested, Total BDT Paid, Today's BDT Paid | `withdrawals` | Active statuses: `REQUESTED`, `UNDER_REVIEW`, `APPROVED`, `PROCESSING`, `PENDING`. Terminal: `PAID`, `REJECTED`. |
| **Financial Overview** | Available Balance, Paid Withdrawals, Pending Reservations, Lifetime Credits, Lifetime Refunds | `balances`, `ledger_transactions` | Authoritative BDT balances read from `balances` (`available_paisa`, `reserved_paisa`, `lifetime_paid_paisa`). Order counters are strictly decoupled from monetary values. |

---

## 4. Identified Gaps & Safe Solutions

| Identified Gap | Impact | Recommended Safe Solution |
| :--- | :--- | :--- |
| **1. User Activity Aggregations** | Firestore does not maintain pre-aggregated daily user activity tables. | **Phase 1:** Query `orders` with `created_at` range filter using field projection (`select=['user_id', 'created_at']`) and 60-second in-memory caching.<br>**Phase 2:** Optional lightweight rollup document `daily_stats/{YYYY-MM-DD}` written during order creation. |
| **2. Global Financial Totals** | Available balances are stored on individual user balance documents (`balances/{uid}`). | Use Cloud Firestore server-side aggregation (`aggregate(sum('available_paisa'), sum('reserved_paisa'))`) to fetch exact sums without downloading documents. |
| **3. WebApp Asset Hosting** | The Render container currently only serves `/health` and `/webhook`. | Either extend `app/webhook.py` to route `/api/admin/*` and static assets, or host the lightweight static SPA on Firebase Hosting (`playorderbot-a371b.web.app`) while pointing API calls to the existing container backend. |
| **4. User Names in Recent Orders** | `orders` documents store `user_id` but not the user's display name or username. | Batch-resolve user details for the top 10–20 orders using `get_user_by_id`, or denormalize `first_name` and `username` into order documents during creation. |

---

## 5. Summary of Deliverables & Next Steps

### Deliverables Created:
1. `docs/admin-control-center/module-01-dashboard-analytics.md`: Full architectural specification, layout proposal, KPI definitions, API specifications, and testing plan.
2. `docs/admin-control-center/MODULE-01-AUDIT-SUMMARY.md`: Concise executive summary of the architectural audit.

### Recommended Next Steps (Awaiting User Approval):
1. **Approval of Architecture & Layout:** Review and confirm the proposed Mini App layout, KPI definitions, and security model.
2. **Phase 1 Implementation:** Implement the Telegram Mini App authentication middleware (`TelegramInitDataValidator`) and Admin Dashboard analytics service with unit tests.
3. **Phase 2 Implementation:** Expose secure REST API routes for dashboard data.
4. **Phase 3 Implementation:** Build the responsive Admin Mini App frontend interface.
