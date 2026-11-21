# PLAYORDERBOT — MODULE 10: BOT SETTINGS ARCHITECTURAL AUDIT REPORT

**Project:** `C:\Users\UseR\PlayOrderBot`  
**GitHub:** `https://github.com/webdevoloper00001-arch/PlayOrderBot.git`  
**Branch:** `main`  
**Current HEAD:** `1c13caa69b38254358d9c6c6c60387fbb23b69e7` (`1c13caa`)  
**Production URL:** `https://playorderbot-83v8.onrender.com`  
**Admin Panel:** `https://playorderbot-83v8.onrender.com/admin/`  
**Render Service ID:** `srv-dbqsjcou01pc73d80bjg`  
**Firestore Project:** `playorderbot-a371b`  
**Audit Timestamp:** `2026-11-21T12:10:00+06:00` (Asia/Dhaka)  
**Status:** **PHASE 1 COMPLETE — AUDIT VERIFIED**

---

## 1. PREFLIGHT VERIFICATION & SAFETY CONTROLS

### 1.1 Git State & Commit Ancestry
- **Current Branch:** `main` (clean working tree).
- **Active Commit:** `1c13caa69b38254358d9c6c6c60387fbb23b69e7` (`1c13caa`) — Module 09 finalized commit.
- **Remote Synchronization:** Up-to-date with `origin/main`.
- **Git Stash Safety:**
  - `stash@{0}: On main: WIP-Paisa-Removal-Architecture` (Preserved intact; untouched).
  - `stash@{1}: On main: uncommitted_wip_rates_and_menu_buttons` (Preserved intact; untouched).
  - No changes from either stash are staged or applied.

### 1.2 Protected Files Integrity Check
All four protected files match their canonical baseline SHA-256 hashes exactly:

| Protected File Path | Canonical SHA-256 Hash | Audit Status |
| :--- | :--- | :---: |
| `app/handlers/user_handlers.py` | `74A65FBBC6024D2C4B0A28BAD535E5A0C6BF64C863B32A9EE0B1CD96A865BCE7` | **MATCH (PASS)** |
| `app/localization/messages.py` | `A1CFC197FAA6B99A856E1068B1CD1C55EE6482B76534873B5507FED67E426500` | **MATCH (PASS)** |
| `web/src/pages/WithdrawalsPage.jsx` | `07DAC63275232B256A88366E00C090ABE8A56F7C8004C0D367A862C8C5935CA5` | **MATCH (PASS)** |
| `web/src/api/client.js` | `135A479F8BC072A75839DB9BDEE3EBD8ABC6DFAABD1225FC5A2156C5F3D90AAA` | **MATCH (PASS)** |

---

## 2. SETTINGS MODULE ARCHITECTURAL INVENTORY

### 2.1 Backend Architecture Components
1. **Root Configuration (`config.py`):**
   - Implements `AppConfig` frozen dataclass with default operational thresholds, currency constants, and security timeouts.
   - Exposes environment variable loading via `python-dotenv` with strict fallback handling.
2. **Settings Data Access Object (`app/database/daos/settings_dao.py`):**
   - Interfaces directly with Firestore collection `settings`.
   - Supports document reads (`get`, `get_value`), versioned writes (`set`), and mock storage fallback for offline unit testing.
   - Mirrored byte-for-byte at `functions/app/database/daos/settings_dao.py`.
3. **Settings Business Logic Service (`app/services/settings_service.py`):**
   - Authoritative schema definition via `SETTING_DEFINITIONS` dictionary.
   - Provides strict data type validation (`boolean`, `integer`, `float`, `string`), bounds validation (`min_value`, `max_value`), and read-only protections (`is_read_only`).
   - Supports atomic batch updates (`update_many`) where failure on any single setting prevents mutations to all others.
   - Seamlessly integrates with `AuditService` to log `SETTINGS_UPDATED` events under category `SYSTEM_AND_CONFIGURATION`.
   - Mirrored byte-for-byte at `functions/app/services/settings_service.py`.
4. **Admin API Handler (`app/handlers/admin_api.py`):**
   - `GET /api/admin/settings`: Retrieves all settings with typed values and schema metadata (requires `settings:read`).
   - `POST/PATCH/PUT /api/admin/settings`: Mutates one or more settings with reason logging (strictly restricted to `super_admin`).
   - `GET /api/admin/settings/{key}`: Reads individual setting document.
   - `POST/PATCH/PUT /api/admin/settings/{key}`: Mutates individual setting (Super Admin only).
   - `GET /api/admin/settings/history`: Retrieves chronological audit trail for configuration adjustments.
   - Mirrored byte-for-byte at `functions/app/handlers/admin_api.py`.

### 2.2 Frontend Architecture Components
1. **Settings API Client (`web/src/api/settings.js`):**
   - Wraps standard `apiClient` to dispatch typed queries to `/api/admin/settings` and `/api/admin/settings/history`.
2. **Settings Management UI (`web/src/pages/SettingsPage.jsx`):**
   - Organized tabs: "Live Bot Settings", "Settings Audit History", and "Administrator Password Security".
   - Category group rendering with cards, badges, and real-time validation.
   - Unsaved changes indicator and discard capabilities.
   - Confirmation modal for critical actions (e.g. enabling Maintenance Mode).
   - Mandatory audit reason prompt before saving modifications.

---

## 3. EXISTING SETTINGS REGISTRY & CLASSIFICATION

The authoritative registry (`SETTING_DEFINITIONS`) currently registers 19 settings across 5 core categories:

| Key | Display Name | Category | Data Type | Default | Runtime Behavior | Modifiable |
| :--- | :--- | :--- | :--- | :--- | :--- | :---: |
| `maintenance_mode` | Maintenance Mode | operations | boolean | `"false"` | `runtime_dynamic` | Super Admin |
| `enable_order_submission` | Order Submissions | features | boolean | `"true"` | `runtime_dynamic` | Super Admin |
| `enable_withdrawals` | Withdrawal Requests | features | boolean | `"true"` | `runtime_dynamic` | Super Admin |
| `min_payout_bdt_paisa` | Min Withdrawal (Paisa) | limits | integer | `"30000"` | `runtime_dynamic` | Super Admin |
| `max_payout_bdt_paisa` | Max Withdrawal (Paisa) | limits | integer | `"2500000"` | `runtime_dynamic` | Super Admin |
| `default_reward_bdt_paisa` | Default Reward (Paisa) | rates | integer | `"6000"` | `runtime_dynamic` | Super Admin |
| `profile_rate_gpc_bdt` | GPC Display Rate (BDT) | rates | integer | `"85"` | `runtime_dynamic` | Super Admin |
| `profile_rate_coupon_bdt` | Coupon Display Rate | rates | integer | `"75"` | `runtime_dynamic` | Super Admin |
| `rate_gpc_bdt` | GPC Operational Rate | rates | integer | `"85"` | `runtime_dynamic` | Super Admin |
| `rate_coupon_bdt` | Coupon Operational Rate | rates | integer | `"75"` | `runtime_dynamic` | Super Admin |
| `binance_usdt_bdt_rate` | Binance USDT/BDT Rate | rates | float | `"129"` | `runtime_dynamic` | Super Admin |
| `default_usd_bdt_rate` | Reference USD/BDT Rate | rates | float | `"60.0"` | `runtime_dynamic` | Super Admin |
| `commission_rate_percent` | Commission Rate (%) | rates | float | `"0"` | `runtime_dynamic` | Super Admin |
| `session_idle_timeout_seconds` | Session Timeout (s) | system | integer | `"604800"` | `restart_required` | Super Admin |
| `password_max_attempts` | Password Max Attempts | system | integer | `"5"` | `restart_required` | Super Admin |
| `password_lockout_seconds` | Lockout Duration (s) | system | integer | `"60"` | `restart_required` | Super Admin |
| `gpc_coupon_threshold_usd` | GPC/Coupon Threshold | system | float | `"0.20"` | `deployment_required` | Read-Only |
| `order_eligibility_days` | Eligibility Window | system | integer | `"60"` | `deployment_required` | Read-Only |
| `currency_code` | Base Currency | system | string | `"BDT"` | `deployment_required` | Read-Only |

---

## 4. GAP ANALYSIS FOR MODULE 10 REQUIREMENTS

To comprehensively cover all categories required in Phase 2:
1. **General Bot Settings:**
   - Add `bot_display_name` (default: `"PlayOrderBot"`).
   - Add `default_language` (default: `"bn"`, allowed: `["bn", "en"]`).
   - Add `timezone` (default: `"Asia/Dhaka"`, read-only system standard).
   - Add `enable_user_registration` (default: `"true"`).
2. **Order Settings:**
   - Add `auto_verification_enabled` (default: `"true"`).
   - Add `max_daily_orders_per_user` (default: `"20"`, range: 1–100).
   - Guarantee existing fixed rules (`gpc_coupon_threshold_usd = 0.20`, `order_eligibility_days = 60`) remain strictly read-only.
3. **Notification Settings:**
   - Add `enable_telegram_notifications` (default: `"true"`).
   - Add `notify_admin_on_order` (default: `"true"`).
   - Add `notify_admin_on_withdrawal` (default: `"true"`).
   - Add `broadcast_live_enabled` (default: `"false"`, strictly read-only).
4. **Security & Access Settings:**
   - Sensitive setting masking: Ensure no credentials, bot tokens, or webhook secrets can be injected or exposed via `/api/admin/settings`.
5. **Zero Deposit Verification:**
   - Absolutely NO deposit settings, tables, or routes exist or will be introduced.
