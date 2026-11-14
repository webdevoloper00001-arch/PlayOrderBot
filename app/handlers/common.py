"""
Common Telegram bot handlers for PlayOrderBot.
Integrates user auto-registration, language persistence, referral capture,
and centralized callback routing for all 16 user and 20 admin operations.
"""

import logging
from telegram import Update
from telegram.ext import ContextTypes
from config import AppConfig
from app.localization.messages import SUPPORTED_LANGUAGES, get_message
from app.handlers.keyboards import (
    get_main_menu_keyboard,
    get_reference_reply_keyboard,
    get_language_keyboard,
    get_back_to_menu_keyboard,
    get_admin_dashboard_keyboard,
)
from app.services.user_service import UserService
from app.handlers.user_handlers import (
    show_profile,
    show_balance,
    show_my_orders,
    show_transaction_history,
    show_payment_history,
    show_withdrawal_history,
    show_rewards_rates,
    show_refer_earn,
    show_payment_method,
    show_help_faq,
    show_terms_rules,
    show_contact_support,
    toggle_notifications_handler,
    show_history_menu,
    show_help_rules_menu,
    show_contact_admin,
    show_withdraw_methods,
    ref_handle_help,
    ref_orders_pdf_callback,
    ref_payment_method_callback,
    ref_payment_history_callback,
    ref_help_tutorial_callback,
    ref_dispute_button_callback,
)
from app.handlers.admin_handlers import (
    admin_dashboard,
    admin_review_orders,
    admin_manage_payouts,
    admin_manage_users,
    admin_maintenance_toggle,
    admin_system_health,
    admin_audit_logs,
    admin_export_reports,
    admin_pending_queue,
    admin_rates_rewards,
    admin_commissions,
    admin_seller_stats,
    admin_bot_settings,
    admin_reports,
    admin_announcements,
    admin_broadcast,
    admin_broadcast_compose,
    admin_broadcast_confirm,
    admin_broadcast_cancel,
    admin_support_tickets,
    admin_disputes,
    admin_order_decision,
    admin_payout_decision,
    admin_user_toggle_action,
)

logger = logging.getLogger("PlayOrderBot.Handlers.Common")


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


async def start_handler(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handles /start command, registers the user, and records referral source if provided."""
    user = update.effective_user
    if not user:
        return

    us: UserService = context.bot_data.get("user_service")
    referrer_id = None

    # Check deep linking for referrals: /start ref_12345
    if context.args and len(context.args) > 0:
        arg = context.args[0]
        if arg.startswith("ref_"):
            try:
                referrer_id = int(arg.replace("ref_", ""))
            except ValueError:
                pass

    if us:
        profile = us.get_or_create_user(
            telegram_id=user.id,
            username=user.username,
            first_name=user.first_name,
            referrer_id=referrer_id,
        )
        is_new = profile.get("is_new", False)
        language_selected = bool(profile.get("language_selected", 0))
        lang = profile.get("language", "bn")
    else:
        is_new = True
        language_selected = False
        lang = "bn"

    context.user_data["lang"] = lang

    # If first time user OR user has not selected a language yet:
    if is_new or not language_selected:
        welcome_text = get_message("onboarding_welcome", "en")
        reply_markup = get_language_keyboard(current_lang=lang, is_onboarding=True)
    else:
        welcome_text = get_message("welcome", lang, name=user.first_name or "Friend")
        reply_markup = get_reference_reply_keyboard(lang)

    if update.effective_message:
        await update.effective_message.reply_text(
            welcome_text,
            reply_markup=reply_markup,
            parse_mode="Markdown",
        )


async def help_handler(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handles /help command."""
    await ref_handle_help(update, context)


async def menu_handler(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handles /menu command to present the reference Reply Keyboard."""
    lang = get_user_lang(update, context)
    menu_text = get_message("menu_header", lang)
    reply_markup = get_reference_reply_keyboard(lang)

    if update.effective_message:
        await update.effective_message.reply_text(
            menu_text,
            reply_markup=reply_markup,
            parse_mode="Markdown",
        )


async def language_handler(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handles /language command."""
    lang = get_user_lang(update, context)
    prompt_text = get_message("select_language", lang)
    reply_markup = get_language_keyboard(lang)

    if update.effective_message:
        await update.effective_message.reply_text(
            prompt_text,
            reply_markup=reply_markup,
        )


async def cancel_handler(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handles /cancel command."""
    lang = get_user_lang(update, context)
    cancel_text = get_message("action_cancelled", lang)
    reply_markup = get_reference_reply_keyboard(lang)

    if update.effective_message:
        await update.effective_message.reply_text(
            cancel_text,
            reply_markup=reply_markup,
        )


async def admin_handler(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handles /admin command with strict numeric Telegram ID authorization."""
    await admin_dashboard(update, context)


async def callback_router(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Central router for all user and admin inline keyboard callbacks."""
    query = update.callback_query
    if not query or not query.data:
        return

    data = query.data
    user = update.effective_user
    lang = get_user_lang(update, context)

    # 1. Language Switching
    if data.startswith("lang:set:"):
        await query.answer()
        new_lang = data.split(":")[-1]
        if new_lang in SUPPORTED_LANGUAGES:
            context.user_data["lang"] = new_lang
            us: UserService = context.bot_data.get("user_service")
            if us and user:
                us.update_language(user.id, new_lang)
            lang = new_lang
            ack_text = get_message("language_changed", lang)
            await query.edit_message_text(
                text=f"{ack_text}\n\n{get_message('menu_header', lang)}",
                parse_mode="Markdown",
            )
            msg = query.message if getattr(query, "message", None) else update.effective_message
            if msg:
                await msg.reply_text(
                    text=get_message("welcome", lang, name=user.first_name or "Friend"),
                    reply_markup=get_reference_reply_keyboard(lang),
                    parse_mode="Markdown",
                )
        return

    # 2. Main Navigation
    if data == "menu:main":
        await query.answer()
        await query.edit_message_text(
            text=get_message("menu_header", lang),
            reply_markup=get_main_menu_keyboard(lang),
            parse_mode="Markdown",
        )
        msg = query.message if getattr(query, "message", None) else update.effective_message
        if msg:
            await msg.reply_text(
                text=get_message("welcome", lang, name=user.first_name or "Friend"),
                reply_markup=get_reference_reply_keyboard(lang),
                parse_mode="Markdown",
            )
        return

    if data == "menu:change_language":
        await query.answer()
        await query.edit_message_text(
            text=get_message("select_language", lang),
            reply_markup=get_language_keyboard(lang),
        )
        return

    # Reference UI PDF Reports & Callbacks
    if data.startswith("orders_pdf:"):
        await ref_orders_pdf_callback(update, context)
        return

    if data.startswith("pay_method:"):
        await ref_payment_method_callback(update, context)
        return

    if data.startswith("pay_history:"):
        await ref_payment_history_callback(update, context)
        return

    if data.startswith("help:"):
        await ref_help_tutorial_callback(update, context)
        return

    # 3. User Feature Screens (All User features mapped)
    user_screen_map = {
        "menu:my_profile": show_profile,
        "menu:my_balance": show_balance,
        "menu:my_orders": show_my_orders,
        "menu:history": show_history_menu,
        "menu:help_rules": show_help_rules_menu,
        "menu:contact_admin": show_contact_admin,
        "menu:withdraw_methods": show_withdraw_methods,
        "menu:transaction_history": show_transaction_history,
        "menu:payment_history": show_payment_history,
        "menu:withdrawal_history": show_withdrawal_history,
        "menu:rewards_rates": show_rewards_rates,
        "menu:refer_earn": show_refer_earn,
        "menu:payment_method": show_payment_method,
        "menu:help_faq": show_help_faq,
        "menu:terms_rules": show_terms_rules,
        "menu:contact_support": show_contact_support,
        "menu:notification_settings": toggle_notifications_handler,
        "action:toggle_notif": toggle_notifications_handler,
    }

    if data in user_screen_map:
        await query.answer()
        await user_screen_map[data](update, context)
        return

    # 4. Admin Feature Screens & Operations (All 20 Admin operations mapped)
    if data.startswith("admin:"):
        admin_map = {
            "admin:dashboard": admin_dashboard,
            "admin:review_orders": admin_review_orders,
            "admin:manage_payouts": admin_manage_payouts,
            "admin:manage_users": admin_manage_users,
            "admin:maintenance_mode": admin_maintenance_toggle,
            "admin:system_health": admin_system_health,
            "admin:audit_logs": admin_audit_logs,
            "admin:export_reports": admin_export_reports,
            "admin:pending_queue": admin_pending_queue,
            "admin:block_user": admin_manage_users,
            "admin:verify_user": admin_manage_users,
            "admin:seller_stats": admin_seller_stats,
            "admin:rates_rewards": admin_rates_rewards,
            "admin:commissions": admin_commissions,
            "admin:bot_settings": admin_bot_settings,
            "admin:reports": admin_reports,
            "admin:announcements": admin_announcements,
            "admin:broadcast": admin_broadcast,
            "admin:support_tickets": admin_support_tickets,
            "admin:disputes": admin_disputes,
        }
        if data in admin_map:
            await admin_map[data](update, context)
            return

        if data.startswith("admin:broadcast:"):
            sub = data.split("admin:broadcast:")[1]
            if sub == "compose":
                await admin_broadcast_compose(update, context)
                return
            elif sub == "confirm":
                await admin_broadcast_confirm(update, context)
                return
            elif sub == "cancel":
                await admin_broadcast_cancel(update, context)
                return

    if data.startswith("dispute:order:"):
        await ref_dispute_button_callback(update, context)
        return

    if data.startswith("adm_appr_ord:") or data.startswith("adm_rej_ord:") or data.startswith("adm_ref_ord:"):
        await admin_order_decision(update, context)
        return

    if data.startswith("adm_pay_done:") or data.startswith("adm_pay_rej:"):
        await admin_payout_decision(update, context)
        return

    if data.startswith("adm_user_toggle:") or data.startswith("adm_user_verify:"):
        await admin_user_toggle_action(update, context)
        return

    logger.warning("Unrouted callback query: %s", data)
    await query.answer()
