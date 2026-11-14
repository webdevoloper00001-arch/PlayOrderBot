"""
Channel membership access guard middleware and verification handler for PlayOrderBot.

Implements centralized, zero-bypass protection across:
- All commands (/start, /help, /menu, /language, /cancel)
- All ReplyKeyboard buttons (Submit Order, Withdraw, My Orders, Search, Profile, Payment, Admin, Help)
- All inline callback queries (except the verification callback itself)
- All conversation handler states (Order submission, Withdrawal)
"""

import logging
from typing import Optional
from telegram import Update
from telegram.ext import ApplicationHandlerStop, ContextTypes
from app.services.channel_service import ChannelService
from app.services.user_service import UserService
from app.localization.messages import get_message
from app.handlers.keyboards import (
    get_channel_join_keyboard,
    get_reference_reply_keyboard,
    get_language_keyboard,
)

logger = logging.getLogger("PlayOrderBot.Handlers.ChannelGuard")


def get_user_lang(update: Update, context: ContextTypes.DEFAULT_TYPE) -> str:
    """Helper to retrieve user's preferred language safely."""
    user = update.effective_user
    if user and "user_service" in context.bot_data:
        us: UserService = context.bot_data["user_service"]
        u = us.get_user_by_telegram_id(user.id)
        if u and u.get("language"):
            return str(u["language"])
    if context.user_data and "lang" in context.user_data:
        return str(context.user_data["lang"])
    return "bn"


async def channel_membership_guard(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """
    Global group -1 middleware guard.
    Verifies channel membership before any handler in group 0 is processed.
    Raises ApplicationHandlerStop() if the user is not a verified channel member.
    """
    user = update.effective_user
    if not user:
        return

    chat = update.effective_chat
    if chat and chat.type != "private":
        return

    # Never block the verification callback itself
    if update.callback_query and update.callback_query.data == "verify_channel_join":
        return

    channel_service: Optional[ChannelService] = context.bot_data.get("channel_service")
    if not channel_service:
        return

    # Detect /start command
    is_start = False
    if update.message and update.message.text:
        text = update.message.text.strip()
        if text == "/start" or text.startswith("/start "):
            is_start = True

    # On /start, ensure user is recorded in UserService so referral is preserved
    if is_start:
        us: Optional[UserService] = context.bot_data.get("user_service")
        if us:
            referrer_id = None
            if update.message.text and " " in update.message.text:
                parts = update.message.text.split(maxsplit=1)
                if len(parts) > 1 and parts[1].startswith("ref_"):
                    try:
                        referrer_id = int(parts[1].replace("ref_", ""))
                    except ValueError:
                        pass
            us.get_or_create_user(
                telegram_id=user.id,
                username=user.username,
                first_name=user.first_name,
                referrer_id=referrer_id,
            )

    # For /start, bypass cache so newly joined users pass immediately
    use_cache = not is_start
    is_member, status = await channel_service.check_membership(context.bot, user.id, use_cache=use_cache)
    if is_member:
        return

    # Non-member detected: Halt processing and display mandatory join requirement
    lang = get_user_lang(update, context)
    keyboard = get_channel_join_keyboard(
        channel_url=channel_service.channel_url,
        lang=lang,
    )
    join_text = get_message(
        "channel_join_required",
        lang,
        channel_username=channel_service.channel_username,
        channel_url=channel_service.channel_url,
    )

    if update.callback_query:
        # Unauthorized callback query attempt
        try:
            await update.callback_query.answer(
                text=get_message(
                    "channel_not_joined_alert",
                    lang,
                    channel_username=channel_service.channel_username,
                ),
                show_alert=True,
            )
        except Exception:
            pass
        if update.effective_message:
            try:
                await update.effective_message.reply_text(
                    join_text,
                    reply_markup=keyboard,
                    parse_mode="Markdown",
                )
            except Exception:
                pass
    elif update.message:
        # Unauthorized message, ReplyKeyboard button press, or command
        await update.message.reply_text(
            join_text,
            reply_markup=keyboard,
            parse_mode="Markdown",
        )

    # Stop all further handlers for this update
    raise ApplicationHandlerStop()


async def verify_channel_join_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """
    Handles the '✅ I've Joined' inline button callback.
    Forces a fresh check via Telegram Bot API (use_cache=False).
    If joined: removes join prompt and shows normal welcome / main menu.
    If not joined: displays clear alert and keeps user on mandatory join screen.
    """
    query = update.callback_query
    user = update.effective_user
    if not query or not user:
        return

    channel_service: Optional[ChannelService] = context.bot_data.get("channel_service")
    if not channel_service:
        await query.answer("Configuration error. Channel service unavailable.", show_alert=True)
        return

    lang = get_user_lang(update, context)

    # Fresh API check
    is_member, status = await channel_service.check_membership(context.bot, user.id, use_cache=False)

    if not is_member:
        # Not joined yet - keep user on join screen
        if status == "config_error":
            alert_text = get_message("channel_config_error", lang)
        elif status == "api_error":
            alert_text = get_message("channel_verify_error", lang)
        else:
            alert_text = get_message(
                "channel_not_joined_alert",
                lang,
                channel_username=channel_service.channel_username,
            )
        await query.answer(text=alert_text, show_alert=True)
        return

    # Membership verified!
    await query.answer(text=get_message("channel_joined_success_alert", lang))

    # Remove join-required message
    try:
        if query.message:
            await query.message.delete()
    except Exception:
        try:
            await query.edit_message_reply_markup(reply_markup=None)
        except Exception:
            pass

    # Ensure profile exists and check onboarding state
    us: Optional[UserService] = context.bot_data.get("user_service")
    if us:
        profile = us.get_or_create_user(
            telegram_id=user.id,
            username=user.username,
            first_name=user.first_name,
        )
        language_selected = bool(profile.get("language_selected", 0))
        lang = str(profile.get("language") or lang)
    else:
        language_selected = True

    context.user_data["lang"] = lang

    chat = update.effective_chat
    if chat:
        if not language_selected:
            welcome_text = get_message("onboarding_welcome", "en")
            reply_markup = get_language_keyboard(current_lang=lang, is_onboarding=True)
        else:
            welcome_text = get_message("welcome", lang, name=user.first_name or "Friend")
            reply_markup = get_reference_reply_keyboard(lang)

        await context.bot.send_message(
            chat_id=chat.id,
            text=welcome_text,
            reply_markup=reply_markup,
            parse_mode="Markdown",
        )
