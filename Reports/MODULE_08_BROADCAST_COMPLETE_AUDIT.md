# PLAYORDERBOT — MODULE 08: BROADCAST COMPLETE AUDIT REPORT

**Project:** `C:\Users\UseR\PlayOrderBot`  
**GitHub Repository:** `https://github.com/webdevoloper00001-arch/PlayOrderBot.git`  
**Branch:** `main`  
**Render Service:** `srv-dbqsjcou01pc73d80bjg`  
**Production URL:** `https://playorderbot-83v8.onrender.com`  
**Date:** November 21, 2026  
**Auditor:** Principal Financial & Systems Reliability Engineer  
**Status:** **AUDIT COMPLETE — REMEDIATION IN PROGRESS**  

---

## 1. Executive Summary

Module 08 (Broadcast System) provides the mass announcement, audience targeting, and campaign lifecycle management engine for PlayOrderBot. An in-depth audit of the backend services (`app/services/broadcast_service.py`), persistence layer (`app/database/daos/broadcast_dao.py`), HTTP API handler (`app/handlers/admin_api.py`), and React frontend (`web/src/pages/BroadcastPage.jsx`) was conducted.

The audit revealed that while the core dry-run simulation framework is functional, several critical bugs, edge cases, and architectural gaps exist in live dispatch safety, concurrency handling, audience segmentation, retry idempotency, error categorization, and frontend status visibility.

---

## 2. Confirmed Backend Bugs & Architectural Gaps

| Bug ID | Component | Severity | Description & Failure Mode | Required Fix |
| :--- | :--- | :---: | :--- | :--- |
| **BUG-01** | `broadcast_service.py:450` | **CRITICAL** | **Silent Delivery Overcount:** If `bot_app` or `bot_app.bot` is `None` during live dispatch, the loop executes `else: sent += 1`. Campaigns are recorded as `COMPLETED` and sent without ever calling the Telegram API! | When live mode is active, attempt to acquire `get_webhook_application()`. If the bot instance is unavailable, fail the dispatch explicitly (`failed += 1`, error: `BOT_NOT_INITIALIZED`). Never record a message as sent without an API response. |
| **BUG-02** | `broadcast_service.py:454` | **HIGH** | **Missing Partial Failure Lifecycle:** When dispatch partially succeeds (e.g. 80 sent, 20 failed), status is marked `COMPLETED`, masking delivery failures from administrators. | Introduce `PARTIAL_FAILURE` status when `sent > 0 and failed > 0`. Update metrics and UI filters to support `PARTIAL_FAILURE`. |
| **BUG-03** | `broadcast_service.py:423` | **CRITICAL** | **Non-Idempotent Campaign Retry:** Retrying a partially failed campaign resends to the entire audience from scratch, blasting duplicate messages to users who already received it. | Store `delivered_recipients` on the campaign document. On dispatch or retry, filter audience: `[u for u in audience if u not in delivered_recipients]`. |
| **BUG-04** | `broadcast_service.py:387` | **HIGH** | **Concurrency Dispatch Race Condition:** Multiple concurrent POST requests to `/api/admin/broadcast/campaigns/{id}/dispatch` can pass the `curr_status` check simultaneously, executing duplicate parallel broadcasts. | Introduce thread-level mutual exclusion (`threading.Lock()`) and atomic database status check-and-set. |
| **BUG-05** | `broadcast_service.py:183` | **MEDIUM** | **Active Audience Fall-Through:** When `target == 'active'`, the loop does not assert `status == 'ACTIVE'`. Users with status `INACTIVE` or `PENDING` are incorrectly included. | If `target == 'active'`, explicitly require `status == 'ACTIVE'`. |
| **BUG-06** | `broadcast_service.py:444` | **HIGH** | **Unsafe Rate-Limit & Flood Control:** If Telegram returns `RetryAfter` (HTTP 429), the code sleeps only 0.1s, risking account suspension due to aggressive hammering. | Parse Telegram `RetryAfter` / `retry_after` seconds and apply dynamic backoff (`sleep(retry_after + 0.5)`). |
| **BUG-07** | `broadcast_service.py:428` | **MEDIUM** | **Event Loop Inefficiency:** Calling `asyncio.run()` in a tight loop per recipient is inefficient and crashes if executed from a thread with an active event loop. | Utilize `_run_coro` from `app.webhook` to dispatch on the persistent background loop. |
| **BUG-08** | `broadcast_service.py:273` | **MEDIUM** | **Unprocessed Scheduled Campaigns:** Campaigns can be saved with `SCHEDULED` status, but there is no background worker or poll trigger to dispatch them when `scheduled_at <= now`. | Implement `process_scheduled_campaigns()` to automatically transition due campaigns from `SCHEDULED` to `SENDING`. |

---

## 3. Confirmed Frontend Bugs & UI Limitations

| Bug ID | Component | Severity | Description & Failure Mode | Required Fix |
| :--- | :--- | :---: | :--- | :--- |
| **UI-01** | `BroadcastPage.jsx:696` | **HIGH** | **Hardcoded Dry-Run Warning:** The confirmation modal displays: *"This operation executes within institutional dry-run mode (live delivery safely disabled)"* even when live mode is active. | Fetch `is_live_enabled` from API and dynamically render warning banner (e.g. Amber warning for dry-run, Red critical banner for live delivery). |
| **UI-02** | `BroadcastPage.jsx:41` | **MEDIUM** | **Missing Partial Failure Filter & Badge:** `STATUS_FILTERS` and status badge mapping do not support `PARTIAL_FAILURE`. | Add `PARTIAL_FAILURE` tab and orange/amber badge styling. |
| **UI-03** | `BroadcastPage.jsx:640` | **LOW** | **Missing Error Details Inspection:** Administrators cannot click a campaign to inspect which specific users failed and why (`BLOCKED_BY_USER`, `CHAT_NOT_FOUND`). | Add a campaign details modal/drawer displaying the error breakdown and recipient counts. |

---

## 4. Audit Sign-Off

The confirmed bugs directly align with the requirements of Phase 2 (Admin Panel Functionality) and Phase 3 (Critical Delivery Safety). Remediation will be implemented in `app/services/broadcast_service.py`, `app/database/daos/broadcast_dao.py`, `app/handlers/admin_api.py`, and `web/src/pages/BroadcastPage.jsx`.
