"""
User feature handlers for all 16 user buttons and interactive workflows.
Includes Order Submission, Balance Inquiries, Withdrawals, Profiles, and Settings.
"""

from decimal import Decimal
import logging
import re
from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.ext import (
    ContextTypes,
    ConversationHandler,
)
from app.database.connection import Database
from app.localization.messages import get_message
from app.handlers.keyboards import (
    get_main_menu_keyboard,
    get_back_to_menu_keyboard,
    get_history_keyboard,
    get_history_back_keyboard,
    get_help_rules_keyboard,
    get_help_rules_back_keyboard,
)
from app.services.user_service import UserService
from app.services.order_service import OrderService
from app.services.ledger_service import LedgerService
from app.services.payout_service import PayoutService
from app.services.settings_service import SettingsService

logger = logging.getLogger("PlayOrderBot.Handlers.User")

# Conversation States for Order Submission
ORDER_PACKAGE, ORDER_SKU, ORDER_TOKEN, ORDER_ID, ORDER_DESC, ORDER_CONFIRM = range(1, 7)

# Conversation States for Withdrawal Request
WITHDRAW_METHOD, WITHDRAW_WALLET, WITHDRAW_AMOUNT, WITHDRAW_CONFIRM = range(10, 14)

# State for Payment Method Configuration
WALLET_METHOD, WALLET_INPUT = range(20, 22)


def get_user_lang(update: Update, context: ContextTypes.DEFAULT_TYPE) -> str:
    user = update.effective_user
    if user and "user_service" in context.bot_data:
        us: UserService = context.bot_data["user_service"]
        u = us.get_user_by_telegram_id(user.id)
        if u and u.get("language"):
            return str(u["language"])
    if context.user_data and "lang" in context.user_data:
        return str(context.user_data["lang"])
    return "bn"


# ==============================================================================
# Read-Only Screens (Profile, Balance, History, Rates, Support)
# ==============================================================================

async def show_profile(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    user = update.effective_user
    lang = get_user_lang(update, context)
    us: UserService = context.bot_data["user_service"]
    ss: Optional[SettingsService] = context.bot_data.get("settings_service")

    user_id_val = user.id if (user and isinstance(getattr(user, "id", None), int)) else 0
    username_val = user.username if (user and isinstance(getattr(user, "username", None), str)) else None
    first_name_val = user.first_name if (user and isinstance(getattr(user, "first_name", None), str)) else None

    profile = us.get_or_create_user(
        user_id_val,
        username_val,
        first_name_val,
    )
    user_id = profile["id"]

    # 1. User Information (Actual Telegram account details)
    fn = getattr(user, "full_name", None) if user else None
    if isinstance(fn, str) and fn.strip():
        user_full_name = fn.strip()
    elif user and isinstance(getattr(user, "first_name", None), str) and user.first_name.strip():
        last = user.last_name if isinstance(getattr(user, "last_name", None), str) else ""
        user_full_name = f"{user.first_name} {last}".strip()
    else:
        user_full_name = profile.get("first_name") or "User"

    telegram_id = profile["telegram_id"]

    raw_uname = getattr(user, "username", None) if user else profile.get("username")
    username = raw_uname if (isinstance(raw_uname, str) and raw_uname.strip()) else profile.get("username")
    if username and isinstance(username, str) and username.strip():
        clean_uname = username.strip().lstrip("@")
        username_display = f"`@{clean_uname}`"
    else:
        username_display = "None" if lang == "en" else "সেট নেই (None)"

    # 2. Configurable Display Rates
    gpc_rate = ss.get_int("profile_rate_gpc_bdt", 85) if ss else 85
    coupon_rate = ss.get_int("profile_rate_coupon_bdt", 75) if ss else 75
    binance_rate = ss.get_int("binance_usdt_bdt_rate", 129) if ss else 129

    # 3. Available and Refunded Product Balances
    product_balances = us.get_user_product_balances(user_id)
    available_gpc_val = product_balances.get("available_gpc", 0)
    available_coupon_val = product_balances.get("available_coupon", 0)
    refunded_gpc_val = product_balances.get("refunded_gpc", 0)
    refunded_coupon_val = product_balances.get("refunded_coupon", 0)

    total_calc = (float(available_gpc_val) * gpc_rate) + (float(available_coupon_val) * coupon_rate)
    if isinstance(available_gpc_val, int) and isinstance(available_coupon_val, int) and float(total_calc).is_integer():
        total_available_bdt_val = int(total_calc)
    else:
        total_available_bdt_val = total_calc

    def _fmt_amount(val):
        if isinstance(val, int):
            return f"{val}"
        elif isinstance(val, (float, Decimal)):
            return f"{float(val):.2f}"
        return str(val)

    available_gpc = _fmt_amount(available_gpc_val)
    available_coupon = _fmt_amount(available_coupon_val)
    total_available_bdt = _fmt_amount(total_available_bdt_val)
    refunded_gpc = _fmt_amount(refunded_gpc_val)
    refunded_coupon = _fmt_amount(refunded_coupon_val)

    # 4. Actual Saved Binance Payment Details
    binance_uid = profile.get("binance_uid")
    if not binance_uid and profile.get("default_payment_method") == "Binance":
        binance_uid = profile.get("default_wallet_number")
    binance_username = profile.get("binance_username")

    not_added_text = "Not Added" if lang == "en" else "যুক্ত করা হয়নি (Not Added)"
    binance_uid_display = f"`{binance_uid}`" if binance_uid else not_added_text
    binance_username_display = f"`{binance_username}`" if binance_username else not_added_text

    text = get_message(
        "profile_card",
        lang,
        user_full_name=user_full_name,
        telegram_id=telegram_id,
        username_display=username_display,
        gpc_rate=gpc_rate,
        coupon_rate=coupon_rate,
        binance_rate=binance_rate,
        available_gpc=available_gpc,
        available_coupon=available_coupon,
        total_available_bdt=total_available_bdt,
        refunded_gpc=refunded_gpc,
        refunded_coupon=refunded_coupon,
        binance_uid_display=binance_uid_display,
        binance_username_display=binance_username_display,
    )
    reply_markup = get_back_to_menu_keyboard(lang)
    if query:
        await query.edit_message_text(text, reply_markup=reply_markup, parse_mode="Markdown")
    elif update.effective_message:
        await update.effective_message.reply_text(text, reply_markup=reply_markup, parse_mode="Markdown")


async def show_balance(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    user = update.effective_user
    lang = get_user_lang(update, context)
    us: UserService = context.bot_data["user_service"]
    ls: LedgerService = context.bot_data["ledger_service"]
    ss: SettingsService = context.bot_data["settings_service"]

    profile = us.get_or_create_user(user.id, user.username, user.first_name)
    bal = ls.get_user_balance(profile["id"])
    min_payout_bdt = ss.get_int("min_payout_bdt_paisa", 30000) / 100.0

    text = get_message(
        "balance_card",
        lang,
        available_bdt=f"{bal['available_paisa'] / 100.0:.2f}",
        reserved_bdt=f"{bal['reserved_paisa'] / 100.0:.2f}",
        lifetime_credited_bdt=f"{bal['lifetime_credited_paisa'] / 100.0:.2f}",
        lifetime_paid_bdt=f"{bal['lifetime_paid_paisa'] / 100.0:.2f}",
        min_payout_bdt=f"{min_payout_bdt:.2f}",
    )
    reply_markup = InlineKeyboardMarkup([
        [
            InlineKeyboardButton(get_message("btn_withdraw", lang), callback_data="menu:withdraw"),
            InlineKeyboardButton(get_message("btn_transaction_history", lang), callback_data="menu:transaction_history"),
        ],
        [
            InlineKeyboardButton(get_message("btn_main_menu", lang), callback_data="menu:main"),
        ],
    ])
    if query:
        await query.edit_message_text(text, reply_markup=reply_markup, parse_mode="Markdown")
    elif update.effective_message:
        await update.effective_message.reply_text(text, reply_markup=reply_markup, parse_mode="Markdown")


async def show_my_orders(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    user = update.effective_user
    lang = get_user_lang(update, context)
    us: UserService = context.bot_data["user_service"]
    os_: OrderService = context.bot_data["order_service"]

    profile = us.get_or_create_user(user.id, user.username, user.first_name)
    orders = os_.list_user_orders(profile["id"], limit=8)

    if not orders:
        msg = f"📋 **{get_message('btn_my_orders', lang)}**\n\n{get_message('empty_list', lang)}"
    else:
        status_icons = {
            "PENDING_REVIEW": "⏳",
            "APPROVED": "✅",
            "REJECTED": "❌",
            "NEEDS_INFORMATION": "⚠️",
            "DUPLICATE": "⛔",
        }
        lines = [f"📋 **{get_message('btn_my_orders', lang)} ({len(orders)})**\n"]
        for o in orders:
            icon = status_icons.get(o["submission_status"], "•")
            lines.append(
                f"{icon} `{o['order_code']}` | **{o['submission_status']}**\n"
                f"   📦 {o['application_package']} | ID: `{o['order_id_normalized'] or 'N/A'}`\n"
                f"   🗓️ {str(o['created_at'])[:10]}\n"
            )
        msg = "\n".join(lines)

    reply_markup = get_back_to_menu_keyboard(lang)
    if query:
        await query.edit_message_text(msg, reply_markup=reply_markup, parse_mode="Markdown")
    elif update.effective_message:
        await update.effective_message.reply_text(msg, reply_markup=reply_markup, parse_mode="Markdown")


async def show_transaction_history(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    user = update.effective_user
    lang = get_user_lang(update, context)
    us: UserService = context.bot_data["user_service"]
    ls: LedgerService = context.bot_data["ledger_service"]

    profile = us.get_or_create_user(user.id, user.username, user.first_name)
    txs = ls.list_user_transactions(profile["id"], limit=8)

    if not txs:
        msg = f"📜 **{get_message('btn_transaction_history', lang)}**\n\n{get_message('empty_list', lang)}"
    else:
        lines = [f"📜 **{get_message('btn_transaction_history', lang)}**\n"]
        for t in txs:
            amt = t["amount_minor"] / 100.0
            sign = "+" if amt > 0 else ""
            lines.append(
                f"• `{t['entry_code']}` | **{sign}{amt:.2f} BDT**\n"
                f"  Type: `{t['entry_type']}` | 🗓️ {str(t['created_at'])[:16]}\n"
            )
        msg = "\n".join(lines)

    reply_markup = get_history_back_keyboard(lang)
    if query:
        await query.edit_message_text(msg, reply_markup=reply_markup, parse_mode="Markdown")
    elif update.effective_message:
        await update.effective_message.reply_text(msg, reply_markup=reply_markup, parse_mode="Markdown")


async def show_payment_history(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    user = update.effective_user
    lang = get_user_lang(update, context)
    us: UserService = context.bot_data["user_service"]
    ps: PayoutService = context.bot_data["payout_service"]

    profile = us.get_or_create_user(user.id, user.username, user.first_name)
    all_payouts = ps.list_user_payouts(profile["id"], limit=10)
    paid = [p for p in all_payouts if p["status"] == "PAID"]

    if not paid:
        msg = f"💳 **{get_message('btn_payment_history', lang)}**\n\n{get_message('empty_list', lang)}"
    else:
        lines = [f"💳 **{get_message('btn_payment_history', lang)} ({len(paid)})**\n"]
        for p in paid:
            amt = p["amount_minor"] / 100.0
            lines.append(
                f"✅ `{p['payout_code']}` | **{amt:.2f} BDT** ({p['payment_method']})\n"
                f"   TrxID: `{p['payment_reference']}`\n"
                f"   🗓️ {str(p['updated_at'])[:10]}\n"
            )
        msg = "\n".join(lines)

    reply_markup = get_history_back_keyboard(lang)
    if query:
        await query.edit_message_text(msg, reply_markup=reply_markup, parse_mode="Markdown")
    elif update.effective_message:
        await update.effective_message.reply_text(msg, reply_markup=reply_markup, parse_mode="Markdown")


async def show_withdrawal_history(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    user = update.effective_user
    lang = get_user_lang(update, context)
    us: UserService = context.bot_data["user_service"]
    ps: PayoutService = context.bot_data["payout_service"]

    profile = us.get_or_create_user(user.id, user.username, user.first_name)
    payouts = ps.list_user_payouts(profile["id"], limit=10)

    if not payouts:
        msg = f"📑 **{get_message('btn_withdrawal_history', lang)}**\n\n{get_message('empty_list', lang)}"
    else:
        status_icons = {
            "REQUESTED": "⏳",
            "UNDER_REVIEW": "🔎",
            "PAID": "✅",
            "REJECTED": "❌",
            "CANCELLED": "🚫",
        }
        lines = [f"📑 **{get_message('btn_withdrawal_history', lang)}**\n"]
        for p in payouts:
            icon = status_icons.get(p["status"], "•")
            amt = p["amount_minor"] / 100.0
            lines.append(
                f"{icon} `{p['payout_code']}` | **{amt:.2f} BDT** ({p['status']})\n"
                f"   Method: {p['payment_method']} | Wallet: `{p['recipient_wallet']}`\n"
                f"   Date: {str(p['created_at'])[:10]}\n"
            )
        msg = "\n".join(lines)

    reply_markup = get_back_to_menu_keyboard(lang)
    if query:
        await query.edit_message_text(msg, reply_markup=reply_markup, parse_mode="Markdown")
    elif update.effective_message:
        await update.effective_message.reply_text(msg, reply_markup=reply_markup, parse_mode="Markdown")


async def show_rewards_rates(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    lang = get_user_lang(update, context)
    ss: SettingsService = context.bot_data["settings_service"]

    reward_bdt = ss.get_int("default_reward_bdt_paisa", 6000) / 100.0
    min_payout_bdt = ss.get_int("min_payout_bdt_paisa", 30000) / 100.0
    usd_rate = ss.get_float("default_usd_bdt_rate", 60.0)
    comm = ss.get("commission_rate_percent", "0")

    text = get_message(
        "rewards_rates_card",
        lang,
        reward_bdt=f"{reward_bdt:.2f}",
        min_payout_bdt=f"{min_payout_bdt:.2f}",
        usd_rate=f"{usd_rate:.1f}",
        commission=comm,
    )
    reply_markup = get_back_to_menu_keyboard(lang)
    if query:
        await query.edit_message_text(text, reply_markup=reply_markup, parse_mode="Markdown")
    elif update.effective_message:
        await update.effective_message.reply_text(text, reply_markup=reply_markup, parse_mode="Markdown")


async def show_refer_earn(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    user = update.effective_user
    lang = get_user_lang(update, context)
    us: UserService = context.bot_data["user_service"]

    bot_username = context.bot.username or "PlayOrderBot"
    ref_link = f"https://t.me/{bot_username}?start=ref_{user.id}"
    ref_count = us.count_referrals(user.id)

    text = get_message(
        "refer_earn_card",
        lang,
        referral_link=ref_link,
        referrals_count=ref_count,
    )
    reply_markup = get_back_to_menu_keyboard(lang)
    if query:
        await query.edit_message_text(text, reply_markup=reply_markup, parse_mode="Markdown")
    elif update.effective_message:
        await update.effective_message.reply_text(text, reply_markup=reply_markup, parse_mode="Markdown")


async def toggle_notifications_handler(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    user = update.effective_user
    lang = get_user_lang(update, context)
    us: UserService = context.bot_data["user_service"]

    new_state = us.toggle_notifications(user.id)
    status_str = "সক্রিয় (Active ✅)" if new_state else "নিষ্ক্রিয় (Disabled ❌)"

    text = get_message("notification_settings_card", lang, status=status_str)
    reply_markup = InlineKeyboardMarkup([
        [
            InlineKeyboardButton("🔄 " + ("বন্ধ করুন" if new_state else "চালু করুন"), callback_data="action:toggle_notif"),
        ],
        [
            InlineKeyboardButton(get_message("btn_main_menu", lang), callback_data="menu:main"),
        ],
    ])
    if query:
        await query.edit_message_text(text, reply_markup=reply_markup, parse_mode="Markdown")


async def show_history_menu(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Displays the History Submenu (Payment History, Transaction History, Back to Main Menu)."""
    query = update.callback_query
    lang = get_user_lang(update, context)
    text = get_message("history_menu_text", lang)
    reply_markup = get_history_keyboard(lang)
    if query:
        await query.edit_message_text(text, reply_markup=reply_markup, parse_mode="Markdown")
    elif update.effective_message:
        await update.effective_message.reply_text(text, reply_markup=reply_markup, parse_mode="Markdown")


async def show_help_rules_menu(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Displays the Help & Rules Submenu (Help & FAQ, Terms & Rules, Back to Main Menu)."""
    query = update.callback_query
    lang = get_user_lang(update, context)
    text = get_message("help_rules_menu_text", lang)
    reply_markup = get_help_rules_keyboard(lang)
    if query:
        await query.edit_message_text(text, reply_markup=reply_markup, parse_mode="Markdown")
    elif update.effective_message:
        await update.effective_message.reply_text(text, reply_markup=reply_markup, parse_mode="Markdown")


async def show_contact_admin(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Direct communication with admin (@PlayOrderSupport), zero ticket system."""
    await show_contact_support(update, context)


async def show_help_faq(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    lang = get_user_lang(update, context)
    text = get_message("help_faq_text", lang)
    reply_markup = get_help_rules_back_keyboard(lang)
    if query:
        await query.edit_message_text(text, reply_markup=reply_markup, parse_mode="Markdown")
    elif update.effective_message:
        await update.effective_message.reply_text(text, reply_markup=reply_markup, parse_mode="Markdown")


async def show_terms_rules(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    lang = get_user_lang(update, context)
    text = get_message("terms_rules_text", lang)
    reply_markup = get_help_rules_back_keyboard(lang)
    if query:
        await query.edit_message_text(text, reply_markup=reply_markup, parse_mode="Markdown")
    elif update.effective_message:
        await update.effective_message.reply_text(text, reply_markup=reply_markup, parse_mode="Markdown")


async def show_contact_support(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    lang = get_user_lang(update, context)
    text = get_message("support_text", lang)
    reply_markup = get_back_to_menu_keyboard(lang)
    if query:
        await query.edit_message_text(text, reply_markup=reply_markup, parse_mode="Markdown")
    elif update.effective_message:
        await update.effective_message.reply_text(text, reply_markup=reply_markup, parse_mode="Markdown")


async def show_payment_method(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    user = update.effective_user
    lang = get_user_lang(update, context)
    us: UserService = context.bot_data["user_service"]

    profile = us.get_or_create_user(user.id, user.username, user.first_name)
    method = profile.get("default_payment_method") or "N/A"
    wallet = profile.get("default_wallet_number") or ("নির্ধারণ করা নেই" if lang == "bn" else "Not set")

    text = get_message(
        "payment_method_card",
        lang,
        method=method,
        wallet_number=wallet,
    )
    reply_markup = InlineKeyboardMarkup([
        [
            InlineKeyboardButton("bKash 📱", callback_data="w_method:bKash"),
            InlineKeyboardButton("Nagad 📱", callback_data="w_method:Nagad"),
        ],
        [
            InlineKeyboardButton(get_message("btn_main_menu", lang), callback_data="menu:main"),
        ],
    ])
    if query:
        await query.edit_message_text(text, reply_markup=reply_markup, parse_mode="Markdown")
    elif update.effective_message:
        await update.effective_message.reply_text(text, reply_markup=reply_markup, parse_mode="Markdown")


async def show_withdraw_methods(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Displays the dedicated informational screen for supported withdrawal methods (bKash, Nagad, Binance UID, USDT BEP20)."""
    query = update.callback_query
    lang = get_user_lang(update, context)
    text = get_message("withdraw_methods_info", lang)
    reply_markup = get_back_to_menu_keyboard(lang)
    if query:
        await query.edit_message_text(text, reply_markup=reply_markup, parse_mode="Markdown")
    elif update.effective_message:
        await update.effective_message.reply_text(text, reply_markup=reply_markup, parse_mode="Markdown")


# ==============================================================================
# Order Submission Conversation Flow (4 Steps)
# ==============================================================================

async def start_order_submission(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    query = update.callback_query
    lang = get_user_lang(update, context)
    ss: SettingsService = context.bot_data["settings_service"]

    if ss.is_maintenance_mode():
        msg = get_message("maintenance_notice", lang)
        if query:
            await query.edit_message_text(msg, reply_markup=get_back_to_menu_keyboard(lang), parse_mode="Markdown")
        return ConversationHandler.END

    text = get_message("submit_order_prompt_id", lang)
    reply_markup = InlineKeyboardMarkup([
        [InlineKeyboardButton(get_message("btn_cancel", lang), callback_data="cancel_conv")],
    ])

    if query:
        await query.edit_message_text(text, reply_markup=reply_markup, parse_mode="Markdown")
    elif update.effective_message:
        await update.effective_message.reply_text(text, reply_markup=reply_markup, parse_mode="Markdown")
    return ORDER_ID


async def order_package_received(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    lang = get_user_lang(update, context)
    package_name = update.effective_message.text.strip()
    if not package_name or len(package_name) < 3:
        await update.effective_message.reply_text("❌ Please enter a valid package name or app title.")
        return ORDER_PACKAGE

    context.user_data["order_package"] = package_name
    gps = context.bot_data.get("google_play_service")

    # If package belongs to our owned Google Play Console apps, offer SKU & Token automated verification
    if gps and gps.is_owned_package(package_name):
        context.user_data["is_owned_package"] = True
        text = get_message("submit_order_prompt_sku", lang)
        reply_markup = InlineKeyboardMarkup([
            [InlineKeyboardButton(get_message("btn_skip", lang), callback_data="skip_sku")],
            [InlineKeyboardButton(get_message("btn_cancel", lang), callback_data="cancel_conv")],
        ])
        await update.effective_message.reply_text(text, reply_markup=reply_markup, parse_mode="Markdown")
        return ORDER_SKU
    else:
        context.user_data["is_owned_package"] = False
        context.user_data["order_sku"] = None
        context.user_data["order_purchase_token"] = None
        text = get_message("submit_order_prompt_id", lang)
        reply_markup = InlineKeyboardMarkup([
            [InlineKeyboardButton(get_message("btn_cancel", lang), callback_data="cancel_conv")],
        ])
        await update.effective_message.reply_text(text, reply_markup=reply_markup, parse_mode="Markdown")
        return ORDER_ID


async def order_sku_received(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    lang = get_user_lang(update, context)
    sku = update.effective_message.text.strip()
    context.user_data["order_sku"] = sku

    text = get_message("submit_order_prompt_token", lang)
    reply_markup = InlineKeyboardMarkup([
        [InlineKeyboardButton(get_message("btn_skip", lang), callback_data="skip_token")],
        [InlineKeyboardButton(get_message("btn_cancel", lang), callback_data="cancel_conv")],
    ])
    await update.effective_message.reply_text(text, reply_markup=reply_markup, parse_mode="Markdown")
    return ORDER_TOKEN


async def order_sku_skipped(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    query = update.callback_query
    await query.answer()
    lang = get_user_lang(update, context)
    context.user_data["order_sku"] = None
    context.user_data["order_purchase_token"] = None

    text = get_message("submit_order_prompt_id", lang)
    reply_markup = InlineKeyboardMarkup([
        [InlineKeyboardButton(get_message("btn_cancel", lang), callback_data="cancel_conv")],
    ])
    await query.edit_message_text(text, reply_markup=reply_markup, parse_mode="Markdown")
    return ORDER_ID


async def order_token_received(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    lang = get_user_lang(update, context)
    token = update.effective_message.text.strip()
    if token.lower() in ("skip", "none"):
        context.user_data["order_purchase_token"] = None
    else:
        context.user_data["order_purchase_token"] = token

    text = get_message("submit_order_prompt_id", lang)
    reply_markup = InlineKeyboardMarkup([
        [InlineKeyboardButton(get_message("btn_cancel", lang), callback_data="cancel_conv")],
    ])
    await update.effective_message.reply_text(text, reply_markup=reply_markup, parse_mode="Markdown")
    return ORDER_ID


async def order_token_skipped(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    query = update.callback_query
    await query.answer()
    lang = get_user_lang(update, context)
    context.user_data["order_purchase_token"] = None

    text = get_message("submit_order_prompt_id", lang)
    reply_markup = InlineKeyboardMarkup([
        [InlineKeyboardButton(get_message("btn_cancel", lang), callback_data="cancel_conv")],
    ])
    await query.edit_message_text(text, reply_markup=reply_markup, parse_mode="Markdown")
    return ORDER_ID


async def order_id_received(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    lang = get_user_lang(update, context)
    os_: OrderService = context.bot_data["order_service"]
    raw_id = update.effective_message.text.strip()
    norm_id = os_.normalize_order_id(raw_id)
    if not norm_id.startswith("GPA.") and re.match(r"^\d{4}-\d{4}-\d{4}-\d{5}(?:\.\.\d+)?$", norm_id):
        norm_id = f"GPA.{norm_id}"

    # Format validation: e.g. GPA.1234-5678-9012-34567
    if not re.match(r"^GPA\.\d{4}-\d{4}-\d{4}-\d{5}(?:\.\.\d+)?$", norm_id):
        await update.effective_message.reply_text(
            get_message("submit_order_invalid_id", lang),
            reply_markup=InlineKeyboardMarkup([
                [InlineKeyboardButton(get_message("btn_cancel", lang), callback_data="cancel_conv")],
            ]),
            parse_mode="Markdown",
        )
        return ORDER_ID

    # Check duplicate early
    dup = os_.check_duplicate(norm_id)
    if dup:
        msg = get_message("order_duplicate_error", lang, order_id=norm_id)
        await update.effective_message.reply_text(msg, reply_markup=get_back_to_menu_keyboard(lang), parse_mode="Markdown")
        return ConversationHandler.END

    context.user_data["order_id_norm"] = norm_id
    summary_text = get_message("submit_order_confirm_prompt", lang, order_id=norm_id)
    reply_markup = InlineKeyboardMarkup([
        [
            InlineKeyboardButton(get_message("btn_confirm", lang), callback_data="confirm_submit_order"),
            InlineKeyboardButton(get_message("btn_cancel", lang), callback_data="cancel_conv"),
        ],
    ])
    await update.effective_message.reply_text(summary_text, reply_markup=reply_markup, parse_mode="Markdown")
    return ORDER_CONFIRM


async def order_desc_received(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    lang = get_user_lang(update, context)
    desc = update.effective_message.text.strip()
    context.user_data["order_desc"] = desc
    return ORDER_CONFIRM


async def order_confirmed(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    query = update.callback_query
    await query.answer()
    user = update.effective_user
    lang = get_user_lang(update, context)

    us: UserService = context.bot_data["user_service"]
    os_: OrderService = context.bot_data["order_service"]
    ss: SettingsService = context.bot_data["settings_service"]
    app_config = context.bot_data.get("config")
    profile = us.get_or_create_user(user.id, user.username, user.first_name)

    order_id = context.user_data.get("order_id_norm", "")
    reward_paisa = ss.get_int("default_reward_bdt_paisa", 6000)
    auto_verify = bool(app_config.google_play_auto_verify) if app_config else True

    success, msg, order_row = os_.submit_order_by_id(
        user_id=profile["id"],
        raw_order_id=order_id,
        reward_amount_paisa=reward_paisa,
        auto_verify=auto_verify,
    )

    if not success:
        if "DUPLICATE_TOKEN" in msg:
            err_text = get_message("order_duplicate_token_error", lang)
        else:
            err_text = get_message("order_duplicate_error", lang, order_id=order_id)
        await query.edit_message_text(err_text, reply_markup=get_back_to_menu_keyboard(lang), parse_mode="Markdown")
        return ConversationHandler.END

    if msg == "VERIFIED":
        final_paisa = order_row.get("reward_amount_minor", reward_paisa) if order_row else reward_paisa
        reward_bdt = f"{final_paisa / 100.0:.2f}"
        ack_text = get_message("order_verified_success", lang, order_code=order_row["order_code"], reward_bdt=reward_bdt)
    elif msg == "REJECTED_BY_API":
        ack_text = get_message("order_rejected_api", lang)
    elif msg == "PURCHASE_PENDING":
        ack_text = get_message("order_pending_api", lang)
    else:
        ack_text = get_message("order_submitted_success", lang, order_code=order_row["order_code"])

    await query.edit_message_text(ack_text, reply_markup=get_back_to_menu_keyboard(lang), parse_mode="Markdown")
    return ConversationHandler.END


async def cancel_conversation(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    lang = get_user_lang(update, context)
    text = get_message("action_cancelled", lang)
    reply_markup = get_back_to_menu_keyboard(lang)

    if update.callback_query:
        await update.callback_query.answer()
        await update.callback_query.edit_message_text(text, reply_markup=reply_markup)
    elif update.effective_message:
        await update.effective_message.reply_text(text, reply_markup=reply_markup)
    return ConversationHandler.END


# ==============================================================================
# Withdrawal Request Conversation Flow (bKash & Nagad)
# ==============================================================================

async def start_withdrawal(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    query = update.callback_query
    user = update.effective_user
    lang = get_user_lang(update, context)
    ss: SettingsService = context.bot_data["settings_service"]
    us: UserService = context.bot_data["user_service"]
    ls: LedgerService = context.bot_data["ledger_service"]

    if ss.is_maintenance_mode():
        msg = get_message("maintenance_notice", lang)
        if query:
            await query.edit_message_text(msg, reply_markup=get_back_to_menu_keyboard(lang), parse_mode="Markdown")
        return ConversationHandler.END

    profile = us.get_or_create_user(user.id, user.username, user.first_name)
    bal = ls.get_user_balance(profile["id"])
    min_payout_bdt = ss.get_int("min_payout_bdt_paisa", 30000) / 100.0

    if bal["available_paisa"] < ss.get_int("min_payout_bdt_paisa", 30000):
        err_msg = (
            f"❌ **{get_message('withdraw_error_amount', lang)}**\n\n"
            f"• বর্তমান ব্যালান্স: {bal['available_paisa'] / 100.0:.2f} BDT\n"
            f"• ন্যূনতম উত্তোলন সীমা: {min_payout_bdt:.2f} BDT"
        )
        if query:
            await query.edit_message_text(err_msg, reply_markup=get_back_to_menu_keyboard(lang), parse_mode="Markdown")
        return ConversationHandler.END

    intro_text = get_message(
        "withdraw_intro",
        lang,
        available_bdt=f"{bal['available_paisa'] / 100.0:.2f}",
        min_payout_bdt=f"{min_payout_bdt:.2f}",
    )
    reply_markup = InlineKeyboardMarkup([
        [
            InlineKeyboardButton("bKash 📱", callback_data="w_method:bKash"),
            InlineKeyboardButton("Nagad 📱", callback_data="w_method:Nagad"),
        ],
        [
            InlineKeyboardButton(get_message("btn_cancel", lang), callback_data="cancel_conv"),
        ],
    ])
    if query:
        await query.edit_message_text(intro_text, reply_markup=reply_markup, parse_mode="Markdown")
    return WITHDRAW_METHOD


async def withdraw_method_selected(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    query = update.callback_query
    await query.answer()
    lang = get_user_lang(update, context)
    method = query.data.split(":")[-1]
    context.user_data["withdraw_method"] = method

    prompt = get_message("withdraw_prompt_wallet", lang, method=method)
    reply_markup = InlineKeyboardMarkup([
        [InlineKeyboardButton(get_message("btn_cancel", lang), callback_data="cancel_conv")],
    ])
    await query.edit_message_text(prompt, reply_markup=reply_markup, parse_mode="Markdown")
    return WITHDRAW_WALLET


async def withdraw_wallet_received(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    lang = get_user_lang(update, context)
    ps: PayoutService = context.bot_data["payout_service"]
    wallet = update.effective_message.text.strip()

    if not ps.validate_wallet_number(wallet):
        await update.effective_message.reply_text(get_message("withdraw_error_wallet", lang))
        return WITHDRAW_WALLET

    context.user_data["withdraw_wallet"] = wallet
    prompt = get_message("withdraw_prompt_amount", lang)
    reply_markup = InlineKeyboardMarkup([
        [InlineKeyboardButton(get_message("btn_cancel", lang), callback_data="cancel_conv")],
    ])
    await update.effective_message.reply_text(prompt, reply_markup=reply_markup, parse_mode="Markdown")
    return WITHDRAW_AMOUNT


async def withdraw_amount_received(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    lang = get_user_lang(update, context)
    user = update.effective_user
    us: UserService = context.bot_data["user_service"]
    ls: LedgerService = context.bot_data["ledger_service"]
    ss: SettingsService = context.bot_data["settings_service"]

    try:
        amount_bdt = float(update.effective_message.text.strip())
        amount_paisa = int(amount_bdt * 100)
    except ValueError:
        await update.effective_message.reply_text(get_message("withdraw_error_amount", lang))
        return WITHDRAW_AMOUNT

    profile = us.get_or_create_user(user.id)
    bal = ls.get_user_balance(profile["id"])
    min_paisa = ss.get_int("min_payout_bdt_paisa", 30000)

    if amount_paisa < min_paisa or amount_paisa > bal["available_paisa"]:
        await update.effective_message.reply_text(get_message("withdraw_error_amount", lang))
        return WITHDRAW_AMOUNT

    context.user_data["withdraw_amount_paisa"] = amount_paisa

    summary = (
        f"💸 **নিশ্চিতকরণ (Confirmation)**\n\n"
        f"• পরিমাণ: **{amount_bdt:.2f} BDT**\n"
        f"• মাধ্যম: {context.user_data.get('withdraw_method')}\n"
        f"• ওয়ালেট নম্বর: `{context.user_data.get('withdraw_wallet')}`\n\n"
        f"উত্তোলন নিশ্চিত করতে নিচের বোতাম চাপুন:"
    )
    reply_markup = InlineKeyboardMarkup([
        [
            InlineKeyboardButton(get_message("btn_confirm", lang), callback_data="confirm_withdraw"),
            InlineKeyboardButton(get_message("btn_cancel", lang), callback_data="cancel_conv"),
        ],
    ])
    await update.effective_message.reply_text(summary, reply_markup=reply_markup, parse_mode="Markdown")
    return WITHDRAW_CONFIRM


async def withdraw_confirmed(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    query = update.callback_query
    await query.answer()
    user = update.effective_user
    lang = get_user_lang(update, context)

    us: UserService = context.bot_data["user_service"]
    ps: PayoutService = context.bot_data["payout_service"]
    ss: SettingsService = context.bot_data["settings_service"]

    profile = us.get_or_create_user(user.id)
    method = context.user_data.get("withdraw_method", "bKash")
    wallet = context.user_data.get("withdraw_wallet", "")
    amt_paisa = context.user_data.get("withdraw_amount_paisa", 0)
    min_paisa = ss.get_int("min_payout_bdt_paisa", 30000)

    success, msg, payout_row = ps.request_payout(
        user_id=profile["id"],
        amount_paisa=amt_paisa,
        payment_method=method,
        recipient_wallet=wallet,
        min_payout_paisa=min_paisa,
    )

    if not success:
        await query.edit_message_text(f"❌ {msg}", reply_markup=get_back_to_menu_keyboard(lang))
        return ConversationHandler.END

    ack_text = get_message(
        "withdraw_submitted_success",
        lang,
        payout_code=payout_row["payout_code"],
        amount_bdt=f"{amt_paisa / 100.0:.2f}",
        method=method,
        wallet=wallet,
    )
    await query.edit_message_text(ack_text, reply_markup=get_back_to_menu_keyboard(lang), parse_mode="Markdown")
    return ConversationHandler.END

