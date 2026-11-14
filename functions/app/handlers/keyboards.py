"""
Inline keyboard builders for PlayOrderBot.
Provides complete bilingual layouts for all 16 User and 20 Admin features.
"""

from telegram import (
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    KeyboardButton,
    ReplyKeyboardMarkup,
)
from app.localization.messages import get_message


def get_reference_reply_keyboard(lang: str = "en") -> ReplyKeyboardMarkup:
    """
    Builds the 9-button Reply Keyboard matching the reference bot (Noman006Bot):
    Row 1: [ 🧾 Submit Order ID ] (full width)
    Row 2: [ 💰 Withdraw Balance ] [ 📄 My All Orders ]
    Row 3: [ 🔎 Search Order ID ] [ 👤 My Profile ]
    Row 4: [ 💳 Payment Method ] [ 💸 Payment History ]
    Row 5: [ ✏️ Change Name ] [ ℹ️ Help ]
    """
    keyboard = [
        # Row 1: Full-width Submit Order ID
        [
            KeyboardButton(get_message("btn_ref_submit_order", lang)),
        ],
        # Row 2: Withdraw Balance | My All Orders
        [
            KeyboardButton(get_message("btn_ref_withdraw", lang)),
            KeyboardButton(get_message("btn_ref_my_all_orders", lang)),
        ],
        # Row 3: Search Order ID | My Profile
        [
            KeyboardButton(get_message("btn_ref_search_order", lang)),
            KeyboardButton(get_message("btn_ref_my_profile", lang)),
        ],
        # Row 4: Payment Method | Payment History
        [
            KeyboardButton(get_message("btn_ref_payment_method", lang)),
            KeyboardButton(get_message("btn_ref_payment_history", lang)),
        ],
        # Row 5: Change Name | Help
        [
            KeyboardButton(get_message("btn_ref_change_name", lang)),
            KeyboardButton(get_message("btn_ref_help", lang)),
        ],
    ]
    return ReplyKeyboardMarkup(keyboard, resize_keyboard=True, is_persistent=True)


def get_orders_report_keyboard(lang: str = "en") -> InlineKeyboardMarkup:
    """Builds inline keyboard for My All Orders report selection (PDF)."""
    buttons = [
        [
            InlineKeyboardButton("📄 All Submitted Orders", callback_data="orders_pdf:all"),
            InlineKeyboardButton("↩️ Refunded Orders", callback_data="orders_pdf:refunded"),
        ],
        [
            InlineKeyboardButton("❌ Rejected Orders", callback_data="orders_pdf:rejected"),
        ],
    ]
    return InlineKeyboardMarkup(buttons)


def get_payment_method_keyboard(
    has_bkash: bool = False,
    has_nagad: bool = False,
    has_cellfin: bool = False,
    has_bank: bool = False,
    lang: str = "en",
) -> InlineKeyboardMarkup:
    """Builds inline keyboard for Payment Method management."""
    buttons = [
        [
            InlineKeyboardButton("✏️ Edit bKash" if has_bkash else "➕ Add bKash", callback_data="pay_method:bkash"),
            InlineKeyboardButton("✏️ Edit Nagad" if has_nagad else "➕ Add Nagad", callback_data="pay_method:nagad"),
        ],
        [
            InlineKeyboardButton("✏️ Edit CellFin" if has_cellfin else "➕ Add CellFin (IBBL)", callback_data="pay_method:cellfin"),
            InlineKeyboardButton("✏️ Edit Bank" if has_bank else "➕ Add Bank", callback_data="pay_method:bank"),
        ],
        [
            InlineKeyboardButton("✏️ Edit Binance", callback_data="pay_method:binance"),
        ],
    ]
    return InlineKeyboardMarkup(buttons)


def get_payment_history_keyboard(lang: str = "en") -> InlineKeyboardMarkup:
    """Builds inline keyboard for Payment History (PDF or last 5)."""
    buttons = [
        [
            InlineKeyboardButton("📄 All Payments (PDF)", callback_data="pay_history:pdf"),
            InlineKeyboardButton("🕒 Last 5 Payments", callback_data="pay_history:last5"),
        ],
    ]
    return InlineKeyboardMarkup(buttons)


def get_help_tutorial_keyboard(lang: str = "en") -> InlineKeyboardMarkup:
    """Builds inline keyboard for Help tutorials."""
    buttons = [
        [
            InlineKeyboardButton("🎬 Tutorial #1", callback_data="help:tut1"),
            InlineKeyboardButton("🎬 Tutorial #11", callback_data="help:tut11"),
        ],
    ]
    return InlineKeyboardMarkup(buttons)


def get_main_menu_keyboard(lang: str = "bn") -> InlineKeyboardMarkup:
    """
    Builds the approved 12-button User Main Menu:
    Row 1 (full-width): Submit Order
    Row 2: My Orders | My Balance
    Row 3: Withdraw | Withdraw Methods | History
    Row 4: Rewards & Rates | Refer & Earn
    Row 5: My Profile | Language
    Row 6: Contact Admin | Help & Rules
    """
    buttons = [
        # Row 1: Full-width Submit Order at the very top
        [
            InlineKeyboardButton(get_message("btn_submit_order", lang), callback_data="menu:submit_order"),
        ],
        # Row 2: My Orders | My Balance
        [
            InlineKeyboardButton(get_message("btn_my_orders", lang), callback_data="menu:my_orders"),
            InlineKeyboardButton(get_message("btn_my_balance", lang), callback_data="menu:my_balance"),
        ],
        # Row 3: Withdraw | Withdraw Methods | History
        [
            InlineKeyboardButton(get_message("btn_withdraw", lang), callback_data="menu:withdraw"),
            InlineKeyboardButton(get_message("btn_withdraw_methods", lang), callback_data="menu:withdraw_methods"),
            InlineKeyboardButton(get_message("btn_history", lang), callback_data="menu:history"),
        ],
        # Row 4: Rewards & Rates | Refer & Earn
        [
            InlineKeyboardButton(get_message("btn_rewards_rates", lang), callback_data="menu:rewards_rates"),
            InlineKeyboardButton(get_message("btn_refer_earn", lang), callback_data="menu:refer_earn"),
        ],
        # Row 5: My Profile | Language
        [
            InlineKeyboardButton(get_message("btn_my_profile", lang), callback_data="menu:my_profile"),
            InlineKeyboardButton(get_message("btn_change_language", lang), callback_data="menu:change_language"),
        ],
        # Row 6: Contact Admin | Help & Rules
        [
            InlineKeyboardButton(get_message("btn_contact_admin", lang), callback_data="menu:contact_admin"),
            InlineKeyboardButton(get_message("btn_help_rules", lang), callback_data="menu:help_rules"),
        ],
    ]
    return InlineKeyboardMarkup(buttons)


def get_history_keyboard(lang: str = "bn") -> InlineKeyboardMarkup:
    """Builds inline keyboard for the History submenu (Payment History, Transaction History, Back to Main Menu)."""
    buttons = [
        [
            InlineKeyboardButton(get_message("btn_payment_history", lang), callback_data="menu:payment_history"),
            InlineKeyboardButton(get_message("btn_transaction_history", lang), callback_data="menu:transaction_history"),
        ],
        [
            InlineKeyboardButton(get_message("btn_main_menu", lang), callback_data="menu:main"),
        ],
    ]
    return InlineKeyboardMarkup(buttons)


def get_history_back_keyboard(lang: str = "bn") -> InlineKeyboardMarkup:
    """Navigation keyboard from history screens back to History hub or Main Menu."""
    buttons = [
        [
            InlineKeyboardButton("⬅️ " + get_message("btn_history", lang), callback_data="menu:history"),
            InlineKeyboardButton(get_message("btn_main_menu", lang), callback_data="menu:main"),
        ],
    ]
    return InlineKeyboardMarkup(buttons)


def get_help_rules_keyboard(lang: str = "bn") -> InlineKeyboardMarkup:
    """Builds inline keyboard for the Help & Rules submenu (Help & FAQ, Terms & Rules, Back to Main Menu)."""
    buttons = [
        [
            InlineKeyboardButton(get_message("btn_help_faq", lang), callback_data="menu:help_faq"),
            InlineKeyboardButton(get_message("btn_terms_rules", lang), callback_data="menu:terms_rules"),
        ],
        [
            InlineKeyboardButton(get_message("btn_main_menu", lang), callback_data="menu:main"),
        ],
    ]
    return InlineKeyboardMarkup(buttons)


def get_help_rules_back_keyboard(lang: str = "bn") -> InlineKeyboardMarkup:
    """Navigation keyboard from help/terms screens back to Help & Rules hub or Main Menu."""
    buttons = [
        [
            InlineKeyboardButton("⬅️ " + get_message("btn_help_rules", lang), callback_data="menu:help_rules"),
            InlineKeyboardButton(get_message("btn_main_menu", lang), callback_data="menu:main"),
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


def get_file_dispute_keyboard(order_code: str, lang: str = "en") -> InlineKeyboardMarkup:
    """Builds inline keyboard allowing a user to file a dispute on a rejected or expired order."""
    btn_text = get_message("btn_file_dispute", lang)
    return InlineKeyboardMarkup([
        [InlineKeyboardButton(btn_text, callback_data=f"dispute:order:{order_code}")],
    ])


def get_broadcast_preview_keyboard(lang: str = "bn") -> InlineKeyboardMarkup:
    """Builds confirmation inline keyboard for admin broadcast."""
    return InlineKeyboardMarkup([
        [
            InlineKeyboardButton(get_message("btn_admin_broadcast_confirm", lang), callback_data="admin:broadcast:confirm"),
            InlineKeyboardButton(get_message("btn_admin_broadcast_cancel", lang), callback_data="admin:broadcast:cancel"),
        ]
    ])


def get_broadcast_menu_keyboard(lang: str = "bn") -> InlineKeyboardMarkup:
    """Builds entrypoint keyboard for admin broadcast dashboard."""
    return InlineKeyboardMarkup([
        [InlineKeyboardButton(get_message("btn_admin_broadcast_compose", lang), callback_data="admin:broadcast:compose")],
        [InlineKeyboardButton("⬅️ " + get_message("btn_admin_dashboard", lang), callback_data="admin:dashboard")],
    ])

def get_bank_account_manage_keyboard(lang: str = "en") -> InlineKeyboardMarkup:
    """Builds inline keyboard for managing an existing saved bank account."""
    buttons = [
        [
            InlineKeyboardButton("🗑️ Delete Bank Account", callback_data="bank:delete_prompt"),
        ],
        [
            InlineKeyboardButton("⬅️ Back to Payment Methods", callback_data="pay_method:menu"),
        ],
    ]
    return InlineKeyboardMarkup(buttons)


def get_bank_delete_confirm_keyboard(lang: str = "en") -> InlineKeyboardMarkup:
    """Builds confirmation inline keyboard for deleting bank account."""
    buttons = [
        [
            InlineKeyboardButton("🗑️ Yes, Delete", callback_data="bank:confirm_delete"),
            InlineKeyboardButton("❌ No, Cancel", callback_data="bank:view"),
        ],
    ]
    return InlineKeyboardMarkup(buttons)


def get_bank_confirm_keyboard(lang: str = "en") -> InlineKeyboardMarkup:
    """Builds confirmation inline keyboard for saving new bank account."""
    buttons = [
        [
            InlineKeyboardButton("✅ Confirm", callback_data="bank:confirm_save"),
            InlineKeyboardButton("❌ Cancel", callback_data="bank:cancel"),
        ],
    ]
    return InlineKeyboardMarkup(buttons)


def get_bank_cancel_keyboard(lang: str = "en") -> InlineKeyboardMarkup:
    """Builds single Cancel button for multi-step bank registration."""
    buttons = [
        [
            InlineKeyboardButton("❌ Cancel", callback_data="bank:cancel"),
        ],
    ]
    return InlineKeyboardMarkup(buttons)

