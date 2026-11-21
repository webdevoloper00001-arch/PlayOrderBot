# PlayOrderBot Admin Panel — Phase 1 Critical Fixes Verification Report

**Project:** PlayOrderBot Admin Control Center  
**Environment:** Render Production (`srv-dbqsjcou01pc73d80bjg`)  
**Target Branch:** `main`  
**Execution Date:** November 17, 2026  
**Status:** **PHASE 1 COMPLETE — VERIFIED & READY FOR USER REVIEW**  
**Audit Source Reference:** [PLAYORDERBOT_ADMIN_REAL_DATA_INTEGRITY_AUDIT.md](file:///C:/Users/UseR/PlayOrderBot/PLAYORDERBOT_ADMIN_REAL_DATA_INTEGRITY_AUDIT.md)

---

## Executive Summary

Phase 1 critical engineering and data integrity fixes have been successfully implemented and verified across both backend services and frontend interfaces of the PlayOrderBot Admin Control Center. All three approved targets have been resolved:

1. **Dashboard Financial Accuracy Restored:** The metric card titled *"Confirmed Order Volume"* and the line chart *"Confirmed Volume (BDT)"* were completely decoupled from withdrawal payout disbursements. Confirmed Order Volume is now computed exclusively from eligible confirmed orders (`submission_status IN ('APPROVED', 'COMPLETED')`), summing their business-defined BDT reward amounts. Withdrawal disbursements are preserved as distinct financial metrics (`total_withdrawn_bdt`, `period_withdrawn_bdt`, `pending_payouts_bdt`).
2. **True Operational WAU / DAU Calculation:** Weekly Active Users (`wau`) is now computed by evaluating distinct users submitting orders over a rolling 7-day window ($t \ge \text{now} - 7\text{d}$), eliminating the previous bug where `wau` was a hardcoded copy of 1-day `dau`.
3. **Order Management Review Functionality Restored:** The mismatch between Firestore's stored `submission_status` and the frontend's expected `status` property was eliminated. The API now returns both properties and normalizes reward amounts. In `OrdersPage.jsx`, action controls (Review Note, Reward Input, Approve, and Reject buttons) render reliably in the Pending Review modal, while strictly preserving the 60-day purchase eligibility boundary.
4. **Authoritative ৳300 BDT Minimum Withdrawal UI Alignment:** `SettingsPage.jsx` was aligned with `SettingsService` and `config.py` by removing the incorrect hardcoded default of ৳100 BDT and setting it to the authoritative backend minimum of ৳300 BDT (`min_payout_bdt_paisa: 30000`).

---

## 1. Root Cause Analysis

### Bug 1: Financial Metric Misattribution (Dashboard Confirmed Order Volume)
- **Root Cause:** In [admin_api.py:2951-2955](file:///C:/Users/UseR/PlayOrderBot/app/handlers/admin_api.py#L2951-L2955), `confirmed_volume_bdt` and `total_volume_bdt` were mapped directly to `kpis.get("total_paid_bdt", 0.0)`. In [admin_dashboard_service.py:328](file:///C:/Users/UseR/PlayOrderBot/app/services/admin_dashboard_service.py#L328), `total_paid_bdt` is computed by summing completed **withdrawals** (`status == 'PAID'`). Consequently, money paid out to users was presented to administrators as earned order revenue!
- **Secondary Volume Bug:** In [admin_api.py:2989-2992](file:///C:/Users/UseR/PlayOrderBot/app/handlers/admin_api.py#L2989-L2992), if `order_volume_bdt` was missing or zero, the backend copied `disbursements_bdt` into `order_volume_bdt`. In [DashboardPage.jsx:166](file:///C:/Users/UseR/PlayOrderBot/web/src/pages/DashboardPage.jsx#L166), `rawVolumeData` fell back to `charts?.datasets?.disbursements_bdt`, resulting in withdrawal velocity being plotted as order volume.

### Bug 2: Fabricated WAU Metric
- **Root Cause:** In [admin_api.py:2943](file:///C:/Users/UseR/PlayOrderBot/app/handlers/admin_api.py#L2943), Weekly Active Users was assigned as `"wau": kpis.get("active_users_dau", 0)`. The backend never aggregated a 7-day distinct user set, creating a fake duplicate of the 1-day DAU count.

### Bug 3: Orders Field Mapping Bug Suppressing Review Modal
- **Root Cause:** Firestore stores order documents using the field `submission_status` (`"PENDING_REVIEW"`, `"APPROVED"`, `"REJECTED"`). In [OrdersPage.jsx:375, 506](file:///C:/Users/UseR/PlayOrderBot/web/src/pages/OrdersPage.jsx#L506), the frontend inspected `selectedOrder.status`. Because the backend returned raw Firestore document dictionaries without aliasing `submission_status` to `status`, `selectedOrder.status` evaluated to `undefined`. As a result, `{selectedOrder.status === 'PENDING_REVIEW'}` evaluated to `false`, causing the review note, reward input, and Approve/Reject buttons to never render!

### Bug 4: Inconsistent Settings Minimum Withdrawal
- **Root Cause:** In [SettingsPage.jsx:10](file:///C:/Users/UseR/PlayOrderBot/web/src/pages/SettingsPage.jsx#L10), the component initialized `const [minWithdrawal, setMinWithdrawal] = useState('100')`. However, the authoritative backend configuration in [settings_service.py:17](file:///C:/Users/UseR/PlayOrderBot/app/services/settings_service.py#L17) and [config.py:38](file:///C:/Users/UseR/PlayOrderBot/config.py#L38) enforces ৳300 BDT (`min_payout_bdt_paisa: 30000`).

---

## 2. Exact Changed Files

| File Path | Mirror Parity File | Purpose of Change |
|---|---|---|
| [admin_dashboard_service.py](file:///C:/Users/UseR/PlayOrderBot/app/services/admin_dashboard_service.py) | [functions/.../admin_dashboard_service.py](file:///C:/Users/UseR/PlayOrderBot/functions/app/services/admin_dashboard_service.py) | Added `_extract_order_reward_bdt()`, isolated period/total confirmed order volume from payouts, calculated rolling 24h DAU and 7d WAU, calculated true pending payout amount, and handled repository query exceptions explicitly. |
| [admin_api.py](file:///C:/Users/UseR/PlayOrderBot/app/handlers/admin_api.py) | [functions/.../admin_api.py](file:///C:/Users/UseR/PlayOrderBot/functions/app/handlers/admin_api.py) | Mapped `confirmed_volume_bdt` to `confirmed_order_volume_bdt`, removed cross-copying of disbursements into chart order volume, and implemented `_normalize_order_record()` for all orders endpoints. |
| [firestore_repo.py](file:///C:/Users/UseR/PlayOrderBot/app/database/firestore_repo.py) | [functions/.../firestore_repo.py](file:///C:/Users/UseR/PlayOrderBot/functions/app/database/firestore_repo.py) | Updated mock filtering to support both `submission_status` and `status`. |
| [DashboardPage.jsx](file:///C:/Users/UseR/PlayOrderBot/web/src/pages/DashboardPage.jsx) | *Frontend only* | Removed fallback to `disbursements_bdt` in chart series and updated Stat Card 1 to display Confirmed Order Volume with clear subtext distinguishing Total Volume and Disbursed Volume. |
| [OrdersPage.jsx](file:///C:/Users/UseR/PlayOrderBot/web/src/pages/OrdersPage.jsx) | *Frontend only* | Defensively checks `order.status || order.submission_status`, pre-fills suggested reward input, and ensures the review and decision modal renders reliably. |
| [SettingsPage.jsx](file:///C:/Users/UseR/PlayOrderBot/web/src/pages/SettingsPage.jsx) | *Frontend only* | Updated initial minimum withdrawal state from `'100'` to `'300'`. |
| [test_phase6_core_modules.py](file:///C:/Users/UseR/PlayOrderBot/tests/test_phase6_core_modules.py) | *Test suite* | Added assertions verifying `confirmed_volume_bdt` equals 350.0 BDT and `wau` equals 3 distinct users. |
| [test_phase1_critical_fixes.py](file:///C:/Users/UseR/PlayOrderBot/tests/test_phase1_critical_fixes.py) | *New test suite* | Added 6 dedicated regression tests covering all 5 discovered issues. |

---

## 3. Before vs. After Behavior Matrix

| Feature / Behavior | Before Phase 1 Fix | After Phase 1 Fix |
|---|---|---|
| **Dashboard Confirmed Order Volume** | Displayed completed withdrawal disbursements (`total_paid_bdt`). Example: ৳5,000 paid out appeared as ৳5,000 order volume. | Displays true sum of credited rewards from approved orders (`confirmed_order_volume_bdt`). Withdrawals are completely isolated. |
| **Dashboard Volume Chart** | Line chart plotted withdrawal payouts whenever order volume was missing or zero due to cross-copying in backend. | Strictly plots daily confirmed order reward volume (`order_volume_bdt`), with zero fallback to disbursements. |
| **Active Users (WAU)** | Fake copy of 1-day DAU (`"wau": kpis.get("active_users_dau", 0)`). | Distinct users submitting $\ge 1$ order in the rolling 7-day window ($t \ge \text{now} - 7\text{d}$). |
| **Active Users (DAU)** | Filtered by period start/end or 1 day. | Distinct users submitting $\ge 1$ order in the rolling 24-hour window ($t \ge \text{now} - 24\text{h}$) or today in Asia/Dhaka. |
| **Pending Payouts BDT** | Mapped to `total_reserved_bdt` (user vault reserved balance). | Sums actual pending withdrawal amounts (`sum(amount_minor / 100)` for active payouts). |
| **Vault User Balances** | Ignored documents storing `balance_minor` or `pending_minor`. | Normalizes `int(b.get("available_paisa") or b.get("balance_minor") or 0)`. |
| **Orders Table & Review Modal** | `order.status` evaluated to `undefined`. Review action modal buttons failed to render. | Both `status` and `submission_status` are populated. Review note, reward input, and Approve/Reject buttons render properly. |
| **Settings Minimum Withdrawal** | Displayed hardcoded ৳100 BDT in input field. | Displays authoritative ৳300 BDT in input field, matching backend enforcement. |

---

## 4. Financial Calculation Methodology

### A. Confirmed Order Volume (BDT)
$$\text{Confirmed Volume}_{\text{period}} = \sum_{o \in \text{Orders}_{\text{period}}} \text{RewardBDT}(o) \quad \text{where } \text{status}(o) \in \{\text{'APPROVED'}, \text{'COMPLETED'}\}$$

$$\text{Total Confirmed Volume} = \sum_{o \in \text{Orders}_{\text{all}}} \text{RewardBDT}(o) \quad \text{where } \text{status}(o) \in \{\text{'APPROVED'}, \text{'COMPLETED'}\}$$

Where $\text{RewardBDT}(o)$ extracts in order of precedence:
1. `o.reward_amount_bdt`
2. `o.amount_bdt`
3. `Decimal(o.reward_amount_minor) / 100`
4. `Decimal(o.reward_amount_paisa) / 100`
5. `Decimal(o.amount_minor) / 100`

### B. Withdrawal Disbursements (BDT)
$$\text{Disbursed Volume}_{\text{period}} = \sum_{w \in \text{Withdrawals}_{\text{period}}} \frac{\text{amount\_minor}(w)}{100} \quad \text{where } \text{status}(w) == \text{'PAID'}$$

$$\text{Pending Payouts BDT} = \sum_{w \in \text{Withdrawals}_{\text{active}}} \frac{\text{amount\_minor}(w)}{100}$$

Where active statuses comprise: `{'REQUESTED', 'UNDER_REVIEW', 'APPROVED', 'PROCESSING', 'PENDING'}`.

### C. Active Users (DAU & WAU)
$$\text{DAU} = \left| \{ \text{user\_id}(o) \mid o \in \text{Orders}, \; \text{created\_at}(o) \ge \text{now} - 24\text{h} \lor \text{created\_at}(o) \ge \text{start\_dhaka\_today} \} \right|$$

$$\text{WAU} = \left| \{ \text{user\_id}(o) \mid o \in \text{Orders}, \; \text{created\_at}(o) \ge \text{now} - 7\text{d} \} \right|$$

---

## 5. Verification & Test Results

### 1. Regression Test Suite (`tests/test_phase1_critical_fixes.py`)
- `test_dashboard_confirmed_order_volume_isolated_from_payouts`: **PASS** (Confirmed volume = ৳370.0 BDT, Payouts = ৳5,000.0 BDT, Pending payouts = ৳1,200.0 BDT, Vault balances = ৳2,000.0 BDT).
- `test_distinct_wau_and_dau_calculation`: **PASS** (DAU = 2, WAU = 4, verifying distinct time window segregation).
- `test_charts_datasets_order_volume_not_overwritten_by_disbursements`: **PASS** (Order volume = 0.0 BDT, Disbursements = 1,000.0 BDT, zero cross-copying).
- `test_orders_list_and_detail_normalize_status_and_rewards`: **PASS** (Both `status` and `submission_status` populated, reward normalized).
- `test_order_approval_retains_60_day_rule_and_returns_normalized_status`: **PASS** (Expired order rejected with `400 order_expired`; valid order approved and returns normalized status).
- `test_settings_service_and_config_enforce_300_bdt_minimum`: **PASS** (30,000 paisa / 300.0 BDT verified).

### 2. Full Test Suite Execution
Command executed:
```powershell
& .venv\Scripts\python.exe -m unittest discover -s tests -p "test_*.py"
```
**Output:**
```
Ran 650 tests in 155.741s
OK (skipped=2)
Exit Code: 0
```
- Total test count increased from 644 to **650 tests**.
- **0 Failures, 0 Errors.**

### 3. Frontend Production Compilation
Command executed in `web/`:
```powershell
npm run build
```
**Output:**
```
vite v6.4.6 building for production...
✓ 1621 modules transformed.
dist/index.html                   1.38 kB │ gzip:  0.69 kB
dist/assets/index-BxGs31g5.css   31.34 kB │ gzip:  6.08 kB
dist/assets/icons-D0Xws3ev.js    26.68 kB │ gzip:  6.80 kB
dist/assets/index-D_RoxXth.js   115.37 kB │ gzip: 25.82 kB
dist/assets/vendor-CdXkmtmF.js  134.66 kB │ gzip: 43.22 kB
dist/assets/charts-BrzabdOl.js  166.44 kB │ gzip: 58.44 kB
✓ built in 12.63s
Exit Code: 0
```

### 4. Byte-for-Byte SHA-256 Mirror Parity Verification
```powershell
app/services/admin_dashboard_service.py           == functions/app/services/admin_dashboard_service.py           (2A582653232DAA5355ED2A8EF4EFAF6229682DD...)
app/handlers/admin_api.py                         == functions/app/handlers/admin_api.py                         (3493F6ACC688BB9F628ABF7282F5365F69B148A...)
app/database/firestore_repo.py                    == functions/app/database/firestore_repo.py                    (3A6E40A6A631DCDD89B61D9C4625305B46D7D94...)
app/handlers/user_handlers.py                     == functions/app/handlers/user_handlers.py                     (74A65FBBC6024D2C4B0A28BAD535E5A0C6BF64C...)
app/localization/messages.py                      == functions/app/localization/messages.py                      (A1CFC197FAA6B99A856E1068B1CD1C55EE6482B...)
```
All mirrored files exhibit **100% SHA-256 parity**.

---

## 6. Safety & Boundary Audit Compliance

1. **Production Firestore:** 100% Read-Only during this phase. Zero production records created, modified, or deleted.
2. **Operations:** No real payouts, orders, balance edits, or broadcasts executed.
3. **Git Hygiene:** No commits created, no branch pushed, no Render deployment triggered.
4. **Environment:** No Render environment variables, webhooks, or production secrets altered.
5. **Phase Scope:** Preserved strictly to Phase 1. Phases 2, 3, and 4 have not been started.

---

## 7. Unresolved Risks & Next Phase Dependencies

1. **Historical Orders Missing BDT Reward Amounts:** For legacy orders in Firestore where neither `reward_amount_bdt` nor `reward_amount_minor` was recorded upon creation, the fallback evaluates to `0.00 BDT`. In Phase 2 or a data backfill script, historical orders can be backfilled based on the historical reward formula if required.
2. **Remaining 6 Mock Modules:** Modules 5 (Payment Methods), 6 (Financial Ledger), 7 (Refunds & Disputes), 8 (Broadcast), 9 (Reports & Analytics), and 11 (Audit Trail, formerly Module 12) still render placeholder tables and require live Firestore service integration in Phases 2–4. *(Note: Module 11 Admin Roles & RBAC was permanently REMOVED FROM PROJECT SCOPE per user decision; Audit Trail is renumbered as Module 11).*

---

**Phase 1 implementation and verification is complete.** Awaiting your explicit review and instruction before proceeding.
