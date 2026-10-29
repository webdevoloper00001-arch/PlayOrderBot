"""
Inline keyboard builders for PlayOrderBot.
Provides complete bilingual layouts for all 16 User and 20 Admin features.
"""

from telegram import InlineKeyboardButton, InlineKeyboardMarkup
from app.localization.messages import get_message


def get_main_menu_keyboard(lang: str = "bn") -> InlineKeyboardMarkup:
    """Builds the complete 16-button User Main Menu."""
    buttons = [
        # Orders Section
        [
            InlineKeyboardButton(get_message("btn_submit_order", lang), callback_data="menu:submit_order"),
            InlineKeyboardButton(get_message("btn_my_orders", lang), callback_data="menu:my_orders"),
        ],
        # Wallet & Earnings Section
        [
            InlineKeyboardButton(get_message("btn_my_balance", lang), callback_data="menu:my_balance"),
            InlineKeyboardButton(get_message("btn_withdraw", lang), callback_data="menu:withdraw"),
        ],
        [
            InlineKeyboardButton(get_message("btn_payment_history", lang), callback_data="menu:payment_history"),
            InlineKeyboardButton(get_message("btn_transaction_history", lang), callback_data="menu:transaction_history"),
        ],
        [
            InlineKeyboardButton(get_message("btn_withdrawal_history", lang), callback_data="menu:withdrawal_history"),
            InlineKeyboardButton(get_message("btn_rewards_rates", lang), callback_data="menu:rewards_rates"),
        ],
        # Profile & Growth Section
        [
            InlineKeyboardButton(get_message("btn_my_profile", lang), callback_data="menu:my_profile"),
            InlineKeyboardButton(get_message("btn_refer_earn", lang), callback_data="menu:refer_earn"),
        ],
        [
            InlineKeyboardButton(get_message("btn_payment_method", lang), callback_data="menu:payment_method"),
            InlineKeyboardButton(get_message("btn_notification_settings", lang), callback_data="menu:notification_settings"),
        ],
        # Support & Settings Section
        [
            InlineKeyboardButton(get_message("btn_change_language", lang), callback_data="menu:change_language"),
            InlineKeyboardButton(get_message("btn_help_faq", lang), callback_data="menu:help_faq"),
        ],
        [
            InlineKeyboardButton(get_message("btn_terms_rules", lang), callback_data="menu:terms_rules"),
            InlineKeyboardButton(get_message("btn_contact_support", lang), callback_data="menu:contact_support"),
        ],
    ]
    return InlineKeyboardMarkup(buttons)


def get_admin_dashboard_keyboard(lang: str = "bn") -> InlineKeyboardMarkup:
    """Builds the complete 20-button Administrative Control Center."""
    buttons = [
        # Queue & Reviews
        [
            InlineKeyboardButton(get_message("btn_admin_dashboard", lang), callback_data="admin:dashboard"),
            InlineKeyboardButton(get_message("btn_admin_pending_queue", lang), callback_data="admin:pending_queue"),
        ],
        [
            InlineKeyboardButton(get_message("btn_admin_review_orders", lang), callback_data="admin:review_orders"),
            InlineKeyboardButton(get_message("btn_admin_manage_payouts", lang), callback_data="admin:manage_payouts"),
        ],
        # Users & Security
        [
            InlineKeyboardButton(get_message("btn_admin_manage_users", lang), callback_data="admin:manage_users"),
            InlineKeyboardButton(get_message("btn_admin_block_user", lang), callback_data="admin:block_user"),
        ],
        [
            InlineKeyboardButton(get_message("btn_admin_verify_user", lang), callback_data="admin:verify_user"),
            InlineKeyboardButton(get_message("btn_admin_seller_stats", lang), callback_data="admin:seller_stats"),
        ],
        # System & Financial Configuration
        [
            InlineKeyboardButton(get_message("btn_admin_rates_rewards", lang), callback_data="admin:rates_rewards"),
            InlineKeyboardButton(get_message("btn_admin_commissions", lang), callback_data="admin:commissions"),
        ],
        [
            InlineKeyboardButton(get_message("btn_admin_bot_settings", lang), callback_data="admin:bot_settings"),
            InlineKeyboardButton(get_message("btn_admin_maintenance_mode", lang), callback_data="admin:maintenance_mode"),
        ],
        # Reports & Analytics
        [
            InlineKeyboardButton(get_message("btn_admin_reports", lang), callback_data="admin:reports"),
            InlineKeyboardButton(get_message("btn_admin_export_reports", lang), callback_data="admin:export_reports"),
        ],
        [
            InlineKeyboardButton(get_message("btn_admin_audit_logs", lang), callback_data="admin:audit_logs"),
            InlineKeyboardButton(get_message("btn_admin_system_health", lang), callback_data="admin:system_health"),
        ],
        # Communications & Support
        [
            InlineKeyboardButton(get_message("btn_admin_announcements", lang), callback_data="admin:announcements"),
            InlineKeyboardButton(get_message("btn_admin_broadcast", lang), callback_data="admin:broadcast"),
        ],
        [
            InlineKeyboardButton(get_message("btn_admin_support_tickets", lang), callback_data="admin:support_tickets"),
            InlineKeyboardButton(get_message("btn_admin_disputes", lang), callback_data="admin:disputes"),
        ],
        # Close / Return
        [
            InlineKeyboardButton(get_message("btn_admin_exit", lang), callback_data="menu:main"),
        ],
    ]
    return InlineKeyboardMarkup(buttons)


LANGUAGE_OPTIONS = [
    ("bn", "বাংলা 🇧🇩"),
    ("en", "English 🇺🇸"),
    ("hi", "हिन्दी 🇮🇳"),
    ("ar", "العربية 🇸🇦"),
    ("ur", "اردو 🇵🇰"),
    ("es", "Español 🇪🇸"),
    ("fr", "Français 🇫🇷"),
    ("pt", "Português 🇵🇹"),
    ("ru", "Русский 🇷🇺"),
    ("zh", "简体中文 🇨🇳"),
]


def get_language_keyboard(current_lang: str = "bn", is_onboarding: bool = False) -> InlineKeyboardMarkup:
    """Builds inline keyboard for language switching supporting 10 languages."""
    buttons = []
    for i in range(0, len(LANGUAGE_OPTIONS), 2):
        row = []
        code1, label1 = LANGUAGE_OPTIONS[i]
        tag1 = f"{label1} ✓" if (code1 == current_lang and not is_onboarding) else label1
        row.append(InlineKeyboardButton(tag1, callback_data=f"lang:set:{code1}"))

        if i + 1 < len(LANGUAGE_OPTIONS):
            code2, label2 = LANGUAGE_OPTIONS[i + 1]
            tag2 = f"{label2} ✓" if (code2 == current_lang and not is_onboarding) else label2
            row.append(InlineKeyboardButton(tag2, callback_data=f"lang:set:{code2}"))
        buttons.append(row)

    if not is_onboarding:
        buttons.append([
            InlineKeyboardButton(get_message("btn_main_menu", current_lang), callback_data="menu:main"),
        ])

    return InlineKeyboardMarkup(buttons)


def get_back_to_menu_keyboard(lang: str = "bn") -> InlineKeyboardMarkup:
    """Single 'Back to Main Menu' button."""
    buttons = [
        [
            InlineKeyboardButton(get_message("btn_main_menu", lang), callback_data="menu:main"),
        ],
    ]
    return InlineKeyboardMarkup(buttons)


def get_admin_back_keyboard(lang: str = "bn") -> InlineKeyboardMarkup:
    """Back button returning to the Admin Dashboard."""
    buttons = [
        [
            InlineKeyboardButton("⬅️ " + get_message("btn_admin_dashboard", lang), callback_data="admin:dashboard"),
            InlineKeyboardButton(get_message("btn_main_menu", lang), callback_data="menu:main"),
        ],
    ]
    return InlineKeyboardMarkup(buttons)
