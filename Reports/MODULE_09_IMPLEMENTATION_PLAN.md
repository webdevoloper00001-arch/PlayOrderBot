# MODULE 09 — REPORTS & ANALYTICS: IMPLEMENTATION PLAN

**Target Component:** Reports & Analytics System (PlayOrderBot Admin Panel)  
**Timezone Reference:** Asia/Dhaka (`UTC+06:00`, Bangladesh Standard Time - BST)  
**Repository Branch:** `main`  
**Base Commit:** `715ce7c83f9f4d1c4fdb6b306443c5b96791e20d`  
**Protected Files Status:** SHA-256 Verified Read-Only  

---

## 1. Executive Summary & Goals

Module 09 builds an authoritative, comprehensive reporting and analytics suite for the PlayOrderBot Admin Panel. It guarantees financial and operational auditability across orders, withdrawals, double-entry ledger transactions, user activities, and dispute settlements.

Key deliverables:
1. **Executive Dashboard & Overview Metrics:** Consolidated operational KPIs (Orders, Withdrawals, Rewards, Net Settlement, Users, Disputes/Refunds).
2. **Deep-Dive Analytics Modules:**
   - **Order Performance & Verification:** Auto-verification rates, processing latency, status distribution, expiration tracking.
   - **GPC vs. Coupon Analysis:** Volume share, pricing margin differential (`|List Price - Total| <= $0.20` classification), and redemption efficiency.
   - **Withdrawal Settlement Analytics:** Lifecycle breakdown (`REQUESTED`, `UNDER_REVIEW`, `APPROVED`, `PAID`, `REJECTED`), payment rail distribution (`bKash`, `Nagad`, `Rocket`, `Cellfin`, `USDT`, `Bank`), payout velocity, and zero-leakage accounting.
   - **Double-Entry Ledger Reconciliation:** Full debit/credit equality, balance validation, and 0-paisa discrepancy audit across liability and asset pools.
   - **User Growth & KYC Compliance:** Cohort acquisition, activation rate, balance holding, and compliance flags.
3. **Flexible Date Filtering & Presets:** Standard presets (`Today`, `Yesterday`, `Last 7 days`, `Last 30 days`, `This month`, `Previous month`, `Custom`) aligned strictly to Asia/Dhaka (`23:59:59.999999` end-of-day boundary).
4. **Security & Export Hardening:**
   - Strict RBAC: Super Admin, Admin, Auditor permitted; unauthorized requests fail closed (`401` / `403`).
   - CSV Formula Injection Defense: Mandatory escaping/prefixing with `'` for values beginning with `=`, `+`, `-`, `@`.
   - PDF 1.4 Exporting with table formatting and metadata headers.
5. **Frontend UI Upgrade:** Intuitive category selector, date preset pill bar, custom date pickers, executive KPI cards, status charts/breakdowns, and instant CSV/PDF export buttons.

---

## 2. Architecture & Data Flow

```
                      ┌──────────────────────────────────────────┐
                      │    Admin Panel Web UI (ReportsPage.jsx)  │
                      └────────────────────┬─────────────────────┘
                                           │
                     GET /api/admin/reports?type=...&start_date=...
                     GET /api/admin/reports/export?format=csv/pdf...
                                           ▼
                      ┌──────────────────────────────────────────┐
                      │        Admin API Handler (FastAPI)       │
                      │  - Session & CSRF Validation             │
                      │  - RBAC Check (reports:read)             │
                      │  - Audit Logging (REPORT_EXPORTED)       │
                      └────────────────────┬─────────────────────┘
                                           │
                                           ▼
                      ┌──────────────────────────────────────────┐
                      │       ReportingService (Python)          │
                      │  - Asia/Dhaka (+06:00) Time Alignment    │
                      │  - Date Range Filtering [start, end]     │
                      │  - Preset Calculators (Today, 7d, 30d)   │
                      │  - Ledger Double-Entry Audit             │
                      │  - CSV Sanitization (Formula Injection)  │
                      │  - PDF Report Generation                 │
                      └──────────────┬───────────────┬───────────┘
                                     │               │
                                     ▼               ▼
                      ┌─────────────────────┐ ┌─────────────────────┐
                      │   Firestore Repo    │ │   Ledger Service    │
                      │ (Orders, Users, WDs)│ │(Balanced Double-Ent)│
                      └─────────────────────┘ └─────────────────────┘
```

---

## 3. Detailed Component Plan

### 3.1 Backend: `app/services/reporting_service.py`
- **Date Presets & Timezone Handling:**
  - Implement helper `resolve_date_range(preset, start_date, end_date)` converting presets (`today`, `yesterday`, `last_7_days`, `last_30_days`, `this_month`, `last_month`, `custom`) into Asia/Dhaka `datetime` bounds.
  - End date normalized to `23:59:59.999999` to ensure no same-day records are excluded.
- **Executive Overview Generation:**
  - Build `_build_executive_overview` or enrich `_build_daily_summary` with complete multi-dimensional summary:
    - `total_orders`, `approved_orders`, `pending_orders`, `rejected_orders`, `expired_orders`
    - `total_reward_bdt` (from verified orders)
    - `total_withdrawals`, `pending_withdrawals`, `completed_withdrawals`, `rejected_withdrawals`
    - `total_payout_bdt` (completed only)
    - `total_users`, `active_users`, `new_users`
    - `total_refund_bdt`
- **GPC vs. Coupon Precision:**
  - Recognize item classification either via explicit `item_type` / `category` or via pricing difference `abs(list_price - total) <= 0.20` USD indicating Google Play Card (GPC) vs Google Play Coupon.
- **CSV Export Sanitization:**
  - Implement `_sanitize_csv_cell(value)` to prevent Spreadsheet Formula Injection:
    ```python
    def _sanitize_csv_cell(val: Any) -> Any:
        s = str(val)
        if s and s[0] in ('=', '+', '-', '@', '\t', '\r'):
            return f"'{s}"
        return val
    ```
- **PDF Export Generator:**
  - Maintain clean PDF generation utilizing `PdfService._create_report`.

### 3.2 Backend: `app/handlers/admin_api.py`
- Validate permissions: require `reports:read` for both `/api/admin/reports` and `/api/admin/reports/export`.
- Support query parameters: `type`, `start_date`, `end_date`, `preset`, `format`.
- Audit logging for export events with actor ID and parameters.

### 3.3 Mirror Parity
- Keep `functions/app/services/reporting_service.py` and `functions/app/handlers/admin_api.py` 100% synchronized with `app/`.

### 3.4 Frontend: `web/src/pages/ReportsPage.jsx`
- Add Timezone Header: clearly indicate `Asia/Dhaka (BST, UTC+6)`.
- Add Date Filter Toolbar:
  - Preset Buttons: `Today`, `Yesterday`, `Last 7 Days`, `Last 30 Days`, `This Month`, `Previous Month`, `Custom`.
  - Custom Date Range pickers (`From` and `To`).
- Executive Overview KPI Row:
  - Cards displaying key health metrics with visual icons and color badges.
- Visual Breakdown Charts:
  - Status Distribution (Progress bars / SVG donut).
  - Category Volume Comparison (GPC vs Coupon).
  - Payment Method Distribution (bKash, Nagad, USDT, Bank, etc.).
- Enhanced Data Table with search, record counts, and pagination or scrollable preview.
- CSV and PDF export triggers honoring the active filters.

---

## 4. Test Suite Specification (`tests/test_module_09_reports_analytics.py`)

1. **Date Range & Preset Tests:**
   - Test `today`, `yesterday`, `last_7_days`, `last_30_days`, `this_month`, `last_month`.
   - Verify Asia/Dhaka (+06:00) boundary alignment and `23:59:59.999999` end boundary.
2. **Order Analytics & GPC/Coupon Classification:**
   - Verify calculation of auto-verified vs manual orders.
   - Verify classification of GPC vs Coupon (including fallback margin rule).
3. **Withdrawal Settlement Integrity:**
   - Verify distinction between pending, paid, and rejected payouts.
   - Ensure rejected and unpaid withdrawals are excluded from completed payout totals.
4. **Ledger Reconciliation:**
   - Verify debit == credit equality and 0-paisa discrepancy verification.
5. **CSV Formula Injection Sanitization:**
   - Verify strings starting with `=`, `+`, `-`, `@` are safely quoted with `'`.
6. **RBAC & Authorization:**
   - Verify Super Admin, Admin, Auditor can access reports.
   - Verify unauthorized roles receive HTTP 403 Forbidden.
   - Verify unauthenticated requests receive HTTP 401 Unauthorized.
7. **Mirror Parity:**
   - Confirm byte-for-byte synchronization between `app/` and `functions/app/`.

---

## 5. Verification & Safety Safeguards
- Zero production database mutations (read-only verification).
- Protected files (`user_handlers.py`, `messages.py`, `WithdrawalsPage.jsx`, `client.js`) remain untouched.
- Stashed Paisa removal code remains isolated in stash.
