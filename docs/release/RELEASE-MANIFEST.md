# PlayOrderBot — Release Manifest: Admin Control Center (Phases 1–6)

**Release Identifier:** `v2.0.0-admin-control-center`  
**Base Commit:** `def18e73d7c3b9da7edf533dbdd6efaab85e7d60`  
**Target Repository:** `https://github.com/webdevoloper00001-arch/PlayOrderBot.git`  
**Target Branch:** `main`  
**Target Platform:** Render (Single Docker Web Service: Python 3.12 + Embedded Static Admin SPA)  
**Date:** 2026-11-15  

---

## 1. Executive Summary

This release packages and deploys the completed **Admin Control Center (Phases 1–6)** for PlayOrderBot alongside the verified user-facing bot core. It transforms administrative operations from legacy chat-based commands into an authenticated, responsive **Telegram Mini App (TMA)** and web dashboard embedded directly within the existing single Python Render service.

All 6 phases of the Admin Control Center have passed full implementation audits, static verification, frontend production builds, and end-to-end regression suites with **zero failures**.

---

## 2. Included Components & Capabilities

### Phase 1: Backend Routing & Ingress Foundation
- Single-port unified HTTP architecture (`app/webhook.py`).
- Reverse-proxy routing:
  - `/webhook`: Telegram Bot updates (authenticated by secret token).
  - `/health`: Service health check returning uptime and status.
  - `/admin`: Telegram Mini App Admin SPA entry point (`web/dist/index.html`).
  - `/admin/assets/*`: Static JS/CSS asset serving with immutable caching and traversal defenses.
  - `/api/admin/*`: REST API endpoints for administrative operations.
- Security Headers:
  - `Content-Security-Policy: default-src 'self'; script-src 'self' https://telegram.org; style-src 'self' 'unsafe-inline'; img-src 'self' data: https:; connect-src 'self'; frame-ancestors https://web.telegram.org https://*.telegram.org;`
  - `X-Content-Type-Options: nosniff`, `Referrer-Policy: strict-origin-when-cross-origin`.
- Path Traversal Defense: Blocks `..`, `%2e%2e`, null bytes, backslashes, and Windows drive letters.

### Phase 2: Telegram Mini App Cryptographic Authentication
- Production Telegram Mini App HMAC-SHA256 signature verification (`app/handlers/admin_api.py`).
- Adheres to Telegram WebApp specification:
  - Secret key: `HMAC_SHA256("WebAppData", bot_token)`.
  - Data check string: Alphabetically sorted, newline-separated `key=value` pairs (excluding `hash`).
  - Constant-time verification (`hmac.compare_digest`).
- Timestamp freshness enforcement (maximum 300 seconds window; clock-skew resilience).
- Strict non-admin rejection via `AppConfig.is_admin(telegram_id)`.
- Rejection of duplicate query parameters to prevent parameter pollution.

### Phase 3: Session Management & Replay Defense
- Canonical Nonce Registry (`NonceRegistry`):
  - Uses verified canonical Telegram HMAC hash (`verified.received_hash`) as the unique nonce identity.
  - Mathematically blocks replay attacks across equivalent URL encoding or reordered parameters.
  - In-memory registry with TTL expiration and automatic sweep.
- JWT Session Management (`AdminSessionManager`):
  - Issues signed HS256 JWT tokens upon successful Admin authentication.
  - 24-hour session lifetime with sliding refresh.
  - Explicit logout and revocation blacklist.
- Security Audit Logging: Structured audit events for auth attempts, logins, and API access.

### Phase 4: Telegram Bot Entry Point & Admin Guard
- Admin Command Handler (`bot.py`):
  - `/admin` command available to authorized administrators.
  - Non-admin attempts return a secure unauthorized notice or fall through cleanly.
- Telegram Mini App Launch Button (`app/handlers/keyboards.py`):
  - Keyboard with `InlineKeyboardButton(text="⚙️ Open Admin Control Center", web_app=WebAppInfo(url=admin_webapp_url))`.
  - Fallback to direct URL button if `web_app` is not supported.
- Configurable WebApp URL with strict HTTPS validation.

### Phase 5: React + Vite + Tailwind Frontend Foundation
- Complete modern SPA built in `web/`:
  - React 18, Vite, Tailwind CSS, Lucide icons, Chart.js.
  - Seamless Telegram WebApp integration: auto-detects Telegram theme params and viewport height.
  - API Client (`web/src/api/client.js`) handling token persistence, Bearer authentication, and auto-retry.
  - Responsive layout: Collapsible sidebar for desktop, bottom navigation / header for mobile.
  - Production build compiled into `web/dist/` with code-splitting (`vendor`, `charts`, `icons`, `index`).

### Phase 6: Core Management Modules
1. **Dashboard & Analytics:**
   - Real-time KPIs: Revenue, Order Volume, DAU (Daily Active Users), Pending Withdrawals.
   - 7-Day Revenue & Volume trends chart powered by Chart.js.
   - Asia/Dhaka timezone calendar bounds (`app/services/admin_dashboard_service.py`).
   - High-performance caching with 30-second TTL.
2. **Order Management:**
   - Paginated order list with search and filtering by status (`VERIFIED`, `PENDING`, `DISPUTED`, `EXPIRED`).
   - Order detail modal with full metadata and dispute notes.
3. **User Management:**
   - Paginated user list with search by Telegram ID, username, and name.
   - User profile modal with lifetime stats, referral earnings, and balance breakdown.
   - User ledger inspection showing transaction history.
4. **Withdrawal Management:**
   - Pending payout queue with payment method details (bKash, Nagad, Rocket).
   - Admin approval and rejection workflow with audit tracking and reason recording.

### User-Facing Bot Core
- Verified BDT currency migration and unified paisa calculation.
- Reference UI clone keyboards and direct withdrawal selection.
- Mandatory channel membership guard with auto-retry and cache.
- Full regression suite of 564 tests passing without regressions.

---

## 3. Excluded Files & Rationale

The following untracked files are intentionally excluded from this production release:

| Path | Rationale for Exclusion |
| :--- | :--- |
| `api/` | Obsolete serverless experiment; replaced by unified Render Docker runner (`app/webhook.py`). |
| `release/` | Historical release candidate artifact directory; replaced by formal `docs/release/` manifests. |
| `vercel.json` | Obsolete serverless routing config; Render Docker runner is the designated single deployment target. |
| `scripts/backup_firestore_spark.py` | Local database backup script; omitted from runtime container. |
| `scripts/restore_firestore_spark.py` | Local database restore script; omitted to avoid accidental execution in production. |
| `scripts/migrate_paisa_to_bdt.py` | One-time BDT migration rehearsal script; already executed and verified. |
| `scripts/rehearse_bdt_migration.py` | One-time migration rehearsal tool. |
| `scripts/reconcile_bdt_migration.py` | One-time reconciliation tool. |
| `scripts/bdt_utils.py` | Auxiliary script utility for local migration rehearsals. |
| `tests/emulator_export_test/` | Local Firestore emulator test export data; not required in production. |

---

## 4. Render Deployment Architecture & Environment Configuration

### Architecture
- **Runtime:** Docker (`Dockerfile` on Python 3.12-slim).
- **Service Type:** Web Service (`playorderbot`).
- **Entrypoint:** `python bot.py` (executes unified webhook server when `WEBHOOK_MODE=true`).
- **Static Assets:** Embedded in `/app/web/dist` inside the Docker image; served directly by Python `app/webhook.py`. Zero external static file bucket or CDN dependencies required.

### Required Environment Variables in Render Dashboard

| Variable | Type | Example / Value | Description |
| :--- | :---: | :---: | :--- |
| `WEBHOOK_MODE` | Plain | `true` | Enables HTTP webhook & API server mode. |
| `USE_FIRESTORE` | Plain | `true` | Enables Google Cloud Firestore database. |
| `FIREBASE_PROJECT_ID` | Plain | `playorderbot-a371b` | Target Firebase/GCP project ID. |
| `FIRESTORE_PREFER_ADC` | Plain | `true` | Prefers Application Default Credentials when available. |
| `WEBHOOK_LEASE_SECONDS` | Plain | `65` | Concurrency lease duration for webhook updates. |
| `GOOGLE_PLAY_AUTO_VERIFY` | Plain | `true` | Enables automated Google Play Order API verification. |
| `GOOGLE_PLAY_OWNED_PACKAGES` | Plain | `com.imagefiletoolkit.image_file_toolkit` | Owned package names. |
| `DEFAULT_LANGUAGE` | Plain | `bn` | Default UI language (`bn` or `en`). |
| `PORT` | Plain | `8080` | HTTP listen port (matches Docker `EXPOSE 8080`). |
| `TELEGRAM_BOT_TOKEN` | Secret | `***` | Telegram Bot API token. |
| `TELEGRAM_WEBHOOK_SECRET` | Secret | `***` | Secret token verified on incoming Telegram webhook calls. |
| `TELEGRAM_ADMIN_IDS` | Secret | `12345678,87654321` | Comma-separated list of authorized admin Telegram IDs. |
| `FIREBASE_SERVICE_ACCOUNT_JSON` | Secret | `{...}` | Complete Firebase service account JSON key. |
| `GOOGLE_SERVICE_ACCOUNT_JSON` | Secret | `{...}` | Google Play Developer service account JSON key. |
| `ADMIN_WEBAPP_URL` | Plain / Secret | `https://playorderbot.onrender.com/admin` | Public HTTPS URL for the Telegram Mini App button. |

---

## 5. Security & Verification Audit

- **Secret Leak Audit:** Passed. 0 credentials, secrets, or `.env` files found in candidate release files.
- **Gitignore Protection:** Verified. `.env` and `secrets/*` are strictly ignored by `.gitignore` and `.dockerignore`.
- **Unit & Integration Test Suite:** 564 passed, 0 failures, 2 skipped (100% pass rate).
- **Frontend Build:** `web/dist/` successfully built using Vite with minification and gzip readiness.
- **Cryptographic Guard:** HMAC-SHA256 signature verification with constant-time comparison.
- **Nonce Replay Guard:** Canonical hash-based single-use nonce registry active.
- **Path Traversal Guard:** Strict normalization and commonpath verification on all static file requests.

---

## 6. Rollback Plan

If an unexpected production issue occurs post-deployment:

1. **Render Instant Rollback (Recommended):**
   - Navigate to the Render Dashboard -> `playorderbot` -> **Events / Deploys**.
   - Click the previous successful deployment and select **Rollback to this deploy**.
   - Render will instantly re-activate the previous Docker container image (< 1 minute).

2. **Git Rollback:**
   - To revert via Git:
     ```bash
     git revert HEAD --no-edit
     git push origin main
     ```
   - Render will build and deploy the reverted commit automatically (if auto-deploy is enabled) or upon manual trigger.
