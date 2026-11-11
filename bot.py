"""
PlayOrderBot - Telegram Bot Entry Point

This module provides the main entry point for PlayOrderBot using python-telegram-bot (v22+).
Features:
- Thread-safe SQLite persistence with WAL mode & foreign keys
- Services for Users, Orders, Immutable Ledger, and Manual Payouts
- ConversationHandlers for Order Submission and bKash/Nagad Withdrawals
- Centralized bilingual routing for all 16 User and 20 Admin buttons
- Secure error handling and secret protection
"""

import logging
import os
import sys
from telegram import Update
from telegram.ext import (
    Application,
    CallbackQueryHandler,
    CommandHandler,
    ContextTypes,
    ConversationHandler,
    MessageHandler,
    filters,
)
from config import load_config
from app.database.connection import Database
from app.services.user_service import UserService
from app.services.ledger_service import LedgerService
from app.services.order_service import OrderService
from app.services.google_play_service import GooglePlayService
from app.services.gpc_coupon_service import GpcCouponService
from app.services.payout_service import PayoutService
from app.services.settings_service import SettingsService, AuditService
from app.services.support_service import SupportService
from app.handlers.common import (
    start_handler,
    help_handler,
    menu_handler,
    language_handler,
    cancel_handler,
    admin_handler,
    callback_router,
)
from app.health_server import start_health_server, stop_health_server
from app.handlers.user_handlers import (
    ORDER_PACKAGE,
    ORDER_SKU,
    ORDER_TOKEN,
    ORDER_ID,
    ORDER_DESC,
    ORDER_CONFIRM,
    start_order_submission,
    order_package_received,
    order_sku_received,
    order_sku_skipped,
    order_token_received,
    order_token_skipped,
    order_id_received,
    order_desc_received,
    order_confirmed,
    WITHDRAW_METHOD,
    WITHDRAW_WALLET,
    WITHDRAW_AMOUNT,
    WITHDRAW_CONFIRM,
    start_withdrawal,
    withdraw_method_selected,
    withdraw_wallet_received,
    withdraw_amount_received,
    withdraw_confirmed,
    cancel_conversation,
    ref_handle_menu_text_message,
)
from app.localization.messages import get_message

# Configure structured logging
logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO,
)
logging.getLogger("httpx").setLevel(logging.WARNING)
logging.getLogger("httpcore").setLevel(logging.WARNING)

logger = logging.getLogger("PlayOrderBot")


async def error_handler(update: object, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Safely log errors caused by updates without exposing sensitive credentials."""
    logger.error(
        "Exception encountered while handling update: %s",
        context.error,
        exc_info=context.error,
    )
    if isinstance(update, Update) and update.effective_message:
        try:
            lang = "en"
            if context.user_data and "lang" in context.user_data:
                lang = str(context.user_data["lang"])
            await update.effective_message.reply_text(
                get_message("error_generic", lang)
            )
        except Exception:
            pass


def create_application() -> Application:
    """Build and configure the Application instance with services and handlers."""
    try:
        app_config = load_config()
    except Exception as exc:
        logger.error("Failed to load application configuration: %s", exc)
        sys.exit(1)

    app_config.ensure_directories()

    # Initialize Database & Services
    disable_db = os.getenv("DISABLE_DATABASE", "").lower() in ("true", "1", "yes") or not getattr(app_config, "database_path", None)
    db = None if disable_db else Database(app_config.database_path)
    if db is None:
        logger.info("Operating in-memory without database dependency (DISABLE_DATABASE=%s)", disable_db)
    user_service = UserService(db)
    ledger_service = LedgerService(db)
    google_play_service = GooglePlayService(
        service_account_path=app_config.google_service_account_path,
        service_account_info=app_config.google_service_account_info,
        owned_packages=app_config.owned_package_names,
        allowed_skus=app_config.allowed_product_skus,
        credential_source=app_config.google_service_account_source,
    )
    if google_play_service.has_credentials():
        logger.info(
            "Google Play service account credentials configured (source: %s).",
            google_play_service.credential_source,
        )
    else:
        logger.warning(
            "Google Play service account credentials NOT found (source: %s). "
            "Auto-verification will safely fallback to manual review until credentials are provided.",
            google_play_service.credential_source,
        )
    settings_service = SettingsService(db)
    gpc_coupon_service = GpcCouponService(settings_service)
    order_service = OrderService(db, ledger_service, google_play_service=google_play_service, gpc_coupon_service=gpc_coupon_service)
    payout_service = PayoutService(db, ledger_service)
    audit_service = AuditService(db)
    support_service = SupportService(db)

    # Build Application
    application = Application.builder().token(app_config.bot_token).build()

    # Dependency Injection into bot_data
    application.bot_data["config"] = app_config
    application.bot_data["db"] = db
    application.bot_data["user_service"] = user_service
    application.bot_data["ledger_service"] = ledger_service
    application.bot_data["gpc_coupon_service"] = gpc_coupon_service
    application.bot_data["order_service"] = order_service
    application.bot_data["google_play_service"] = google_play_service
    application.bot_data["payout_service"] = payout_service
    application.bot_data["settings_service"] = settings_service
    application.bot_data["audit_service"] = audit_service
    application.bot_data["support_service"] = support_service

    # 1. Order Submission ConversationHandler (Order-ID-Only Automated Verification)
    order_conv_handler = ConversationHandler(
        entry_points=[
            CallbackQueryHandler(start_order_submission, pattern="^menu:submit_order$"),
        ],
        states={
            ORDER_ID: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, order_id_received),
            ],
            ORDER_CONFIRM: [
                CallbackQueryHandler(order_confirmed, pattern="^confirm_submit_order$"),
            ],
        },
        fallbacks=[
            MessageHandler(filters.Regex(r"^[🧾💰📄🔎👤💳💸✏️ℹ️]"), cancel_conversation),
            CallbackQueryHandler(cancel_conversation, pattern="^cancel_conv$"),
            CommandHandler("cancel", cancel_conversation),
        ],
        per_message=False,
    )
    application.add_handler(order_conv_handler)

    # 2. Withdrawal ConversationHandler
    withdraw_conv_handler = ConversationHandler(
        entry_points=[
            CallbackQueryHandler(start_withdrawal, pattern="^menu:withdraw$"),
        ],
        states={
            WITHDRAW_METHOD: [
                CallbackQueryHandler(withdraw_method_selected, pattern="^w_method:"),
            ],
            WITHDRAW_WALLET: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, withdraw_wallet_received),
            ],
            WITHDRAW_AMOUNT: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, withdraw_amount_received),
            ],
            WITHDRAW_CONFIRM: [
                CallbackQueryHandler(withdraw_confirmed, pattern="^confirm_withdraw$"),
            ],
        },
        fallbacks=[
            MessageHandler(filters.Regex(r"^[🧾💰📄🔎👤💳💸✏️ℹ️]"), cancel_conversation),
            CallbackQueryHandler(cancel_conversation, pattern="^cancel_conv$"),
            CommandHandler("cancel", cancel_conversation),
        ],
        per_message=False,
    )
    application.add_handler(withdraw_conv_handler)

    # 3. Standard Command Handlers
    application.add_handler(CommandHandler("start", start_handler))
    application.add_handler(CommandHandler("help", help_handler))
    application.add_handler(CommandHandler("menu", menu_handler))
    application.add_handler(CommandHandler("language", language_handler))
    application.add_handler(CommandHandler("cancel", cancel_handler))
    application.add_handler(CommandHandler("admin", admin_handler))

    # 4. Central Callback Router & Reference UI Text Message Router
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, ref_handle_menu_text_message))
    application.add_handler(CallbackQueryHandler(callback_router))

    # 5. Global Error Handler
    application.add_error_handler(error_handler)

    return application


def main() -> None:
    """Main function to launch PlayOrderBot in production or local polling mode."""
    logger.info("Initializing PlayOrderBot production runner...")
    application = create_application()
    app_config = application.bot_data["config"]

    # Start lightweight HTTP health-check server for container platforms (e.g. Render)
    health_server = start_health_server(host="0.0.0.0", port=app_config.port)

    logger.info("PlayOrderBot successfully initialized. Starting polling loop...")
    try:
        application.run_polling(allowed_updates=Update.ALL_TYPES)
    finally:
        if health_server:
            stop_health_server(health_server)


if __name__ == "__main__":
    main()
