# PlayOrderBot Phase 1 — Final Pre-Commit Code & Financial Audit Report

**Project:** PlayOrderBot Admin Control Center  
**Environment:** Render Production (`srv-dbqsjcou01pc73d80bjg`)  
**Target Branch:** `main`  
**Audit Date:** November 17, 2026  
**Auditor Role:** Quality Assurance & Financial Integrity Auditor (`code-reviewer-agent`)  
**Audit Verdict:** **PASSED — ZERO DEFECTS FOUND, 100% AUDIT CRITERIA MET**  
**Reference Document:** [PHASE_1_CRITICAL_FIXES_REPORT.md](file:///C:/Users/UseR/PlayOrderBot/PHASE_1_CRITICAL_FIXES_REPORT.md)

---

## Executive Audit Summary

A rigorous, independent pre-commit audit of all Phase 1 implementation files, calculations, APIs, frontend components, and test suites was conducted. The audit verified that:

1. **Financial calculations** mathematically isolate confirmed order revenue from withdrawal disbursements. No disbursement or payout can ever inflate or contaminate order volume metrics or charts.
2. **Distinct time-window metrics** for DAU (rolling 24h / Asia-Dhaka calendar day) and WAU (rolling 7d) evaluate distinct user IDs without synthetic duplication.
3. **Order status normalization** guarantees that `submission_status` and `status` are consistently synchronized across all endpoints, restoring the Pending Review modal and action buttons in `OrdersPage.jsx` while preserving the 60-day eligibility check and atomic double-entry ledger settlements.
4. **Withdrawal configuration** accurately presents the authoritative ৳300 BDT minimum in `SettingsPage.jsx`, matching backend enforcement in `SettingsService` and `config.py`.
5. **Mirror parity** between `app/` and `functions/app/` is verified at 100% byte-for-byte SHA-256 equivalence.
6. **Full test suite** executed 650 unit and integration tests with **0 failures and 0 errors** (`OK, skipped=2`), and the frontend production build compiled cleanly with zero warnings or errors.

---

## 1. Financial Calculation Audit

### A. Authoritative Reward Field Hierarchy
- **Implementation File:** [app/services/admin_dashboard_service.py#L147-L162](file:///C:/Users/UseR/PlayOrderBot/app/services/admin_dashboard_service.py#L147-L162)
- **Hierarchy Verified:**
  $$\text{RewardBDT}(o) = \begin{cases} 
  \text{Decimal}(o[\text{'reward\_amount\_bdt'}]) & \text{if present} \\
  \text{Decimal}(o[\text{'amount\_bdt'}]) & \text{elif present} \\
  \frac{\text{Decimal}(o[\text{'reward\_amount\_minor'}])}{100} & \text{elif present} \\
  \frac{\text{Decimal}(o[\text{'reward\_amount\_paisa'}])}{100} & \text{elif present} \\
  \frac{\text{Decimal}(o[\text{'amount\_minor'}])}{100} & \text{elif present} \\
  \text{Decimal}('0.0') & \text{otherwise}
  \end{cases}$$
- **Audit Findings:** Precision is preserved using Python's `Decimal` class, avoiding IEEE 754 floating-point inaccuracies. If all fields are null or invalid, it safely evaluates to `Decimal('0.0')` without throwing an unhandled exception.

### B. Status Handling (`APPROVED` vs `COMPLETED`)
- **Verified Code:** [app/services/admin_dashboard_service.py#L303](file:///C:/Users/UseR/PlayOrderBot/app/services/admin_dashboard_service.py#L303) and [L547](file:///C:/Users/UseR/PlayOrderBot/app/services/admin_dashboard_service.py#L547)
- **Condition:** `status in ("APPROVED", "COMPLETED")`
- **Audit Findings:** Both legacy `COMPLETED` and standard `APPROVED` orders contribute to confirmed order volume. Incomplete, pending, and rejected statuses are strictly excluded.

### C. Exclusion of Rejected, Pending, and Duplicate Orders
- **Pending Orders:** `status == "PENDING_REVIEW"` increments `pending_orders` counter only. Never added to `total_confirmed_order_volume_bdt` or `period_confirmed_order_volume_bdt`.
- **Rejected Orders:** `status in ("REJECTED", "CANCELLED")` increments `rejected_orders` counter only. Never added to confirmed order volume.
- **Deduplication:** In `get_charts`, orders are deduplicated using `seen_order_ids: Set[str]`. In `get_overview`, documents stream directly from Firestore collections where document IDs are inherently distinct.

### D. Separation of Withdrawal Disbursements from Order Revenue
- **Verified Code:** [app/handlers/admin_api.py#L2951-L2956](file:///C:/Users/UseR/PlayOrderBot/app/handlers/admin_api.py#L2951-L2956)
  ```python
  "confirmed_volume_bdt": kpis.get("confirmed_order_volume_bdt", 0.0),
  "total_volume_bdt": kpis.get("total_confirmed_order_volume_bdt", 0.0),
  "total_withdrawn_bdt": kpis.get("total_paid_bdt", 0.0),
  "period_withdrawn_bdt": kpis.get("payouts_disbursed_bdt", 0.0),
  ```
- **Charts Dataset Isolation:** [app/handlers/admin_api.py#L2988-L2995](file:///C:/Users/UseR/PlayOrderBot/app/handlers/admin_api.py#L2988-L2995)
  Former code that copied `disbursements_bdt` into `order_volume_bdt` was removed. If `order_volume_bdt` has no data, it defaults to `[0.0] * num_labels`.
- **Frontend Isolation:** [web/src/pages/DashboardPage.jsx#L164](file:///C:/Users/UseR/PlayOrderBot/web/src/pages/DashboardPage.jsx#L164)
  `rawVolumeData = charts?.datasets?.order_volume_bdt;` with zero fallback to `disbursements_bdt`.

### E. Distinct DAU & WAU Calculations
- **Verified Code:** [app/services/admin_dashboard_service.py#L285-L335](file:///C:/Users/UseR/PlayOrderBot/app/services/admin_dashboard_service.py#L285-L335)
  - `dau_cutoff = ref_now - timedelta(hours=24)`
  - `wau_cutoff = ref_now - timedelta(days=7)`
  - `dhaka_today_start = ref_now.astimezone(DHAKA_TZ).replace(hour=0, minute=0, second=0, microsecond=0).astimezone(timezone.utc)`
- **Deduplication:** User IDs are cast to integers and stored in Python sets (`dau_distinct_users.add(uid_int)`, `wau_distinct_users.add(uid_int)`). Multiple orders from the same user within the period are counted as a single active user.
- **Audit Findings:** Verified by regression test `test_distinct_wau_and_dau_calculation`: User 201 (2 orders today) and User 202 (1 order today) yield DAU = 2; Users 201, 202, 203 (2d ago), and 204 (4d ago) yield WAU = 4.

### F. Timezone Boundaries & Timestamps
- Asia/Dhaka (`UTC+6`) calendar day start and end are computed via `get_period_boundaries()`.
- Timestamps are parsed safely via `parse_iso_or_sql_dt()` which accepts ISO-8601 strings (`2026-11-17T12:00:00Z`), SQL format (`%Y-%m-%d %H:%M:%S`), and UNIX epoch timestamps (seconds and milliseconds).
- Clock drift / future timestamps $> \text{ref\_now} + 60\text{s}$ are safely rejected.

---

## 2. Orders Approval & Lifecycle Audit

### A. Status Normalization
- **Implementation File:** [app/handlers/admin_api.py#L3019-L3046](file:///C:/Users/UseR/PlayOrderBot/app/handlers/admin_api.py#L3019-L3046)
- **Function:** `_normalize_order_record(o)`
  - Sets `doc["submission_status"] = raw_status`
  - Sets `doc["status"] = raw_status`
  - Derives `reward_amount_bdt` from minor/paisa fields if missing
- **Endpoints Covered:**
  1. `GET /api/admin/orders` (paginated list)
  2. `GET /api/admin/orders/{order_code}` (single detail)
  3. `POST /api/admin/orders/{order_code}/approve` (approved response)
  4. `POST /api/admin/orders/{order_code}/reject` (rejected response)

### B. Pending Review Modal Availability
- **Verified Code:** [web/src/pages/OrdersPage.jsx#L506-L560](file:///C:/Users/UseR/PlayOrderBot/web/src/pages/OrdersPage.jsx#L506-L560)
- Condition: `{(selectedOrder.status === 'PENDING_REVIEW' || selectedOrder.submission_status === 'PENDING_REVIEW') ? (...) : (...)}`
- **Audit Findings:** The modal renders the BDT Reward Input, the Review Note textarea, and both the `Reject Order` and `Approve & Credit BDT` buttons whenever an order is pending.

### C. 60-Day Eligibility Rule Enforcement
- **Backend Enforcement:** [app/handlers/admin_api.py#L3119-L3142](file:///C:/Users/UseR/PlayOrderBot/app/handlers/admin_api.py#L3119-L3142)
  `is_expired, _ = check_order_expiration(p_dt, ref_now, months=2)`
  If the purchase date is older than 60 days (2 calendar months), the API returns HTTP 400 with `error: "order_expired"`.
- **Frontend Safeguard:** [web/src/pages/OrdersPage.jsx#L553](file:///C:/Users/UseR/PlayOrderBot/web/src/pages/OrdersPage.jsx#L553)
  `disabled={submitting || isOrderExpired(selectedOrder.purchase_date)}`
  The Approve button is visibly disabled and tagged with `>60d` in the table.

### D. Atomic Ledger Settlement & Duplicate Approval Protection
- **Status Check:** [app/handlers/admin_api.py#L3106-L3117](file:///C:/Users/UseR/PlayOrderBot/app/handlers/admin_api.py#L3106-L3117)
  ```python
  curr_status = (order.get("submission_status") or order.get("status") or "").upper()
  if curr_status != "PENDING_REVIEW":
      return 400, "invalid_status", f"Order cannot be approved: current status is {curr_status}."
  ```
  Any attempt to re-approve an approved or rejected order fails immediately.
- **Atomic Credit:** Calls `ord_svc.admin_review_order()`, which invokes `order_repo.atomic_approve_order_with_credit()`. This executes a Firestore atomic transaction updating the order status, crediting the user balance, and inserting double-entry transaction record `TX_ORDER_CREDIT` in `ledger_transactions`.
- **Audit Trail:** Calls `aud_svc.log(actor_telegram_id=auth_user_id, action="ORDER_APPROVE", ...)` to record the administrative decision.

---

## 3. Withdrawal Configuration Audit

### A. Frontend Setting Alignment
- **Verified Code:** [web/src/pages/SettingsPage.jsx#L10](file:///C:/Users/UseR/PlayOrderBot/web/src/pages/SettingsPage.jsx#L10)
  `const [minWithdrawal, setMinWithdrawal] = useState('300');`
- **Audit Findings:** The incorrect hardcoded default of ৳100 has been replaced with `'300'`, providing visual and operational consistency with the backend limit.

### B. Backend Withdrawal Rules Untouched
- **`config.py` Check:** [config.py#L38](file:///C:/Users/UseR/PlayOrderBot/config.py#L38)
  `min_payout_bdt_paisa: int = 30000` (৳300.00 BDT) — untouched.
- **`settings_service.py` Check:** [app/services/settings_service.py#L17](file:///C:/Users/UseR/PlayOrderBot/app/services/settings_service.py#L17)
  `"min_payout_bdt_paisa": "30000"` — untouched.
- **Withdrawal Validation Check:** `payout_service.py` rules enforcing minimum withdrawal $\ge 30,000$ paisa and prohibition of CellFin accounts remain unmodified and active.

---

## 4. Regression & Security Audit

### A. Changed Files Verification
Only the intended Phase 1 files and regression tests were modified:
1. `app/services/admin_dashboard_service.py` (KPIs, WAU/DAU, confirmed volume)
2. `app/handlers/admin_api.py` (overview normalization, order status aliasing, charts dataset isolation)
3. `app/database/firestore_repo.py` (mock order filter support)
4. `functions/app/services/admin_dashboard_service.py` (mirror copy)
5. `functions/app/handlers/admin_api.py` (mirror copy)
6. `functions/app/database/firestore_repo.py` (mirror copy)
7. `web/src/pages/DashboardPage.jsx` (volume chart & card subtext)
8. `web/src/pages/OrdersPage.jsx` (order status check & modal action render)
9. `web/src/pages/SettingsPage.jsx` (৳300 default)
10. `tests/test_phase6_core_modules.py` (updated overview assertions)
11. `tests/test_phase1_critical_fixes.py` (new test suite)

### B. Byte-for-Byte SHA-256 Parity Audit
```
[MATCH] app/services/admin_dashboard_service.py   <==> functions/app/services/admin_dashboard_service.py
        SHA256: 2A582653232DAA5355ED2A8EF4EFAF6229682DD4537DDAF430A3BF85E5337C44

[MATCH] app/handlers/admin_api.py                 <==> functions/app/handlers/admin_api.py
        SHA256: 3493F6ACC688BB9F628ABF7282F5365F69B148A76DFCD4DCB203AA9FBD60DEDF

[MATCH] app/database/firestore_repo.py            <==> functions/app/database/firestore_repo.py
        SHA256: 3A6E40A6A631DCDD89B61D9C4625305B46D7D944F70E460662A769DF0D1893A9

[MATCH] app/handlers/user_handlers.py             <==> functions/app/handlers/user_handlers.py
        SHA256: 74A65FBBC6024D2C4B0A28BAD535E5A0C6BF64C3ACD3039A3C2A9CE57545D40D

[MATCH] app/localization/messages.py              <==> functions/app/localization/messages.py
        SHA256: A1CFC197FAA6B99A856E1068B1CD1C55EE6482BD2CA8197779F67990479A9BD4
```
**Verdict:** **100% Mirror Parity across all 5 mirrored file pairs.**

### C. Security & Authorization Checks
- All admin API routes require valid Bearer token verification via `authenticate_admin_request()`.
- Second-layer password authorization, brute-force lockout (5 attempts / 60s), and absolute 90-day session caps remain active.
- Sensitive payment account numbers remain masked in recent activity logs and normal views.
- No secrets or credentials were added to repository files or logs.

---

## 5. Final Test Verification Results

### A. Full Backend Test Suite
- **Command:** `& .venv\Scripts\python.exe -m unittest discover -s tests -p "test_*.py"`
- **Test Count:** **650 tests**
- **Execution Time:** **121.849 seconds**
- **Outcome:** **`OK (skipped=2)`**
- **Failures:** **0**
- **Errors:** **0**

### B. Frontend Production Compilation
- **Command:** `cd web; npm run build`
- **Tooling:** Vite v6.4.6
- **Modules Transformed:** **1,621 modules**
- **Build Time:** **11.21 seconds**
- **Assets Created:**
  - `dist/index.html` (1.38 kB)
  - `dist/assets/index-BxGs31g5.css` (31.34 kB)
  - `dist/assets/icons-D0Xws3ev.js` (26.68 kB)
  - `dist/assets/index-D_RoxXth.js` (115.37 kB)
  - `dist/assets/vendor-CdXkmtmF.js` (134.66 kB)
  - `dist/assets/charts-BrzabdOl.js` (166.44 kB)
- **Outcome:** Clean production build with zero warnings or errors.

---

## 6. Audit Verdict & Scope Compliance

- [x] **No Concrete Defects Found:** Every implemented fix behaves in strict alignment with business rules and mathematical requirements.
- [x] **Zero Production Mutations:** Production Firestore remained 100% read-only throughout all audit steps.
- [x] **Zero Git Scope Violations:** No git commits, pushes, or deployments were executed. Unrelated working tree files remain preserved.
- [x] **Phase Scope Enforced:** Phase 1 is complete. Phases 2, 3, and 4 remain untouched pending future instruction.

**Ready for user review and commit authorization.**
