"""
Bilingual (Bengali & English) localization strings for PlayOrderBot.

All user-facing text, keyboard buttons, prompts, and error responses are centralized here.
"""

from typing import Any, Dict

MESSAGES: Dict[str, Dict[str, str]] = {
    "bn": {
        # --- Navigation & Common Buttons ---
        "btn_main_menu": "🏠 প্রধান মেনু",
        "btn_back": "⬅️ পেছনে যান",
        "btn_cancel": "❌ বাতিল করুন",
        "btn_confirm": "✅ নিশ্চিত করুন",
        "btn_refresh": "🔄 রিফ্রেশ",

        # --- 16 Required User Buttons ---
        "btn_submit_order": "📤 অর্ডার জমা দিন",
        "btn_my_orders": "📋 আমার অর্ডার",
        "btn_my_balance": "💰 আমার ব্যালান্স",
        "btn_withdraw": "💸 টাকা উত্তোলন",
        "btn_payment_history": "💳 পেমেন্ট ইতিহাস",
        "btn_transaction_history": "📜 লেনদেনের ইতিহাস",
        "btn_my_profile": "👤 আমার প্রোফাইল",
        "btn_rewards_rates": "🏷️ রিওয়ার্ড ও রেট",
        "btn_change_language": "🌐 ভাষা পরিবর্তন",
        "btn_help_faq": "❓ সাহায্য ও FAQ",
        "btn_terms_rules": "📜 নিয়মাবলি ও শর্ত",
        "btn_contact_support": "📞 সাপোর্ট",
        "btn_payment_method": "📱 পেমেন্ট মাধ্যম",
        "btn_notification_settings": "🔔 নোটিফিকেশন সেটিংস",
        "btn_withdrawal_history": "📑 উত্তোলন ইতিহাস",
        "btn_refer_earn": "🎁 রেফার ও ইনকাম",

        # --- Language Switcher ---
        "btn_lang_bn": "বাংলা 🇧🇩 (বর্তমান)",
        "btn_lang_en": "English 🇺🇸",
        "select_language": "🌐 অনুগ্রহ করে আপনার পছন্দের ভাষা নির্বাচন করুন:\nPlease select your preferred language:",
        "language_changed": "✅ ভাষা সফলভাবে বাংলায় পরিবর্তন করা হয়েছে।",

        # --- 20 Required Admin Buttons ---
        "btn_admin_dashboard": "📊 ড্যাশবোর্ড",
        "btn_admin_review_orders": "🔎 অর্ডার রিভিউ",
        "btn_admin_manage_users": "👥 ইউজার ব্যবস্থাপনা",
        "btn_admin_manage_payouts": "💸 পে-আউট ব্যবস্থাপনা",
        "btn_admin_rates_rewards": "⚙️ রেট ও রিওয়ার্ড",
        "btn_admin_reports": "📈 রিপোর্ট ও পরিসংখ্যান",
        "btn_admin_audit_logs": "📜 অডিট লগস",
        "btn_admin_bot_settings": "🛠️ বট সেটিংস",
        "btn_admin_pending_queue": "⏳ পেন্ডিং কিউ",
        "btn_admin_block_user": "🚫 ইউজার ব্লক/আনব্লক",
        "btn_admin_maintenance_mode": "🚧 মেইনটেন্যান্স মোড",
        "btn_admin_announcements": "📢 নোটিশ তৈরি",
        "btn_admin_seller_stats": "📊 সেলার পরিসংখ্যান",
        "btn_admin_export_reports": "📥 রিপোর্ট এক্সপোর্ট",
        "btn_admin_broadcast": "📨 সার্বজনীন বার্তা",
        "btn_admin_support_tickets": "🎫 সাপোর্ট টিকিট",
        "btn_admin_disputes": "⚖️ বিরোধ নিষ্পত্তি",
        "btn_admin_verify_user": "🛡️ ইউজার ভেরিফাই",
        "btn_admin_commissions": "💰 কমিশন ও ফি",
        "btn_admin_system_health": "🩺 সিস্টেম স্বাস্থ্য",
        "btn_admin_exit": "🚪 অ্যাডমিন প্যানেল বন্ধ",

        # --- Welcome & Main Menu ---
        "welcome": (
            "স্বাগতম, {name}! 👋\n\n"
            "**PlayOrderBot**-এ আপনাকে স্বাগতম। এখানে আপনি গুগল প্লে অর্ডারের তথ্য পর্যালোচনার জন্য "
            "নিরাপদে জমা দিতে পারেন এবং অনুমোদিত রিওয়ার্ড বিকাশ বা নগদে উত্তোলন করতে পারেন।\n\n"
            "নিচের মেনু থেকে আপনার কাঙ্ক্ষিত অপশন বেছে নিন:"
        ),
        "menu_header": "📋 **প্রধান মেনু (Main Menu)**\n\nদয়া করে একটি অপশন নির্বাচন করুন:",

        # --- User Feature Screens ---
        "profile_card": (
            "👤 **আমার প্রোফাইল**\n\n"
            "• নাম: {name}\n"
            "• ইউজারনেম: @{username}\n"
            "• টেলিগ্রাম আইডি: `{telegram_id}`\n"
            "• অ্যাকাউন্ট স্ট্যাটাস: **{status}**\n"
            "• ভাষা: {language}\n"
            "• ডিফল্ট ওয়ালেট: {wallet_info}\n"
            "• নোটিফিকেশন: {notifications}\n"
            "• সফল রেফারেল: {referrals} জন\n"
            "• যোগদানের তারিখ: {created_at}"
        ),
        "balance_card": (
            "💰 **আমার অ্যাকাউন্টের ব্যালান্স**\n\n"
            "• বর্তমান উপলব্ধ ব্যালান্স: **{available_bdt} টাকা**\n"
            "• পর্যালোচনায় সংরক্ষিত: {reserved_bdt} টাকা\n"
            "• সর্বমোট অর্জিত রিওয়ার্ড: {lifetime_credited_bdt} টাকা\n"
            "• সর্বমোট গৃহীত পে-আউট: {lifetime_paid_bdt} টাকা\n\n"
            "ℹ️ *ন্যূনতম উত্তোলন সীমা:* {min_payout_bdt} টাকা"
        ),
        "rewards_rates_card": (
            "🏷️ **রিওয়ার্ড ও এক্সচেঞ্জ রেট নীতি**\n\n"
            "• অনুমোদিত প্রতি অর্ডারে রিওয়ার্ড: **{reward_bdt} টাকা**\n"
            "• ন্যূনতম উত্তোলনযোগ্য পরিমাণ: **{min_payout_bdt} টাকা**\n"
            "• নির্দেশক কারেন্সি রেট: 1 USD ≈ {usd_rate} BDT\n"
            "• প্রসেসিং ফি: {commission}%\n\n"
            "⚠️ *সতর্কতা:* শুধুমাত্র প্রকৃত ও ম্যানুয়ালি অনুমোদিত অর্ডারের জন্য রিওয়ার্ড প্রযোজ্য। "
            "ভুয়া বা ডুপ্লিকেট তথ্য জমা দিলে অ্যাকাউন্ট স্থায়ীভাবে স্থগিত করা হতে পারে।"
        ),
        "refer_earn_card": (
            "🎁 **রেফারেল প্রোগ্রাম (Refer & Earn)**\n\n"
            "আপনার বন্ধুদের আমাদের বট ব্যবহারে আমন্ত্রণ জানান এবং অতিরিক্ত আয় করুন!\n\n"
            "🔗 **আপনার ইউনিক রেফারেল লিংক:**\n`{referral_link}`\n\n"
            "• আপনার রেফারেলে যুক্ত হয়েছেন: **{referrals_count} জন**\n"
            "• প্রতিটি সক্রিয় বন্ধুর প্রথম সফল অর্ডারে বোনাস যোগ হবে।"
        ),
        "payment_method_card": (
            "📱 **পেমেন্ট মাধ্যম কনফিগারেশন**\n\n"
            "উত্তোলনের জন্য আপনার ব্যক্তিগত মোবাইল ওয়ালেট যুক্ত করুন:\n\n"
            "• বর্তমান মাধ্যম: **{method}**\n"
            "• ওয়ালেট নম্বর: `{wallet_number}`\n\n"
            "পরিবর্তন করতে নিচের বোতামে চাপুন:"
        ),
        "notification_settings_card": (
            "🔔 **নোটিফিকেশন সেটিংস**\n\n"
            "অর্ডার রিভিউ, পেমেন্ট স্ট্যাটাস এবং সিস্টেম আপডেটের অ্যালার্ট পরিচালনা করুন:\n\n"
            "• বর্তমান অবস্থা: **{status}**"
        ),
        "help_faq_text": (
            "❓ **সহায়তা ও সাধারণ জিজ্ঞাসা (FAQ)**\n\n"
            "**১. অর্ডার কিভাবে জমা দেব?**\n"
            "প্রধান মেনু থেকে 'অর্ডার জমা দিন' চাপুন এবং নির্দেশ অনুযায়ী অ্যাপের নাম, গুগল প্লে অর্ডার আইডি ও বিবরণ দিন।\n\n"
            "**২. অর্ডারের রিওয়ার্ড কখন পাব?**\n"
            "অ্যাডমিন ম্যানুয়ালি তথ্য যাচাই করার পর অর্ডার অ্যাপ্রুভ হলে সাথে সাথে আপনার ব্যালেন্সে টাকা যুক্ত হবে।\n\n"
            "**৩. টাকা কিভাবে তুলব?**\n"
            "আপনার ব্যালেন্স ন্যূনতম সীমার বেশি হলে 'টাকা উত্তোলন' চেপে বিকাশ বা নগদে রিকোয়েস্ট পাঠান।"
        ),
        "terms_rules_text": (
            "📜 **ব্যবহারের নিয়মাবলি ও শর্তাবলি (Terms & Rules)**\n\n"
            "১. **গোপনীয়তা:** পাসওয়ার্ড, ওটিপি, ক্রেডিট কার্ড বা ব্যক্তিগত পিন কখনো শেয়ার করবেন না।\n"
            "২. **সততা:** একটি অর্ডার কেবল একবারই জমা দেওয়া যাবে। ডুপ্লিকেট বা ভুয়া আইডি জমা দেওয়া শাস্তিযোগ্য অপরাধ।\n"
            "৩. **যাচাইয়ের প্রকৃতি:** সমস্ত অর্ডার ম্যানুয়াল রিভিউ অনুযায়ী অনুমোদিত হয়; গুগল সরাসরি থার্ড-পার্টি অর্ডার ভেরিফাই করে না।\n"
            "৪. **অর্থপ্রদান:** অনুমোদন সাপেক্ষে ২৪-৭২ ঘণ্টার মধ্যে বিকাশ/নগদে ম্যানুয়ালি অর্থ পাঠানো হয়।"
        ),
        "support_text": (
            "📞 **সহায়তা ও যোগাযোগ (Contact Support)**\n\n"
            "যেকোনো প্রশ্ন, অভিযোগ বা তদন্তের জন্য অ্যাডমিন টিমের সাথে যোগাযোগ করুন:\n\n"
            "• টেলিগ্রাম সাপোর্ট: @PlayOrderSupport\n"
            "• হেল্পডেস্ক সময়: প্রতিদিন সকাল ১০টা থেকে রাত ১০টা পর্যন্ত"
        ),

        # --- Order Submission Conversation ---
        "submit_order_intro": (
            "📤 **নতুন অর্ডার জমা দিন (Step 1/4)**\n\n"
            "দয়া করে টার্গেট অ্যাপ্লিকেশনের নাম অথবা প্যাকেজ নাম লিখুন (যেমন: `com.example.app`):"
        ),
        "submit_order_prompt_id": (
            "📝 **গুগল প্লে অর্ডার আইডি (Step 2/4)**\n\n"
            "আপনার গুগল প্লে অর্ডার আইডিটি লিখুন (যেমন: `GPA.1234-5678-9012-34567`):"
        ),
        "submit_order_prompt_desc": (
            "🛍️ **প্রোডাক্ট বিবরণ ও আনুমানিক ক্রয়ের তারিখ (Step 3/4)**\n\n"
            "প্রোডাক্টের নাম বা ইন-অ্যাপ পারচেজের বিবরণ এবং তারিখ লিখুন:"
        ),
        "submit_order_prompt_confirm": (
            "📋 **জমা দেওয়ার পূর্বরূপ (Step 4/4)**\n\n"
            "• প্যাকেজ: `{package}`\n"
            "• অর্ডার আইডি: `{order_id}`\n"
            "• বিবরণ: {desc}\n\n"
            "⚠️ *ঘোষণা:* আমি ঘোষণা করছি যে আমি এই তথ্য জমা দিতে সম্পূর্ণ অনুমোদিত।\n\n"
            "তথ্য নিশ্চিত করে জমা দিতে নিচের বাটনে চাপুন:"
        ),
        "order_submitted_success": (
            "✅ **অর্ডার সফলভাবে জমা হয়েছে!**\n\n"
            "• রেফারেন্স ট্র্যাকিং কোড: `{order_code}`\n"
            "• বর্তমান অবস্থা: ⏳ `PENDING_REVIEW` (পর্যালোচনায় রয়েছে)\n\n"
            "অ্যাডমিন টিম অর্ডারটি যাচাই করার পর আপনাকে ফলাফল জানিয়ে দেওয়া হবে।"
        ),
        "order_duplicate_error": (
            "⛔ **ডুপ্লিকেট অর্ডার শনাক্ত হয়েছে!**\n\n"
            "অর্ডার আইডি `{order_id}` ইতোমধ্যে আমাদের সিস্টেমে পূর্বে জমা দেওয়া হয়েছে। "
            "একই অর্ডার বারবার জমা দেওয়া অনুমোদিত নয়।"
        ),

        # --- Withdrawal Conversation ---
        "withdraw_intro": (
            "💸 **টাকা উত্তোলন ফরম**\n\n"
            "• বর্তমান উপলব্ধ ব্যালান্স: **{available_bdt} টাকা**\n"
            "• ন্যূনতম উত্তোলন সীমা: {min_payout_bdt} টাকা\n\n"
            "দয়া করে আপনার পেমেন্ট মাধ্যম বেছে নিন:"
        ),
        "withdraw_prompt_wallet": (
            "📱 **ওয়ালেট নম্বর প্রবেশ করান**\n\n"
            "আপনার {method} ব্যক্তিগত ওয়ালেট নম্বরটি লিখুন (১১ ডিজিট, যেমন: `01712345678`):"
        ),
        "withdraw_prompt_amount": (
            "💵 **উত্তোলনের পরিমাণ**\n\n"
            "আপনি কত টাকা উত্তোলন করতে চান? (পূর্ণসংখ্যায় লিখুন, যেমন: `500`):"
        ),
        "withdraw_submitted_success": (
            "✅ **উত্তোলনের অনুরোধ সফলভাবে গ্রহণ করা হয়েছে!**\n\n"
            "• পে-আউট কোড: `{payout_code}`\n"
            "• পরিমাণ: **{amount_bdt} টাকা**\n"
            "• মাধ্যম: {method} ({wallet})\n"
            "• অবস্থা: ⏳ `REQUESTED`\n\n"
            "এই পরিমাণ টাকা আপনার ব্যালান্স থেকে নিরাপদে রিজার্ভ করা হয়েছে। "
            "ম্যানুয়ালি টাকা পাঠানোর পর আপনাকে ট্রানজাকশন রেফারেন্স পাঠানো হবে।"
        ),
        "withdraw_error_amount": "❌ উত্তোলনের পরিমাণ ন্যূনতম সীমার কম অথবা উপলব্ধ ব্যালান্সের বেশি।",
        "withdraw_error_wallet": "❌ সঠিক ১১ ডিজিটের বাংলাদেশি মোবাইল নম্বর প্রদান করুন।",

        # --- Admin Dashboard & Actions ---
        "admin_dashboard_text": (
            "🛡️ **অ্যাডমিন কন্ট্রোল সেন্টার (Admin Dashboard)**\n\n"
            "• মোট নিবন্ধিত ইউজার: **{total_users}**\n"
            "• রিভিউয়ের জন্য পেন্ডিং অর্ডার: **{pending_orders}** টি\n"
            "• পেন্ডিং পে-আউট রিকোয়েস্ট: **{pending_payouts}** টি\n"
            "• সিস্টেম মোট প্রদত্ত রিওয়ার্ড: {total_credited_bdt} টাকা\n"
            "• সিস্টেম মোট পরিশোধিত ক্যাশ: {total_paid_bdt} টাকা\n"
            "• মেইনটেন্যান্স মোড: **{maintenance}**"
        ),
        "admin_access_denied": "⛔ দুঃখিত, এই প্যানেলটি শুধুমাত্র অনুমোদিত অ্যাডমিনিস্ট্রেটরদের জন্য সংরক্ষিত।",
        "maintenance_notice": "🚧 **সিস্টেম রক্ষণাবেক্ষণ চলছে**\n\nসাময়িক সময়ের জন্য নতুন অর্ডার জমা ও উত্তোলন বন্ধ রয়েছে। অনুগ্রহ করে কিছুক্ষণ পর আবার চেষ্টা করুন।",

        # --- Generic / System ---
        "empty_list": "📭 এখানে প্রদর্শনের মতো কোনো তথ্য নেই।",
        "action_cancelled": "❌ আপনার চলমান কাজটি বাতিল করা হয়েছে।",
        "error_generic": "⚠️ একটি অপ্রত্যাশিত ত্রুটি ঘটেছে। অনুগ্রহ করে কিছুক্ষণ পর আবার চেষ্টা করুন।",
    },

    "en": {
        # --- Navigation & Common Buttons ---
        "btn_main_menu": "🏠 Main Menu",
        "btn_back": "⬅️ Back",
        "btn_cancel": "❌ Cancel",
        "btn_confirm": "✅ Confirm",
        "btn_refresh": "🔄 Refresh",

        # --- 16 Required User Buttons ---
        "btn_submit_order": "📤 Submit Order",
        "btn_my_orders": "📋 My Orders",
        "btn_my_balance": "💰 My Balance",
        "btn_withdraw": "💸 Withdraw",
        "btn_payment_history": "💳 Payment History",
        "btn_transaction_history": "📜 Transaction History",
        "btn_my_profile": "👤 My Profile",
        "btn_rewards_rates": "🏷️ Rewards & Rates",
        "btn_change_language": "🌐 Language / ভাষা",
        "btn_help_faq": "❓ Help & FAQ",
        "btn_terms_rules": "📜 Terms & Rules",
        "btn_contact_support": "📞 Contact Support",
        "btn_payment_method": "📱 Payment Method",
        "btn_notification_settings": "🔔 Notification Settings",
        "btn_withdrawal_history": "📑 Withdrawal History",
        "btn_refer_earn": "🎁 Refer & Earn",

        # --- Language Switcher ---
        "btn_lang_bn": "বাংলা 🇧🇩",
        "btn_lang_en": "English 🇺🇸 (Current)",
        "select_language": "🌐 Please select your preferred language:\nঅনুগ্রহ করে আপনার পছন্দের ভাষা নির্বাচন করুন:",
        "language_changed": "✅ Language has been successfully set to English.",

        # --- 20 Required Admin Buttons ---
        "btn_admin_dashboard": "📊 Dashboard",
        "btn_admin_review_orders": "🔎 Review Orders",
        "btn_admin_manage_users": "👥 Manage Users",
        "btn_admin_manage_payouts": "💸 Manage Payouts",
        "btn_admin_rates_rewards": "⚙️ Rates & Rewards",
        "btn_admin_reports": "📈 Reports",
        "btn_admin_audit_logs": "📜 Audit Logs",
        "btn_admin_bot_settings": "🛠️ Bot Settings",
        "btn_admin_pending_queue": "⏳ Pending Queue",
        "btn_admin_block_user": "🚫 Block / Unblock",
        "btn_admin_maintenance_mode": "🚧 Maintenance Mode",
        "btn_admin_announcements": "📢 Announcements",
        "btn_admin_seller_stats": "📊 Seller Statistics",
        "btn_admin_export_reports": "📥 Export Reports",
        "btn_admin_broadcast": "📨 Admin Broadcast",
        "btn_admin_support_tickets": "🎫 Support Tickets",
        "btn_admin_disputes": "⚖️ Manage Disputes",
        "btn_admin_verify_user": "🛡️ Verify User",
        "btn_admin_commissions": "💰 Manage Commissions",
        "btn_admin_system_health": "🩺 System Health",
        "btn_admin_exit": "🚪 Exit Admin Panel",

        # --- Welcome & Main Menu ---
        "welcome": (
            "Welcome, {name}! 👋\n\n"
            "Welcome to **PlayOrderBot**. Submit Google Play order information for manual review "
            "and withdraw eligible rewards safely via bKash or Nagad.\n\n"
            "Please select an option from the menu below:"
        ),
        "menu_header": "📋 **Main Menu**\n\nPlease select an option:",

        # --- User Feature Screens ---
        "profile_card": (
            "👤 **My User Profile**\n\n"
            "• Name: {name}\n"
            "• Username: @{username}\n"
            "• Telegram ID: `{telegram_id}`\n"
            "• Account Status: **{status}**\n"
            "• Language: {language}\n"
            "• Default Wallet: {wallet_info}\n"
            "• Notifications: {notifications}\n"
            "• Successful Referrals: {referrals}\n"
            "• Member Since: {created_at}"
        ),
        "balance_card": (
            "💰 **Account Financial Balance**\n\n"
            "• Available Balance: **{available_bdt} BDT**\n"
            "• Under Review / Reserved: {reserved_bdt} BDT\n"
            "• Lifetime Credited: {lifetime_credited_bdt} BDT\n"
            "• Lifetime Paid: {lifetime_paid_bdt} BDT\n\n"
            "ℹ️ *Minimum Withdrawal Threshold:* {min_payout_bdt} BDT"
        ),
        "rewards_rates_card": (
            "🏷️ **Reward & Exchange Rate Policy**\n\n"
            "• Reward per Approved Order: **{reward_bdt} BDT**\n"
            "• Minimum Payout Amount: **{min_payout_bdt} BDT**\n"
            "• Indicative Rate: 1 USD ≈ {usd_rate} BDT\n"
            "• Processing Fee: {commission}%\n\n"
            "⚠️ *Notice:* Rewards apply strictly to legitimate, manually approved submissions. "
            "Submitting fraudulent or fabricated orders results in permanent account suspension."
        ),
        "refer_earn_card": (
            "🎁 **Refer & Earn Program**\n\n"
            "Invite friends to use PlayOrderBot and earn extra rewards!\n\n"
            "🔗 **Your Unique Referral Link:**\n`{referral_link}`\n\n"
            "• Friends Invited: **{referrals_count}**\n"
            "• Referral rewards are awarded after your referral's first approved order."
        ),
        "payment_method_card": (
            "📱 **Payment Method Settings**\n\n"
            "Configure your primary mobile wallet for manual payout disbursements:\n\n"
            "• Provider: **{method}**\n"
            "• Wallet Number: `{wallet_number}`\n\n"
            "Click below to change your saved details:"
        ),
        "notification_settings_card": (
            "🔔 **Notification Preferences**\n\n"
            "Manage your alerts for order review decisions and payment disbursements:\n\n"
            "• Current Status: **{status}**"
        ),
        "help_faq_text": (
            "❓ **Help & Frequently Asked Questions (FAQ)**\n\n"
            "**1. How do I submit an order?**\n"
            "Tap 'Submit Order' from the Main Menu, provide the application package, Google Play Order ID, and description.\n\n"
            "**2. When is my reward credited?**\n"
            "After manual administrative inspection, approved orders immediately credit your ledger balance.\n\n"
            "**3. How do I receive my payment?**\n"
            "Once your balance reaches the minimum threshold, tap 'Withdraw' to request a payout via bKash or Nagad."
        ),
        "terms_rules_text": (
            "📜 **Terms, Privacy & Operating Rules**\n\n"
            "1. **Privacy:** Never share Google account passwords, OTPs, or payment card details.\n"
            "2. **Integrity:** Duplicate orders across any user are strictly rejected. Submitting fake orders leads to bans.\n"
            "3. **Verification Scope:** All submissions undergo manual review; Google does not provide universal third-party verification.\n"
            "4. **Disbursements:** Approved payouts are sent manually within 24 to 72 business hours."
        ),
        "support_text": (
            "📞 **Contact Support & Assistance**\n\n"
            "For inquiries, order investigations, or dispute assistance, contact the support team:\n\n"
            "• Telegram Support: @PlayOrderSupport\n"
            "• Operating Hours: 10:00 AM - 10:00 PM (Daily)"
        ),

        # --- Order Submission Conversation ---
        "submit_order_intro": (
            "📤 **Submit Order for Review (Step 1/4)**\n\n"
            "Please enter the target application name or package ID (e.g., `com.example.app`):"
        ),
        "submit_order_prompt_id": (
            "📝 **Google Play Order ID (Step 2/4)**\n\n"
            "Enter your Google Play Order ID (e.g., `GPA.1234-5678-9012-34567`):"
        ),
        "submit_order_prompt_desc": (
            "🛍️ **Product Description & Purchase Date (Step 3/4)**\n\n"
            "Enter the product name, in-app item description, and approximate purchase date:"
        ),
        "submit_order_prompt_confirm": (
            "📋 **Submission Summary (Step 4/4)**\n\n"
            "• Package: `{package}`\n"
            "• Order ID: `{order_id}`\n"
            "• Details: {desc}\n\n"
            "⚠️ *Declaration:* I declare that I am authorized to submit this order information for review.\n\n"
            "Click below to confirm and submit:"
        ),
        "order_submitted_success": (
            "✅ **Order Submitted Successfully!**\n\n"
            "• Tracking Code: `{order_code}`\n"
            "• Current Status: ⏳ `PENDING_REVIEW`\n\n"
            "Our administrative team will review your submission shortly."
        ),
        "order_duplicate_error": (
            "⛔ **Duplicate Order Detected!**\n\n"
            "Order ID `{order_id}` has already been submitted in the system. "
            "Duplicate submissions are strictly prohibited."
        ),

        # --- Withdrawal Conversation ---
        "withdraw_intro": (
            "💸 **Withdrawal Request Form**\n\n"
            "• Available Balance: **{available_bdt} BDT**\n"
            "• Minimum Threshold: {min_payout_bdt} BDT\n\n"
            "Please select your withdrawal payout method:"
        ),
        "withdraw_prompt_wallet": (
            "📱 **Enter Wallet Number**\n\n"
            "Enter your {method} personal mobile wallet number (11 digits, e.g., `01712345678`):"
        ),
        "withdraw_prompt_amount": (
            "💵 **Withdrawal Amount**\n\n"
            "Enter the amount in BDT you wish to withdraw (whole integer, e.g., `500`):"
        ),
        "withdraw_submitted_success": (
            "✅ **Withdrawal Request Received!**\n\n"
            "• Payout Code: `{payout_code}`\n"
            "• Amount: **{amount_bdt} BDT**\n"
            "• Method: {method} ({wallet})\n"
            "• Status: ⏳ `REQUESTED`\n\n"
            "This amount has been reserved from your available balance. "
            "You will receive a notification once the manual payment is disbursed."
        ),
        "withdraw_error_amount": "❌ The withdrawal amount is below the minimum threshold or exceeds your available balance.",
        "withdraw_error_wallet": "❌ Please enter a valid 11-digit Bangladeshi mobile number.",

        # --- Admin Dashboard & Actions ---
        "admin_dashboard_text": (
            "🛡️ **Admin Control Center**\n\n"
            "• Total Registered Users: **{total_users}**\n"
            "• Pending Order Reviews: **{pending_orders}**\n"
            "• Pending Payout Requests: **{pending_payouts}**\n"
            "• Total Lifetime Rewards Credited: {total_credited_bdt} BDT\n"
            "• Total Payouts Disbursed: {total_paid_bdt} BDT\n"
            "• Maintenance Mode: **{maintenance}**"
        ),
        "admin_access_denied": "⛔ Access denied. This panel is strictly restricted to authorized administrators.",
        "maintenance_notice": "🚧 **System Maintenance in Progress**\n\nNew order submissions and withdrawal requests are temporarily paused. Please try again shortly.",

        # --- Generic / System ---
        "empty_list": "📭 No records found.",
        "action_cancelled": "❌ The active action has been cancelled.",
        "error_generic": "⚠️ An unexpected error occurred. Please try again shortly.",
    },
}


def get_message(key: str, lang: str = "bn", **kwargs: Any) -> str:
    """Retrieve localized message string with safe fallback and interpolation."""
    lang_code = lang if lang in MESSAGES else "bn"
    lang_dict = MESSAGES.get(lang_code, MESSAGES["bn"])

    template = lang_dict.get(key)
    if template is None:
        fallback_lang = "en" if lang_code == "bn" else "bn"
        template = MESSAGES.get(fallback_lang, {}).get(key, f"[{key}]")

    if kwargs:
        try:
            return template.format(**kwargs)
        except Exception:
            return template

    return template
