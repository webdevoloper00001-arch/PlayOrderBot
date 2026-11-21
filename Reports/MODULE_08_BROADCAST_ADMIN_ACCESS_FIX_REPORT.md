# Module 08: Broadcast Admin Authorization & Role Resolution Fix Report

**Project:** PlayOrderBot  
**Repository:** `C:\Users\UseR\PlayOrderBot`  
**Git Branch:** `main`  
**Commit:** `8625361` (`fix(broadcast): resolve contradictory admin authorization and role resolution`)  
**Parent Commit:** `c117f2b`  
**Render Service ID:** `srv-dbqsjcou01pc73d80bjg`  
**Production URL:** `https://playorderbot-83v8.onrender.com`  
**Admin URL:** `https://playorderbot-83v8.onrender.com/admin/`  
**Date:** 2026-11-21  

---

## 1. Executive Summary

An urgent production authorization bug was reported where an authenticated administrator holding the `"Super Admin"` role badge in the Admin Panel header was greeted with:
> *"Restricted Access: You have view-only access to broadcast campaign history. Only Super Administrators can compose, schedule, and dispatch announcements."*

The message composer, target audience selectors, schedule controls, test message buttons, and campaign dispatch/retry actions were disabled or hidden.

A comprehensive root-cause analysis was conducted across both the frontend React single-page application and the backend Python aiohttp/webhook API layer. The exact root causes were identified, corrected, covered with new automated regression tests, mirrored with 100% byte-for-byte SHA-256 parity, built into production frontend assets, committed, and pushed to `origin/main`.

---

## 2. Root Cause Analysis

Four distinct but compounding factors caused this contradictory authorization state:

### Factor 1: Frontend String-Case and Delimiter Mismatch
- In `Header.jsx`, the user role was normalized before rendering:
  ```javascript
  const r = String(user.role || '').toLowerCase().replace(/[\s-]/g, '_');
  if (r === 'super_admin' || r === 'superadmin' || r === 'owner') return 'Super Admin';
  ```
  Consequently, a role string containing `"Super Admin"` with spaces matched and rendered the `"Super Admin"` badge.
- In `BroadcastPage.jsx` (lines 99–101), the authorization check was implemented as:
  ```javascript
  const isSuperAdmin = useMemo(() => {
    return (currentUser?.role || '').toLowerCase() === 'super_admin';
  }, [currentUser]);
  ```
  `('Super Admin').toLowerCase()` evaluated to `"super admin"` (with a space). The strict equality check `"super admin" === "super_admin"` evaluated to **`false`**.

### Factor 2: Static Memoization Desynchronization
- In `BroadcastPage.jsx`:
  ```javascript
  const currentUser = useMemo(() => getCachedUser(), []);
  ```
  With an empty dependency array `[]`, `currentUser` was captured only once on the initial mount. When session authentication completed or refreshed asynchronously via `useTelegramAuth()`, `BroadcastPage` remained locked to the initial (potentially `null` or un-hydrated) user state.
- In `App.jsx`, `BroadcastPage` was mounted without receiving the hydrated `adminUser` prop:
  ```javascript
  case 'broadcast':
    return <BroadcastPage />;
  ```

### Factor 3: Ignored Authoritative Backend Ingress Capability Flag
- The backend endpoint `GET /api/admin/broadcast/campaigns` already computed and returned an authoritative server-side permission flag:
  ```python
  can_dispatch = is_super_admin(auth_user_id, user_data=getattr(session, "user_data", None), admin_ids=admin_ids)
  return _safe_json_dumps({ ..., "can_dispatch": can_dispatch })
  ```
- `BroadcastPage.jsx` ignored `res.can_dispatch`, relying exclusively on fragile client-side string comparisons.

### Factor 4: Backend Role Normalization Discrepancy
- In `app/handlers/admin_api.py`, `login`, `web-login`, `setup-password`, and `tma` authentication handlers called `resolve_admin_role_display(...)`, which returns a human-facing Title Case string (`"Super Admin"`).
- The raw display string was assigned directly to `user_data["role"]` instead of maintaining canonical snake_case (`"super_admin"`) for the machine-readable `role` field alongside human-readable `role_display`.

---

## 3. Implementation Details

### A. Backend Normalization (`app/handlers/admin_api.py` & `functions/app/handlers/admin_api.py`)
1. **Session Ingress (`GET /api/admin/auth/session`):**
   - Automatically computes `user_is_super = is_super_admin(...)`.
   - Normalizes `u_data["role"]` to canonical snake_case (`"super_admin"`, `"support_agent"`, `"auditor"`).
   - Sets `u_data["role_display"] = "Super Admin"` (or appropriate display title).
   - Injects `u_data["is_super_admin"] = user_is_super` boolean.
2. **Authentication Endpoints (`login`, `web-login`, `setup-password`, `tma`):**
   - Authoritatively derives `canonical_role = "super_admin" if user_is_super else "support_agent"`.
   - Populates `user_data["role"] = canonical_role`, `user_data["role_display"] = user_role_display`, and `user_data["is_super_admin"] = user_is_super`.
3. **Broadcast Campaigns Endpoint (`GET /api/admin/broadcast/campaigns`):**
   - Authoritative `can_dispatch: is_super_admin(...)` retained and verified.

### B. Frontend Robustness (`web/src/pages/BroadcastPage.jsx` & `web/src/App.jsx`)
1. **Prop Ingestion (`App.jsx`):**
   - Updated `App.jsx` to pass the live, authenticated `adminUser` state:
     ```javascript
     case 'broadcast':
       return <BroadcastPage adminUser={adminUser} />;
     ```
2. **Server-Derived Capability State (`BroadcastPage.jsx`):**
   - Added `const [serverCanDispatch, setServerCanDispatch] = useState(false);`.
   - In `fetchCampaigns()`, when `res.can_dispatch !== undefined`, updates `setServerCanDispatch(Boolean(res.can_dispatch))`.
3. **Multi-Layered `isSuperAdmin` Evaluation:**
   ```javascript
   const isSuperAdmin = useMemo(() => {
     if (serverCanDispatch === true) return true; // Authoritative backend contract
     const user = propAdminUser || getCachedUser();
     if (!user) return false;
     if (user.is_super_admin === true) return true;
     const r = String(user.role || '').toLowerCase().replace(/[\s-]/g, '_');
     const rd = String(user.role_display || '').toLowerCase().replace(/[\s-]/g, '_');
     return ['super_admin', 'superadmin', 'owner'].includes(r) || ['super_admin', 'superadmin', 'owner'].includes(rd);
   }, [propAdminUser, serverCanDispatch]);
   ```
4. **Interactive Controls Unlocked:**
   - Warning banner `{!isSuperAdmin && ...}` is suppressed for Super Admins.
   - Message textarea, parse mode selector, target audience options, and scheduling controls (`disabled={!isSuperAdmin}`) are fully enabled.
   - Composer action buttons (Save as Draft, Send Test to Self, Dispatch/Schedule Broadcast) and campaign table actions (Dispatch, Retry, Cancel) render and operate seamlessly.

---

## 4. Verification and Testing Evidence

### A. Automated Unit Tests (`tests/test_module_08_broadcast.py`)
Two new comprehensive regression tests were added:
- **Test 35 (`test_35_session_role_normalization_and_super_admin_resolution`):**
  Verifies that sessions initialized with arbitrary display roles (`"Super Admin"`) correctly normalize to `role: "super_admin"`, `role_display: "Super Admin"`, and `is_super_admin: True`.
- **Test 36 (`test_36_campaigns_list_returns_can_dispatch_flag`):**
  Verifies that `GET /api/admin/broadcast/campaigns` returns `can_dispatch=True` for Super Admins and `can_dispatch=False` for Support Agents.

**Full Test Suite Execution:**
```powershell
.\.venv\Scripts\python.exe -m unittest tests/test_module_08_broadcast.py tests/test_phase2_dispute_broadcast.py tests/test_phase_4_5_broadcast_system.py tests/test_mirror_parity.py tests/test_module_11_audit_trail.py
```
**Output:**
```
Ran 65 tests in 15.044s
OK
```

### B. Mirror Parity Verification
```powershell
.\.venv\Scripts\python.exe scripts/sync_functions_mirror.py --sync
```
**Output:**
```
[*] Synchronizing C:\Users\UseR\PlayOrderBot\app -> C:\Users\UseR\PlayOrderBot\functions\app ...
  + UPDATED mismatched file: handlers/admin_api.py (086cc8c851a0)
[+] Sync complete: 1 file(s) updated, 0 file(s) deleted.
[*] Verifying parity between C:\Users\UseR\PlayOrderBot\app and C:\Users\UseR\PlayOrderBot\functions\app ...
[OK] 100% SHA-256 byte-for-byte mirror parity verified (49 files in app/ + config.py).
```

### C. Frontend Production Build
```
vite v6.4.6 building for production...
✓ 1625 modules transformed.
dist/index.html                   1.38 kB │ gzip:  0.69 kB
dist/assets/index-CJ2fLAXZ.css   40.64 kB │ gzip:  7.25 kB
dist/assets/icons-Dyjgl0ok.js    31.54 kB │ gzip:  7.71 kB
dist/assets/vendor-eRB6qf5N.js  134.66 kB │ gzip: 43.22 kB
dist/assets/charts-Co8hSgdC.js  166.44 kB │ gzip: 58.44 kB
dist/assets/index-B4T-rF3d.js   272.32 kB │ gzip: 59.42 kB
✓ built in 29.67s
```

### D. Protected Files Verification (Unchanged & Preserved)
| File | Status | Expected SHA-256 Hash |
| :--- | :---: | :--- |
| `app/handlers/user_handlers.py` | Verified Match | `74A65FBBC6024D2C4B0A28BAD535E5A0C6BF64C863B32A9EE0B1CD96A865BCE7` |
| `app/localization/messages.py` | Verified Match | `A1CFC197FAA6B99A856E1068B1CD1C55EE6482B76534873B5507FED67E426500` |
| `web/src/pages/WithdrawalsPage.jsx` | Verified Match | `07DAC63275232B256A88366E00C090ABE8A56F7C8004C0D367A862C8C5935CA5` |
| `web/src/api/client.js` | Verified Match | `135A479F8BC072A75839DB9BDEE3EBD8ABC6DFAABD1225FC5A2156C5F3D90AAA` |

### E. Git Stash Preservation
Both stashes remain intact:
- `stash@{0}`: `On main: WIP-Paisa-Removal-Architecture`
- `stash@{1}`: `On main: uncommitted_wip_rates_and_menu_buttons`

---

## 5. Summary of Files Changed

| File | Change Description |
| :--- | :--- |
| `app/handlers/admin_api.py` | Normalized session role, added `is_super_admin` flag to session & auth payloads. |
| `functions/app/handlers/admin_api.py` | Mirror sync of `admin_api.py`. |
| `tests/test_module_08_broadcast.py` | Added regression tests 35 & 36. |
| `web/src/App.jsx` | Passed live `adminUser` prop to `<BroadcastPage />`. |
| `web/src/pages/BroadcastPage.jsx` | Ingested `adminUser`, subscribed to `can_dispatch`, robustified role comparison. |
| `web/dist/index.html` | Updated asset reference to `index-B4T-rF3d.js`. |
| `web/dist/assets/index-B4T-rF3d.js` | Compiled bundle with authorization fix. |
| `web/dist/assets/index-Ueud9i9v.js` | Removed obsolete bundle. |

---

## 6. Safety Protocol Assurance

- **Zero Live Broadcasts:** During testing and verification, all executions strictly respected dry-run safety modes.
- **RBAC Strictness Maintained:** Non-super roles (`support_agent`, `auditor`) continue to be strictly forbidden from creating, updating, or dispatching campaigns (returning HTTP 403 on backend write attempts and displaying the view-only banner on the frontend).
