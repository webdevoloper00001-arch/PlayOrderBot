# PLAYORDERBOT — MODULE 11: AUDIT TRAIL IMPLEMENTATION PLAN

**Project:** `C:\Users\UseR\PlayOrderBot`  
**GitHub:** `https://github.com/webdevoloper00001-arch/PlayOrderBot.git`  
**Branch:** `main`  
**Latest Verified Commit:** `2e3d4611ec16943a106aeebf144b655e27e0936f` (`2e3d461`)  
**Target Module:** **Module 11 — Audit Trail (Final Admin Panel Module)**  
**Plan Date:** `2026-11-21T13:26:00+06:00` (Asia/Dhaka)  

---

## 1. OBJECTIVES & ARCHITECTURAL PRINCIPLES

1. **Establish Audit Trail as Final Module 11:**
   - Exclude former Module 11 (Admin Roles & RBAC) from navigation and active roadmap.
   - Establish Audit Trail as the 11th and final sequential module.
2. **Authorized Audit CSV Export:**
   - Implement `GET /api/admin/audit-logs/export` (or `?format=csv`) streaming compliant, PII-sanitized CSV records for authorized administrators.
   - Audit the export action itself as `AUDIT_LOGS_EXPORTED`.
3. **Failed Authentication Auditing:**
   - Record `ADMIN_LOGIN_FAILED` upon invalid password or credentials.
4. **Target / Entity ID Filtering Support:**
   - Ensure the API and UI support direct lookup and filtering by `target_id` / `entity_id` and `event_id`.
5. **Modern, Responsive Frontend Enhancements:**
   - Add "Export CSV" action button with automatic filename generation (`audit_trail_YYYYMMDD_HHMMSS.csv`).
   - Format timestamps for explicit Asia/Dhaka (+06:00) representation.
   - Remove "Admin Roles & RBAC" entry from `Sidebar.jsx` and `App.jsx`, leaving exactly 11 modules in the sidebar.
6. **Strict Security, Immutability & Testing:**
   - Retain 100% append-only invariants: no modification, deletion, or client-side spoofing.
   - Implement exhaustive unit test suite: `tests/test_module_11_audit_trail.py`.
   - Maintain 100% SHA-256 mirror parity with `functions/app/`.
   - Re-verify all 4 protected file hashes.

---

## 2. PHASED EXECUTION STEPS

### Step 1: Backend API Enhancement (`app/handlers/admin_api.py`)
- Support `GET /api/admin/audit-logs/export` (and `/api/admin/audit-logs?format=csv`).
  - Validates `audit:read` or `audit:export` permission.
  - Queries filtered logs via `aud_svc.list_logs()`.
  - Generates RFC 4180-compliant CSV stream with columns:
    `Event ID, Timestamp (UTC), Actor ID, Telegram ID, Role, Action, Category, Entity Type, Entity ID, Status, IP Address, Details`.
  - Records an audit event `AUDIT_LOGS_EXPORTED` in `AuditService`.
  - Returns `text/csv; charset=utf-8` with `Content-Disposition: attachment; filename="audit_logs_YYYYMMDD_HHMMSS.csv"`.
- Support `ADMIN_LOGIN_FAILED` logging in login handler when password verification fails.
- Support `target_id` / `event_id` search in `admin_api.py` query parser.

### Step 2: Frontend Audit Trail Enhancements (`web/src/pages/AuditTrailPage.jsx`, `web/src/components/layout/Sidebar.jsx`, `web/src/App.jsx`)
- In `web/src/pages/AuditTrailPage.jsx`:
  - Add Export CSV button in header calling `/api/admin/audit-logs/export` with active filter parameters.
  - Add `targetId` search field to filter card.
  - Add formatted Asia/Dhaka time representation helper (`Intl.DateTimeFormat` with `timeZone: 'Asia/Dhaka'`).
- In `web/src/components/layout/Sidebar.jsx`:
  - Remove `roles` (`Admin Roles & RBAC`) from `MODULES` array.
  - Ensure exactly 11 modules are present, ending with `audit-trail`.
- In `web/src/App.jsx`:
  - Remove `roles` route or fall back cleanly.

### Step 3: Mirror Synchronization (`functions/app/`)
- Run `python scripts/sync_functions_mirror.py` to synchronize all changes to `functions/app/`.
- Verify mirror parity with `tests/test_mirror_parity.py`.

### Step 4: Frontend Compilation (`web/`)
- Run `npm run build` in `web/` to produce updated production bundle in `web/dist/`.
- Verify clean compilation with zero warnings or errors.

### Step 5: Comprehensive Testing (`tests/test_module_11_audit_trail.py`)
- Author test suite covering:
  - Event creation, unique ID generation, UTC timestamps.
  - Server-side actor resolution (zero client spoofing).
  - Append-only immutability (rejects mutation/deletion).
  - Sensitive data PII sanitization (passwords, tokens, keys redacted).
  - Cross-module event coverage (Users, Orders, Withdrawals, Payment Methods, Ledger, Disputes, Broadcast, Reports, Settings, Auth).
  - API permissions (`401 Unauthorized`, `403 Forbidden`).
  - Filtering, pagination, detail retrieval, and CSV export.
  - Full regression run of all 12 suites (235+ tests).

### Step 6: Security Review & Deployment
- Author `Reports/MODULE_11_SECURITY_REVIEW.md`.
- Verify all 4 protected file hashes.
- Commit, push to `main`, deploy to Render, and verify live production endpoints.
- Author `Reports/MODULE_11_AUDIT_TRAIL_PRODUCTION_VERIFICATION.md` and `Reports/MODULE_11_FINAL_ACCEPTANCE.md`.

---

## 3. SCHEDULE OF DELIVERABLES

| Deliverable | Target Location |
| :--- | :--- |
| **Audit Report** | `Reports/MODULE_11_AUDIT_TRAIL_AUDIT.md` |
| **Implementation Plan** | `Reports/MODULE_11_IMPLEMENTATION_PLAN.md` |
| **Audit API Enhancements** | `app/handlers/admin_api.py` & `functions/app/handlers/admin_api.py` |
| **Frontend UI Enhancements** | `web/src/pages/AuditTrailPage.jsx`, `web/src/components/layout/Sidebar.jsx` |
| **Compiled Web Assets** | `web/dist/assets/` |
| **Unit Test Suite** | `tests/test_module_11_audit_trail.py` |
| **Security Review** | `Reports/MODULE_11_SECURITY_REVIEW.md` |
| **Production Verification** | `Reports/MODULE_11_AUDIT_TRAIL_PRODUCTION_VERIFICATION.md` |
| **Final Acceptance Report** | `Reports/MODULE_11_FINAL_ACCEPTANCE.md` |
