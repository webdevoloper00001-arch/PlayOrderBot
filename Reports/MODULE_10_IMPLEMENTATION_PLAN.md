# PLAYORDERBOT — MODULE 10: BOT SETTINGS IMPLEMENTATION PLAN

**Project:** `C:\Users\UseR\PlayOrderBot`  
**GitHub:** `https://github.com/webdevoloper00001-arch/PlayOrderBot.git`  
**Branch:** `main`  
**Base Commit:** `1c13caa69b38254358d9c6c6c60387fbb23b69e7` (`1c13caa`)  
**Production URL:** `https://playorderbot-83v8.onrender.com`  
**Target:** Module 10 — Bot Settings Full Audit, Implementation, Testing & Deployment  

---

## 1. OBJECTIVES & ARCHITECTURAL INVARIANTS

1. **Complete Module 10 Scope:** Implement production-grade Bot Settings covering General, Orders, Rates, Withdrawals, Notifications, and Security settings.
2. **Strict Invariants:**
   - **Zero Deposit Guarantee:** No deposit settings, endpoints, or collections.
   - **USD 0.20 GPC / Coupon Rule:** Strictly preserved and read-only.
   - **Two-Calendar-Month Eligibility Rule:** Strictly preserved and read-only.
   - **BDT / Paisa Architecture:** No currency migration in this module.
   - **Zero Real Telegram Dispatch:** `BROADCAST_LIVE_ENABLED=false` enforced.
   - **Protected Files:** All 4 protected files must maintain identical SHA-256 hashes.
   - **Stash Isolation:** `stash@{0}` and `stash@{1}` remain untouched.

---

## 2. DETAILED IMPLEMENTATION PHASES

### Phase 2: Bot Settings Functionality & Schema Expansion
- Update `app/services/settings_service.py`:
  - **General Category:**
    - `bot_display_name` (string, default: `"PlayOrderBot"`)
    - `default_language` (string, default: `"bn"`, allowed: `["bn", "en"]`)
    - `timezone` (string, default: `"Asia/Dhaka"`, read-only)
    - `enable_user_registration` (boolean, default: `"true"`)
  - **Orders Category:**
    - `auto_verification_enabled` (boolean, default: `"true"`)
    - `max_daily_orders_per_user` (integer, default: `"20"`, min: 1, max: 100)
  - **Notifications Category:**
    - `enable_telegram_notifications` (boolean, default: `"true"`)
    - `notify_admin_on_order` (boolean, default: `"true"`)
    - `notify_admin_on_withdrawal` (boolean, default: `"true"`)
    - `broadcast_live_enabled` (boolean, default: `"false"`, read-only)
  - **Allowed Values Validation:** Add `allowed_values` validation for enum-like string settings (e.g. `default_language`).
  - **Sensitive Settings Masking:** Add masking logic so sensitive keys or credentials are obfuscated (`"********"`).
- Mirror byte-for-byte to `functions/app/services/settings_service.py`.

### Phase 3: Settings Management UX
- Update `web/src/pages/SettingsPage.jsx`:
  - Enhance category cards to render the expanded categories (`general`, `operations`, `features`, `orders`, `limits`, `rates`, `notifications`, `system`).
  - Support dropdown selector for settings with `allowed_values` (e.g. language selection).
  - Preserve all existing tabs, confirmation modals, discard controls, and administrator password management.
- Recompile frontend via `npm run build` in `web/` to produce updated distribution assets in `web/dist/`.

### Phase 4: Backend & Security Integration
- Verify Admin API routes in `app/handlers/admin_api.py` and `functions/app/handlers/admin_api.py`:
  - Ensure `/api/admin/settings` lists all categories.
  - Enforce `super_admin` authorization on `POST/PATCH/PUT`.
  - Maintain audit logging for `SETTINGS_UPDATED` events under `SYSTEM_AND_CONFIGURATION`.

### Phase 5: Automated Testing
- Create `tests/test_module_10_bot_settings.py` covering:
  - Settings retrieval with metadata and typed values.
  - Single and batch updates with atomic rollback.
  - Validation against invalid data types, out-of-range numbers, and illegal language options.
  - Read-only protection for fixed business rules (`gpc_coupon_threshold_usd`, `order_eligibility_days`, `currency_code`, `timezone`, `broadcast_live_enabled`).
  - RBAC enforcement (Super Admin vs Ordinary Admin vs Auditor vs Unauthenticated).
  - Sensitive setting masking.
  - Audit log emission.
  - Zero financial side effects and zero deposit verification.
- Run complete 12-suite regression suite (213+ tests).

### Phase 6: Final Security Review & Verification
- Verify protected file hashes.
- Run `tests/test_mirror_parity.py`.
- Create `Reports/MODULE_10_SECURITY_REVIEW.md`.

### Phase 7: Git Commit, Push & Render Deployment
- Stage only approved Module 10 files.
- Commit: `feat(settings): complete Module 10 bot settings`.
- Push to `origin/main`.
- Auto-deploy to Render service `srv-dbqsjcou01pc73d80bjg`.

### Phase 8: Read-Only Production Verification
- Non-destructive HTTP checks against `https://playorderbot-83v8.onrender.com`:
  - `/health` -> 200 OK
  - `/admin/` -> 200 OK
  - Latest JS/CSS assets -> 200 OK
  - Unauthenticated `/api/admin/settings` -> 401 Unauthorized
- Create `Reports/MODULE_10_BOT_SETTINGS_PRODUCTION_VERIFICATION.md` and `Reports/MODULE_10_FINAL_ACCEPTANCE.md`.
