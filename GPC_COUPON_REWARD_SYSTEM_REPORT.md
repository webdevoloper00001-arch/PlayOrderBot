# PlayOrderBot — GPC & Coupon Automatic Detection + Reward System Report

**Date:** 2026-11-10  
**Project:** `C:\Users\UseR\PlayOrderBot`  
**Current Baseline Commit:** `88a9f2d`  
**Status:** Verification Complete — All 157 Tests Passing (26 Dedicated GPC/Coupon Tests + 131 Regression Tests)  
**Deployment Policy:** Verification & Report ONLY — No Git Push or Render Deployment executed.

---

## 1. System Architecture & Overview

The GPC and Coupon Automatic Detection and Reward System is fully integrated into PlayOrderBot. When a user submits an order via **Submit Order**, the system authoritatively verifies the order using Google Play Developer API v3 (`orders.get`), extracts `List Price` and `Total`, automatically classifies the order as **GPC** or **Coupon**, rounds the List Price to the nearest 0.50 increment using exact Decimal floor arithmetic, calculates the BDT reward using configurable category rates, tracks balances in separate product categories, and provides administrative oversight with refund processing.

```
                              [ User submits Order ID ]
                                          │
                                          ▼
                      [ Google Play Developer API (orders.get) ]
                                          │
                         Extract (List Price, Total)
                                          │
                                          ▼
                  ┌───────────────────────────────────────────────┐
                  │ abs(List Price - Total) <= Threshold (0.05)?   │
                  └───────┬───────────────────────────────┬───────┘
                          │ YES                           │ NO
                          ▼                               ▼
                     Category: GPC                 Category: Coupon
                          │                               │
                          └───────────────┬───────────────┘
                                          │
                                          ▼
                         [ List Price Rounding to 0.50 ]
                         floor((list_price * 2) + 0.5) / 2
                                          │
                                          ▼
                         [ Category Reward Calculation ]
                   GPC: 85 BDT / unit  |  Coupon: 75 BDT / unit
                                          │
                                          ▼
                       [ Atomic Database Transaction ]
             - Store Order with detected Category, Rates & Prices
             - Credit User Ledger (ORDER_CREDIT in Paisa)
             - Increment User Available Balance (GPC or Coupon)
```

---

## 2. Detection Logic & Configurable Threshold

### 2.1 Detection Formula
Orders are classified based on the difference between `List Price` and `Total`:
- **GPC (Google Play Card / Standard Purchase):** `abs(list_price - total_price) <= threshold`
- **Coupon (Promotional / Discounted Purchase):** `abs(list_price - total_price) > threshold`

### 2.2 Configurable Threshold Specification
> [!IMPORTANT]
> **Owner Confirmation Required:**
> The detection threshold is initialized to a default of **`0.05 USD`** (`Decimal("0.05")`), stored dynamically in the `settings` table under key `gpc_coupon_threshold_usd`. This threshold is runtime-configurable without service restarts via `SettingsService.set("gpc_coupon_threshold_usd", "<value>")`. The owner must review and confirm whether `0.05 USD` or a different variance threshold should be applied in live production.

### 2.3 Safe Failure Handling
If Google Play order details lack price information or return `None`:
- The order is **not** erroneously auto-credited.
- The order is cleanly routed to `PENDING_REVIEW` (`submission_status = 'PENDING_REVIEW'`, `verification_status = 'NOT_CHECKED'`, `financial_status = 'NOT_ELIGIBLE'`).
- A clear note is recorded (`"Google Play order missing price details; queued for manual classification"`).
- The system handles this without exceptions or process crashes.

---

## 3. List Price Rounding & Mathematical Proof

All reward calculations are strictly based on the **List Price** (never the Total). The rounding formula uses high-precision Python `Decimal` arithmetic with `ROUND_FLOOR`:

$$\text{rounded\_amount} = \frac{\lfloor (\text{list\_price} \times 2) + 0.5 \rfloor}{2}$$

### Verification of All Documented Examples

| Input List Price | Formula Intermediate: $(\text{LP} \times 2) + 0.5$ | Floored $(\text{ROUND\_FLOOR})$ | Divided by 2 | Final Rounded Amount | Verification Status |
| :---: | :---: | :---: | :---: | :---: | :---: |
| `0.99` | $1.98 + 0.5 = 2.48$ | `2` | $2 / 2$ | **`1.00`** | PASS |
| `1.00` | $2.00 + 0.5 = 2.50$ | `2` | $2 / 2$ | **`1.00`** | PASS |
| `1.24` | $2.48 + 0.5 = 2.98$ | `2` | $2 / 2$ | **`1.00`** | PASS |
| `1.25` | $2.50 + 0.5 = 3.00$ | `3` | $3 / 2$ | **`1.50`** | PASS |
| `1.49` | $2.98 + 0.5 = 3.48$ | `3` | $3 / 2$ | **`1.50`** | PASS |
| `1.50` | $3.00 + 0.5 = 3.50$ | `3` | $3 / 2$ | **`1.50`** | PASS |
| `1.74` | $3.48 + 0.5 = 3.98$ | `3` | $3 / 2$ | **`1.50`** | PASS |
| `1.75` | $3.50 + 0.5 = 4.00$ | `4` | $4 / 2$ | **`2.00`** | PASS |
| `1.99` | $3.98 + 0.5 = 4.48$ | `4` | $4 / 2$ | **`2.00`** | PASS |
| `2.00` | $4.00 + 0.5 = 4.50$ | `4` | $4 / 2$ | **`2.00`** | PASS |
| `2.49` | $4.98 + 0.5 = 5.48$ | `5` | $5 / 2$ | **`2.50`** | PASS |
| `2.50` | $5.00 + 0.5 = 5.50$ | `5` | $5 / 2$ | **`2.50`** | PASS |
| `2.99` | $5.98 + 0.5 = 6.48$ | `6` | $6 / 2$ | **`3.00`** | PASS |
| `3.00` | $6.00 + 0.5 = 6.50$ | `6` | $6 / 2$ | **`3.00`** | PASS |

---

## 4. Category Reward Calculation

### 4.1 Configurable Category Rates
Rates are dynamically managed in `settings` with safe defaults:
- **GPC Rate:** `85.0 BDT` per unit (settings keys `rate_gpc_bdt` / `profile_rate_gpc_bdt`)
- **Coupon Rate:** `75.0 BDT` per unit (settings keys `rate_coupon_bdt` / `profile_rate_coupon_bdt`)

### 4.2 Reward Formula
$$\text{final\_bdt\_reward} = \text{rounded\_amount} \times \text{category\_rate}$$

- **Example GPC:** List Price `1.99 USD` -> Rounded `2.00` -> $2.00 \times 85.0 = \mathbf{170.00\text{ BDT}}$ (17,000 paisa).
- **Example Coupon:** List Price `2.49 USD`, Total `0.99 USD` -> Rounded `2.50` -> $2.50 \times 75.0 = \mathbf{187.50\text{ BDT}}$ (18,750 paisa).
- **Strict Compliance:** Rewards for Coupon orders are computed against the `2.49` List Price (`187.50 BDT`), **never** against the discounted Total `0.99` (`75.00 BDT`).

---

## 5. Balance Tracking & Refund Handling

### 5.1 Balance Separation
User product balances maintain four isolated parameters:
1. `available_gpc`
2. `available_coupon`
3. `refunded_gpc`
4. `refunded_coupon`

### 5.2 Atomic Refund Processing
`OrderService.process_order_refund(order_code, admin_telegram_id, reason)` handles reversals:
1. Validates order status; ensures idempotency (already refunded orders reject duplicate processing).
2. Sets `submission_status = 'REFUNDED'` and `financial_status = 'REVERSED'`.
3. Appends an immutable `REVERSAL` entry to `ledger_entries` with `-abs(reward_amount_minor)`, debiting the ledger.
4. Product units automatically deduct from `available_gpc`/`available_coupon` and add to `refunded_gpc`/`refunded_coupon` in the order's specific category.

### 5.3 My Profile Screen Presentation
- Profile displays detected balances without any `$` currency symbols:
  ```
  ✅ Available:
  - GPC: 2.00
  - Coupon: 2.50
  - Total: 357.50 BDT
  
  ↩️ Refunded (deducted after a refund):
  - GPC: 0.00
  - Coupon: 0.00
  ```
- Total calculation:
  $$\text{total\_available\_bdt} = (\text{available\_gpc} \times \text{gpc\_rate}) + (\text{available\_coupon} \times \text{coupon\_rate})$$
- Preferred Binance payment method displays `129 BDT per 1 USDT`.

---

## 6. Admin Panel Oversight

The Admin Order Review queue (`admin_review_orders`) has been upgraded to display all required operational fields:
- **Order Code & User Handle:** `• ORD-XXXXXXXX | User: @username`
- **Authoritative Google Play Order ID:** `🆔 Order ID: GPA.XXXX-XXXX-XXXX-XXXXX`
- **Detected Category:** `🏷️ Category: GPC` or `🏷️ Category: Coupon`
- **Prices:** `💵 List Price: 1.99 | Total: 1.99`
- **Rounded Amount:** `🎯 Rounded Amount: 2.00`
- **Category Rate:** `⚙️ Category Rate: 85.00 BDT`
- **Final Reward:** `💰 Final BDT Reward: 170.00 BDT`
- **Verification Status:** `🛡️ Verification Status: GOOGLE_API_CONFIRMED` / `MANUAL_REVIEW`

### Admin Actions Supported
- `[✅ Approve {code}]` — Approves order and credits user ledger.
- `[❌ Reject {code}]` — Rejects order without reward.
- `[↩️ Refund {code}]` — Transitions order to `REFUNDED` / `REVERSED`, issues negative ledger reversal, and updates refunded balances.

---

## 7. Automated Test Results (24 Scenarios + Regression)

All 24 required scenarios plus admin panel review & refund tests are implemented in `tests/test_gpc_coupon_system.py`.

```
======================================================================
TEST SUITE SUMMARY: GPC & Coupon System
======================================================================
test_01_gpc_detection_when_list_price_equals_total ................... PASS
test_02_gpc_detection_within_threshold ............................... PASS
test_03_coupon_detection_difference_exceeds_threshold ................ PASS
test_04_border_case_exact_threshold .................................. PASS
test_05_configurable_threshold_behavior .............................. PASS
test_06_rounding_0_99_to_1_00 ........................................ PASS
test_07_rounding_1_00_to_1_00 ........................................ PASS
test_08_rounding_1_24_to_1_00 ........................................ PASS
test_09_rounding_1_25_to_1_50 ........................................ PASS
test_10_rounding_1_49_to_1_50 ........................................ PASS
test_11_rounding_1_50_to_1_50 ........................................ PASS
test_12_rounding_1_74_to_1_50 ........................................ PASS
test_13_rounding_1_75_to_2_00 ........................................ PASS
test_14_rounding_2_49_to_2_50_and_all_examples ....................... PASS
test_15_gpc_reward_calculation_at_85_bdt_rate ........................ PASS
test_16_coupon_reward_calculation_at_75_bdt_rate ..................... PASS
test_17_dynamic_rate_configuration_updates ........................... PASS
test_18_reward_calculated_on_list_price_not_total .................... PASS
test_19_separate_gpc_and_coupon_balance_tracking ..................... PASS
test_20_profile_display_formatting_without_dollar_symbol ............. PASS
test_21_total_bdt_balance_calculation ................................ PASS
test_22_refund_deduction_from_gpc_balance ............................ PASS
test_23_refund_deduction_from_coupon_balance ......................... PASS
test_24_missing_price_handling_safe_failure .......................... PASS
test_25_admin_review_orders_screen_display ........................... PASS
test_26_admin_refund_action .......................................... PASS
----------------------------------------------------------------------
Ran 26 tests in 2.806s - OK (100% Passing)

FULL REGRESSION TEST SUITE:
Ran 157 tests across 14 test modules in 13.886s - OK (100% Passing)
```

---

## 8. Summary of Codebase Changes

| File | Nature of Changes |
| :--- | :--- |
| `app/services/gpc_coupon_service.py` | New service implementing detection, rounding, reward math, and price extraction. |
| `app/services/google_play_service.py` | Added `list_price` and `total_price` to `VerificationResult` and extraction in `verify_order_by_id`. |
| `app/services/order_service.py` | Added GPC/Coupon detection & rounding integration in `submit_order_by_id` and implemented `process_order_refund`. |
| `app/services/user_service.py` | Updated `get_user_product_balances` to aggregate Decimal/float product units from orders. |
| `app/database/schema.sql` | Added `list_price`, `total_price`, `rounded_amount`, `category_rate` columns to `orders`. |
| `app/database/connection.py` | Added safe idempotent `ALTER TABLE` migrations and seeded default settings for threshold and rates. |
| `app/handlers/user_handlers.py` | Profile formatting without `$` symbol, accurate Total BDT calculation, and real reward minor in submission confirmation. |
| `app/handlers/admin_handlers.py` | Upgraded `admin_review_orders` display with order details and wired refund callback action. |
| `app/handlers/common.py` | Routed `adm_ref_ord:` callbacks to `admin_order_decision`. |
| `bot.py` | Injected `GpcCouponService` into `OrderService` and `bot_data`. |
| `tests/test_gpc_coupon_system.py` | Comprehensive test suite covering all 24 required scenarios + admin review/refunds. |

