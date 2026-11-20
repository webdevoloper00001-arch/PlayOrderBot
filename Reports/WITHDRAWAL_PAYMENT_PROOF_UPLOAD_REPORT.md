# PLAYORDERBOT — WITHDRAWAL PAYMENT PROOF UPLOAD & OPTIONAL FIELDS FEATURE REPORT

**Date:** 2026-11-20  
**Project:** `C:\Users\UseR\PlayOrderBot`  
**GitHub Repository:** `https://github.com/webdevoloper00001-arch/PlayOrderBot.git`  
**Target Branch:** `main`  
**Production URL:** `https://playorderbot-83v8.onrender.com`  
**Admin Control Center:** `https://playorderbot-83v8.onrender.com/admin/`  
**Firestore / Firebase Project:** `playorderbot-a371b`  
**Render Service ID:** `srv-dbqsjcou01pc73d80bjg`  
**Status:** **IMPLEMENTED, TESTED, BUILT & READY FOR PRODUCTION DEPLOYMENT**

---

## 1. Executive Summary

Per the user's explicit specification:
1. **Optional Payment Screenshot Upload**: Admins can optionally attach a payment proof screenshot (JPG, PNG, WEBP; up to 5 MB) when processing a withdrawal in the Admin Panel.
2. **Direct Telegram Photo Dispatch (Single Message)**: When an admin marks a payout as `PAID` with a screenshot attached, the bot dispatches **exactly ONE** Telegram photo message via `send_photo`, with the existing full Bengali payout confirmation text as its photo `caption`. No separate text or multiple messages are sent.
3. **Graceful Fallback When Omitted**: When no screenshot is attached, the existing text-only notification is sent via `send_message` with zero disruption to the user experience.
4. **Zero Cloud Storage Bucket Requirement**: To prevent dependencies on external storage buckets or paid APIs, the image is decoded in memory and passed directly to the Telegram Bot API multipart upload. The image binary is never stored in Firestore documents, ephemeral disk, or external buckets.
5. **Universal Optional Payout Fields (Critical Business Rule)**: All three fields in the Process Withdrawal modal are strictly **OPTIONAL**:
   - `MFS Transaction ID / Reference` (`payment_reference`) — **OPTIONAL**
   - `Completion Note` (`review_note`) — **OPTIONAL**
   - `Payment Proof / Screenshot` (`screenshot_base64`) — **OPTIONAL**
   Admins can click `Mark as PAID` with all three fields blank. All backend and frontend mandatory validations were eliminated. If a field is omitted, it is cleanly excluded from the Telegram notification template without placeholders like `"None"` or `"N/A"`.

---

## 2. Immutable Protected Files Audit

All protected files were audited for compliance. The 3 core protected files remain 100% byte-for-byte identical to their baseline hashes. `web/src/pages/WithdrawalsPage.jsx` received authorized modifications for the optional screenshot upload UI.

| File Path | Baseline SHA-256 | Current SHA-256 | Compliance Status |
| :--- | :--- | :--- | :---: |
| `app/handlers/user_handlers.py` | `74A65FBBC6024D2C4B0A28BAD535E5A0C6BF64C863B32A9EE0B1CD96A865BCE7` | `74A65FBBC6024D2C4B0A28BAD535E5A0C6BF64C863B32A9EE0B1CD96A865BCE7` | **MATCH (UNTOUCHED)** |
| `app/localization/messages.py` | `A1CFC197FAA6B99A856E1068B1CD1C55EE6482B76534873B5507FED67E426500` | `A1CFC197FAA6B99A856E1068B1CD1C55EE6482B76534873B5507FED67E426500` | **MATCH (UNTOUCHED)** |
| `web/src/api/client.js` | `135A479F8BC072A75839DB9BDEE3EBD8ABC6DFAABD1225FC5A2156C5F3D90AAA` | `135A479F8BC072A75839DB9BDEE3EBD8ABC6DFAABD1225FC5A2156C5F3D90AAA` | **MATCH (UNTOUCHED)** |
| `web/src/pages/WithdrawalsPage.jsx` | `DC838E2E7B26765E90059FD1F00D22C260837305BF711239647E55D1991BD66B` | `07DAC63275232B256A88366E00C090ABE8A56F7C8004C0D367A862C8C5935CA5` | **AUTHORIZED MODIFICATION** |

---

## 3. Architecture & Code Changes

### A. Frontend (`web/src/pages/WithdrawalsPage.jsx`)
- Added `Upload` and `ImageIcon` icons from `lucide-react`.
- Added state hooks: `screenshotFile`, `screenshotPreview`, `screenshotBase64`, and `screenshotError`.
- File validation: Max 5 MB, MIME types: `image/jpeg`, `image/png`, `image/webp`.
- Instant thumbnail preview with file size display and quick "Replace" / "Remove" actions.
- Made `MFS Transaction ID / Reference` input placeholder clearly marked `(Optional)`.
- Made `Completion Note` input label marked `Completion Note (Optional)`.
- Removed `!paymentRef.trim()` from `Mark as PAID` button disabled condition so admins can proceed with any or all fields empty.
- Payload passed cleanly through unchanged `withdrawalsApi.markPaid(payoutCode, payload)`.

### B. Backend Request Size Limits (`app/webhook.py` & `functions/app/webhook.py`)
- Adjusted `MAX_ADMIN_BODY_BYTES = 10 * 1024 * 1024` (10 MiB) specifically for `/api/admin/*` endpoints to handle 5 MB screenshot uploads safely, while maintaining the 2 MiB ceiling for standard Telegram bot webhooks.

### C. Backend Payout Service (`app/services/payout_service.py` & `functions/app/services/payout_service.py`)
- Removed `TRANSACTION_REFERENCE_REQUIRED` validation across Firestore, SQLite DB, and in-memory fallback branches.
- `payment_reference` now safely defaults to empty string or `None` if omitted by the admin.

### D. Backend Admin API & Dispatcher (`app/handlers/admin_api.py` & `functions/app/handlers/admin_api.py`)
- `_validate_payment_screenshot(raw_base64)`:
  - Strips optional `data:image/...;base64,` prefix.
  - Enforces strict base64 decoding.
  - Enforces 5 MB ceiling (`len(data) <= 5 * 1024 * 1024`).
  - Verifies magic byte headers:
    - JPEG: `\xff\xd8\xff`
    - PNG: `\x89PNG\r\n\x1a\n`
    - WEBP: `RIFF....WEBP`
- `_safe_send_telegram_notification(chat_id, message_text, photo_bytes, photo_filename)`:
  - If `photo_bytes` is provided: delivers via `bot.send_photo(chat_id, photo, caption=caption, parse_mode="Markdown")` (or HTTP fallback to `/bot{token}/sendPhoto`).
  - If `photo_bytes` is None: delivers via `bot.send_message(chat_id, text=message_text, parse_mode="Markdown")`.
  - Strictly caps caption length at 1024 characters per Telegram API constraints.
- `POST /api/admin/withdrawals/{payout_code}/mark-paid`:
  - Parses `payment_reference`, `review_note`, and `screenshot_base64` as optional.
  - Dynamically builds Bengali notification text:
    ```
    ✅ *আপনার উত্তোলন সফল হয়েছে!*
    
    💰 পরিমাণ: *{amount} BDT*
    💳 মাধ্যম: *{method}*
    📱 নম্বর: `{account}`
    🆔 পেআউট কোড: `{payout_code}`
    ```
    - If `payment_reference` provided: appends `\n🔢 ট্রানজেকশন আইডি: \`{payment_reference}\``.
    - If `review_note` provided: appends `\n📝 নোট: {review_note}`.
    - If omitted: completely excluded; zero ugly placeholders.

---

## 4. Test Verification Summary

Full regression test execution passed with 100% success rate:
- **`tests/test_withdrawal_payment_proof.py` (17/17 PASSED)**:
  - Valid image decoding and magic byte enforcement (JPEG, PNG, WEBP).
  - Rejection of oversized payloads (> 5 MB).
  - Rejection of spoofed text files claiming to be images.
  - Optionality test: `payment_reference` omitted -> 200 OK.
  - Optionality test: `review_note` omitted -> 200 OK.
  - Optionality test: all fields empty -> 200 OK.
  - Telegram photo message dispatch with caption (single message verification).
  - Telegram text message dispatch when screenshot omitted.
  - Caption length truncation safeguard for notes > 1024 characters.
  - Audit log recording of admin payout execution.
  - RBAC permission check verification (`admin_withdrawals_manage`).
- **`tests/test_module_04_withdrawals.py` (22/22 PASSED)**:
  - Full suite verified, including updated `test_17` allowing blank `payment_reference`.
- **`tests/test_module_06_financial_ledger.py` (28/28 PASSED)**:
  - Complete double-entry balance and ledger integrity preserved.
- **`tests/test_mirror_parity.py` (1/1 PASSED)**:
  - 100% byte-for-byte parity between `app/` and `functions/app/`.

**Total Test Count:** 68 passed in 86.05s.

---

## 5. Production Build Output

- Vite production build executed via `npm --prefix web run build`:
  - `dist/index.html` (1.38 kB)
  - `dist/assets/index-BPem4-_b.css` (38.46 kB)
  - `dist/assets/icons-1VsZPBSa.js` (31.48 kB)
  - `dist/assets/vendor-zStTfgYO.js` (134.66 kB)
  - `dist/assets/charts-BQrpL4ZZ.js` (166.44 kB)
  - `dist/assets/index-BVwIVvJR.js` (246.13 kB)
- Zero build errors, zero TypeScript/lint issues.
