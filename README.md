# PlayOrderBot — Production Manual & Technical Documentation

**Version:** 1.0  
**Framework:** Python 3.10+, `python-telegram-bot` 22.8, SQLite3  
**Languages:** বাংলা (Bangla) & English  

---

## 1. Overview

PlayOrderBot is a high-reliability, bilingual Telegram bot designed for Google Play order submission, administrative review, immutable seller accounting, and manual bKash/Nagad payout management.

### Key Features
* **Full Bilingual Interface:** Dynamic toggle between বাংলা 🇧🇩 and English 🇺🇸 across all 16 user and 20 admin screens.
* **Append-Only Financial Ledger:** Balances are computed from immutable ledger transactions (`ledger_entries`) using integer minor units (paisa). No mutable balance columns.
* **Safe Duplicate Detection:** Automated normalization of Google Play Order IDs (`GPA.xxxx-xxxx-xxxx-xxxxx`) and cross-user duplicate rejection.
* **Separation of Statuses:** Distinct tracking for `submission_status`, `verification_status`, and `financial_status`.
* **Zero Credential Exposure:** Strict protection of secrets in `.env`, `secrets/`, and safe error logs.

---

## 2. Bot Menus & Buttons

### User Menu (16 Buttons)
1. **📤 Submit Order / অর্ডার জমা দিন** — 4-step conversation to submit target app package, Google Play Order ID, product details, and authorization declaration.
2. **📋 My Orders / আমার অর্ডার** — View real-time status of all submitted orders (`PENDING_REVIEW`, `APPROVED`, `REJECTED`, etc.).
3. **💰 My Balance / আমার ব্যালান্স** — Real-time ledger summary of Available, Reserved, and Lifetime Credited amounts.
4. **💸 Withdraw / টাকা উত্তোলন** — Request payout to bKash or Nagad with automated balance reservation to prevent double-spending.
5. **💳 Payment History / পেমেন্ট ইতিহাস** — List of completed disbursements with external transaction references (TrxID).
6. **📜 Transaction History / লেনদেনের ইতিহাস** — Chronological ledger audit of all credits, reservations, and releases.
7. **👤 My Profile / আমার প্রোফাইল** — View Telegram ID, joined date, account status (`ACTIVE`, `SUSPENDED`, `TRUSTED`), and configured wallet.
8. **🏷️ Rewards & Rates / রিওয়ার্ড ও রেট** — View current reward per order, minimum payout amount, and indicative exchange rate.
9. **🌐 Language / ভাষা** — Switch between Bengali and English with instant persistent update.
10. **❓ Help & FAQ / সাহায্য ও FAQ** — Detailed operational guidance and frequently asked questions.
11. **📜 Terms & Rules / নিয়মাবলি ও শর্ত** — Anti-fraud declarations, privacy guidelines, and submission terms.
12. **📞 Contact Support / সাপোর্ট** — Official helpdesk and admin contact channels.
13. **📱 Payment Method / পেমেন্ট মাধ্যম** — Save or update primary bKash/Nagad wallet number.
14. **🔔 Notification Settings / নোটিফিকেশন সেটিংস** — Toggle user alerts for review decisions and payouts.
15. **📑 Withdrawal History / উত্তোলন ইতিহাস** — Filter and view all payout requests and their lifecycle stages.
16. **🎁 Refer & Earn / রেফার ও ইনকাম** — Unique deep-link generation (`/start ref_<id>`) and referral tracking.

### Admin Dashboard (20 Buttons — Restricted to Numeric Telegram IDs)
1. **📊 Dashboard** — System overview metrics: total users, pending queues, platform volumes.
2. **⏳ Pending Queue** — Combined operational queue of pending submissions and payouts.
3. **🔎 Review Orders** — Interactive inspection queue with one-click Approve or Reject actions.
4. **💸 Manage Payouts** — Review withdrawal requests and mark as Paid with external TrxID, or Reject with balance release.
5. **👥 Manage Users** — Search and browse registered users.
6. **🚫 Block / Unblock** — Toggle user status between `ACTIVE` and `SUSPENDED`.
7. **🛡️ Verify User** — Promote trusted sellers.
8. **📊 Seller Statistics** — Per-seller volume, approval ratios, and performance metrics.
9. **⚙️ Rates & Rewards** — Configure base rewards per order and currency exchange rates.
10. **💰 Manage Commissions** — Configure withdrawal or platform processing fees.
11. **🛠️ Bot Settings** — Inspect and configure operational thresholds.
12. **🚧 Maintenance Mode** — One-click toggle to pause public submissions during maintenance while keeping admin access active.
13. **📈 Reports** — Financial performance reports and volume aggregations.
14. **📥 Export Reports** — Generate and receive on-demand CSV exports directly in Telegram.
15. **📜 Audit Logs** — Immutable record of all administrative actions, decisions, and timestamps.
16. **🩺 System Health** — Live database size, WAL status, runtime memory, and uptime diagnostics.
17. **📢 Announcements** — Publish markdown notices to users.
18. **📨 Admin Broadcast** — Broadcast messages to all registered users with confirmation prompt.
19. **🎫 Support Tickets** — Manage open user inquiries and reply directly.
20. **⚖️ Manage Disputes** — Re-examine rejected orders contested by sellers.

---

## 3. Configuration & Environment Variables

Copy `.env.example` to `.env`:

```env
# Required: Telegram Bot Token from @BotFather
TELEGRAM_BOT_TOKEN=123456789:ABCdefGhIJKlmNoPQRsTUVwxyZ_example

# Authorized numeric Telegram User IDs for Admin privileges (comma-separated)
TELEGRAM_ADMIN_IDS=12345678,87654321

# Default UI language: 'bn' or 'en'
DEFAULT_LANGUAGE=bn

# Reward in minor units (paisa): 6000 paisa = 60.00 BDT
DEFAULT_REWARD_BDT_PAISA=6000

# Minimum payout in minor units: 30000 paisa = 300.00 BDT
MIN_PAYOUT_BDT_PAISA=30000

# Informational exchange rate
DEFAULT_USD_BDT_RATE=60.0

# Maintenance Mode toggle
MAINTENANCE_MODE=false
```

---

## 4. Local Execution & Testing

### Run Automated Tests
```powershell
.\.venv\Scripts\python.exe -m unittest discover tests
```

### Start the Bot Locally
```powershell
.\.venv\Scripts\python.exe bot.py
```

### Take a Live Database Backup
```powershell
.\.venv\Scripts\python.exe scripts\database_backup.py
```

---

## 5. Deployment Guide

Because PlayOrderBot uses long polling (`run_polling`), it requires a **persistent background worker process** (not a short-lived serverless function).

### Option A: Free / Low-Cost Cloud Deployment (Render Background Worker)
1. Push this repository to GitHub (ensure `.env`, `secrets/`, and `data/` are ignored).
2. On [Render](https://render.com), create a new **Background Worker** connected to your repository.
3. Configure settings:
   * **Runtime:** Python 3
   * **Build Command:** `pip install -r requirements.txt`
   * **Start Command:** `python bot.py`
4. Add Environment Variables in the Render dashboard:
   * `TELEGRAM_BOT_TOKEN`: Your actual bot token
   * `TELEGRAM_ADMIN_IDS`: Your numeric Telegram ID
5. Attach a persistent disk mounted at `/app/data` to ensure the SQLite database survives restarts.

### Option B: Railway or Fly.io
Deploy using the included `Dockerfile` and `Procfile`.
* For Fly.io: Run `fly launch` and attach a 1GB volume mounted at `/app/data`.
* For Railway: Connect repo, set as worker, and add a persistent volume to `/app/data`.

### Option C: Ubuntu / Linux VPS (Systemd Service)
1. Clone repository to `/opt/playorderbot`.
2. Create Python virtual environment and install dependencies:
   ```bash
   python3 -m venv .venv
   ./.venv/bin/pip install -r requirements.txt
   ```
3. Create systemd service `/etc/systemd/system/playorderbot.service`:
   ```ini
   [Unit]
   Description=PlayOrderBot Service
   After=network.target

   [Service]
   Type=simple
   User=www-data
   WorkingDirectory=/opt/playorderbot
   ExecStart=/opt/playorderbot/.venv/bin/python bot.py
   Restart=always
   RestartSec=5
   EnvironmentFile=/opt/playorderbot/.env

   [Install]
   WantedBy=multi-user.target
   ```
4. Start and enable service:
   ```bash
   sudo systemctl daemon-reload
   sudo systemctl enable --now playorderbot
   ```

---

## 6. Security & Financial Guarantees
* **No False Verification:** Google Play Developer API limitations are strictly observed. Orders without app-level purchase tokens cannot be verified via API; they are labeled as `MANUAL_REVIEW`.
* **Zero Credential Leaks:** Secrets in `.env` and `secrets/` are never exposed in logs, outputs, or error traces.
* **Double Spend Protection:** Withdrawal requests immediately reserve funds in the immutable ledger.

