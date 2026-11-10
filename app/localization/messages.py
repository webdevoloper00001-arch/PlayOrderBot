"""
Multilingual (10 Languages) localization strings for PlayOrderBot.

Supported languages:
- bn: Bengali (বাংলা)
- en: English
- hi: Hindi (हिन्दी)
- ar: Arabic (العربية)
- ur: Urdu (اردو)
- es: Spanish (Español)
- fr: French (Français)
- pt: Portuguese (Português)
- ru: Russian (Русский)
- zh: Simplified Chinese (简体中文)
"""

from typing import Any, Dict

SUPPORTED_LANGUAGES = ["bn", "en", "hi", "ar", "ur", "es", "fr", "pt", "ru", "zh"]

MESSAGES: Dict[str, Dict[str, str]] = {
    # =========================================================================
    # BENGALI (বাংলা)
    # =========================================================================
    "bn": {
        "btn_main_menu": "🏠 প্রধান মেনু",
        "btn_back": "⬅️ পেছনে যান",
        "btn_cancel": "❌ বাতিল করুন",
        "btn_confirm": "✅ নিশ্চিত করুন",
        "btn_refresh": "🔄 রিফ্রেশ",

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
        "btn_history": "📜 ইতিহাস",
        "btn_contact_admin": "📞 অ্যাডমিন যোগাযোগ",
        "btn_help_rules": "ℹ️ সাহায্য ও নিয়মাবলি",
        "btn_withdraw_methods": "💳 উত্তোলন মাধ্যম",

        "onboarding_welcome": (
            "👋 **PlayOrderBot-এ আপনাকে স্বাগতম!**\n\n"
            "অনুগ্রহ করে এগিয়ে যেতে আপনার পছন্দের ভাষা নির্বাচন করুন:\n"
            "Please select your preferred language to continue:"
        ),
        "select_language": "🌐 অনুগ্রহ করে আপনার পছন্দের ভাষা নির্বাচন করুন:\nPlease select your preferred language:",
        "language_changed": "✅ ভাষা সফলভাবে বাংলায় পরিবর্তন করা হয়েছে।",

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

        "welcome": (
            "স্বাগতম, {name}! 👋\n\n"
            "**PlayOrderBot**-এ আপনাকে স্বাগতম। এখানে আপনি গুগল প্লে অর্ডারের তথ্য পর্যালোচনার জন্য "
            "নিরাপদে জমা দিতে পারেন এবং অনুমোদিত রিওয়ার্ড বিকাশ বা নগদে উত্তোলন করতে পারেন।\n\n"
            "নিচের মেনু থেকে আপনার কাঙ্ক্ষিত অপশন বেছে নিন:"
        ),
        "menu_header": "📋 **প্রধান মেনু (Main Menu)**\n\nদয়া করে একটি অপশন নির্বাচন করুন:",

        "profile_card": (
            "👤 {user_full_name}\n\n"
            "🆔 টেলিগ্রাম আইডি (Telegram ID): `{telegram_id}`\n\n"
            "ইউজারনেম (Username): {username_display}\n\n"
            "💱 **Rates (রেট সমূহ):**\n\n"
            "- GPC: {gpc_rate} BDT\n"
            "- Coupon: {coupon_rate} BDT\n"
            "- প্রতি ১ ইউনিট (Per 1 unit)\n\n"
            "✅ **Available (উপলব্ধ ব্যালান্স):**\n\n"
            "- GPC: `{available_gpc}`\n"
            "- Coupon: `{available_coupon}`\n"
            "- Total (সর্বমোট): `{total_available_bdt}` BDT\n\n"
            "Use Withdraw Balance option from menu to get payment.\n\n"
            "↩️ **Refunded (deducted after a refund) / রিফান্ডকৃত:**\n\n"
            "- GPC: `{refunded_gpc}`\n"
            "- Coupon: `{refunded_coupon}`\n\n"
            "💳 **Payment methods (পেমেন্ট মাধ্যম):**\n\n"
            "**Binance ⭐ Preferred**\n\n"
            "💱 User will get {binance_rate} BDT from His Pending Payment for 1 USDT.\n\n"
            "UID: {binance_uid_display}\n\n"
            "Username: {binance_username_display}"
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
        "history_menu_text": (
            "📜 **ইতিহাস হাব (History)**\n\n"
            "আপনি কোন হিস্ট্রি দেখতে চান তা নিচের অপশন থেকে নির্বাচন করুন:"
        ),
        "help_rules_menu_text": (
            "ℹ️ **সাহায্য ও প্ল্যাটফর্ম নিয়মাবলি (Help & Rules)**\n\n"
            "সহায়তা পেতে বা প্ল্যাটফর্মের নিয়মাবলি জানতে নিচের অপশনটি বেছে নিন:"
        ),
        "withdraw_methods_info": (
            "💳 **সমর্থিত উত্তোলন মাধ্যম সমূহ (Withdrawal Methods)**\n\n"
            "PlayOrderBot-এ অনুমোদিত ব্যালান্স উত্তোলনের জন্য নিচের ৪টি মাধ্যম সমর্থিত:\n\n"
            "১. **বিকাশ (bKash) 📱**\n"
            "• প্রয়োজনীয় তথ্য: ১১ ডিজিটের পার্সোনাল বিকাশ মোবাইল নম্বর (যেমন: `01XXXXXXXXX`)।\n"
            "• অ্যাকাউন্টের ধরন: শুধুমাত্র পার্সোনাল অ্যাকাউন্ট (এজেন্ট বা মার্চেন্ট নম্বর সমর্থিত নয়)।\n"
            "• মুদ্রা: BDT (বাংলাদেশি টাকা)।\n\n"
            "২. **নগদ (Nagad) 📱**\n"
            "• প্রয়োজনীয় তথ্য: ১১ ডিজিটের পার্সোনাল নগদ মোবাইল নম্বর (যেমন: `01XXXXXXXXX`)।\n"
            "• অ্যাকাউন্টের ধরন: শুধুমাত্র পার্সোনাল অ্যাকাউন্ট (এজেন্ট বা মার্চেন্ট নম্বর সমর্থিত নয়)।\n"
            "• মুদ্রা: BDT (বাংলাদেশি টাকা)।\n\n"
            "৩. **Binance UID ⭐ প্রিফার্ড**\n"
            "• প্রয়োজনীয় তথ্য: বাইন্যান্সের নিউমেরিক ইউজার আইডি (UID) এবং বাইন্যান্স ইউজারনেম।\n"
            "• উত্তোলনের নিয়ম: পেন্ডিং পেমেন্ট থেকে প্রতি ১ USDT এর জন্য ১২৯ BDT হিসাবে প্রদান।\n"
            "• সুবিধা: বাইন্যান্স পে-এর মাধ্যমে দ্রুত ও জিরো ফি-তে সরাসরি ট্রান্সফার।\n\n"
            "৪. **USDT BEP20 💎 (BNB Smart Chain)**\n"
            "• প্রয়োজনীয় তথ্য: BEP20 সাপোর্টেড USDT ডিপোজিট ওয়ালেট অ্যাড্রেস (`0x...` দিয়ে শুরু)।\n"
            "• ⚠️ **জরুরি নেটওয়ার্ক সতর্কতা (STRICT NETWORK REQUIREMENT):**\n"
            "  - নেটওয়ার্ক: **শুধুমাত্র BEP20 (BNB Smart Chain / BSC)** সমর্থিত।\n"
            "  - **TRC20 (Tron) বা ERC20 (Ethereum) কোনোভাবেই সমর্থিত নয়।**\n"
            "  - ভুল নেটওয়ার্কের (TRC20 বা ERC20) অ্যাড্রেস প্রদান করলে তহবিল স্থায়ীভাবে নষ্ট হয়ে যাবে এবং কোনোভাবেই উদ্ধার করা সম্ভব হবে না।\n\n"
            "ℹ️ *বিশেষ দ্রষ্টব্য: এটি শুধুমাত্র তথ্য প্রদর্শনের জন্য। ব্যালান্স উত্তোলনের জন্য প্রধান মেনু থেকে **টাকা উত্তোলন (Withdraw)** বাটন ব্যবহার করুন।*"
        ),

        "submit_order_intro": (
            "📤 **নতুন অর্ডার জমা দিন (Step 1/4)**\n\n"
            "দয়া করে টার্গেট অ্যাপ্লিকেশনের নাম অথবা প্যাকেজ নাম লিখুন (যেমন: `com.example.app`):"
        ),
        "submit_order_prompt_id": (
            "📝 **গুগল প্লে অর্ডার আইডি প্রদান করুন**\n\n"
            "আপনার গুগল প্লে অর্ডার আইডিটি লিখুন (যেমন: `GPA.1234-5678-9012-34567`):"
        ),
        "submit_order_invalid_id": (
            "❌ **অকার্যকর অর্ডার আইডি ফরম্যাট!**\n\n"
            "অনুগ্রহ করে সঠিক গুগল প্লে অর্ডার আইডি ফরম্যাটে লিখুন (যেমন: `GPA.1234-5678-9012-34567`):"
        ),
        "submit_order_confirm_prompt": (
            "📋 **অর্ডার জমা দেওয়ার পূর্বরূপ**\n\n"
            "• অর্ডার আইডি: `{order_id}`\n\n"
            "স্বয়ংক্রিয়ভাবে গুগল প্লে থেকে যাচাই ও জমা দিতে নিচের **নিশ্চিত করুন** বোতামে চাপুন:"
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
        "btn_skip": "⏭️ Skip",
        "submit_order_prompt_sku": (
            "🏷️ **Product SKU / Product ID**\n\n"
            "Enter the in-app product SKU/ID configured in Google Play Console (e.g. `toolkit_pro_lifetime`):"
        ),
        "submit_order_prompt_token": (
            "🔑 **Google Play Purchase Token**\n\n"
            "Enter the Google Play Purchase Token for instant automated verification.\n"
            "To submit for manual administrative review, tap the **Skip** button below:"
        ),
        "order_verified_success": (
            "🎉 **Purchase Successfully Verified & Approved!**\n\n"
            "• Order Tracking Code: `{order_code}`\n"
            "• Verification: ✅ `GOOGLE_API_CONFIRMED`\n"
            "• Reward Credited: **{reward_bdt} BDT** (Added to your balance)\n\n"
            "Purchase was authoritatively confirmed by official Google Play Developer API."
        ),
        "order_rejected_api": (
            "❌ **Verification Failed**\n\n"
            "Google Play Developer API reported this purchase token as invalid or canceled. "
            "The submission has been rejected and no reward was credited."
        ),
        "order_pending_api": (
            "⏳ **Purchase is Pending**\n\n"
            "Google Play reported that this purchase payment has not finalized yet. "
            "Your order is securely saved and will be processed once finalized."
        ),
        "order_duplicate_token_error": (
            "⛔ **Used Purchase Token Detected!**\n\n"
            "This Google Play Purchase Token has already been redeemed in our system. "
            "Replaying or reusing tokens is strictly prohibited."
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

        "empty_list": "📭 এখানে প্রদর্শনের মতো কোনো তথ্য নেই।",
        "action_cancelled": "❌ আপনার চলমান কাজটি বাতিল করা হয়েছে।",
        "error_generic": "⚠️ একটি অপ্রত্যাশিত ত্রুটি ঘটেছে। অনুগ্রহ করে কিছুক্ষণ পর আবার চেষ্টা করুন।",
    },

    # =========================================================================
    # ENGLISH
    # =========================================================================
    "en": {
        "btn_main_menu": "🏠 Main Menu",
        "btn_back": "⬅️ Back",
        "btn_cancel": "❌ Cancel",
        "btn_confirm": "✅ Confirm",
        "btn_refresh": "🔄 Refresh",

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
        "btn_history": "📜 History",
        "btn_contact_admin": "📞 Contact Admin",
        "btn_help_rules": "ℹ️ Help & Rules",
        "btn_withdraw_methods": "💳 Withdraw Methods",

        "onboarding_welcome": (
            "👋 **Welcome to PlayOrderBot!**\n\n"
            "Please select your preferred language to continue:\n"
            "অনুগ্রহ করে এগিয়ে যেতে আপনার পছন্দের ভাষা নির্বাচন করুন:"
        ),
        "select_language": "🌐 Please select your preferred language:\nঅনুগ্রহ করে আপনার পছন্দের ভাষা নির্বাচন করুন:",
        "language_changed": "✅ Language has been successfully set to English.",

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

        "welcome": (
            "Welcome, {name}! 👋\n\n"
            "Welcome to **PlayOrderBot**. Submit Google Play order information for manual review "
            "and withdraw eligible rewards safely via bKash or Nagad.\n\n"
            "Please select an option from the menu below:"
        ),
        "menu_header": "📋 **Main Menu**\n\nPlease select an option:",

        "profile_card": (
            "👤 {user_full_name}\n\n"
            "🆔 Telegram ID: `{telegram_id}`\n\n"
            "Username: {username_display}\n\n"
            "💱 **Rates:**\n\n"
            "- GPC: {gpc_rate} BDT\n"
            "- Coupon: {coupon_rate} BDT\n"
            "- Per 1 unit\n\n"
            "✅ **Available:**\n\n"
            "- GPC: `{available_gpc}`\n"
            "- Coupon: `{available_coupon}`\n"
            "- Total: `{total_available_bdt}` BDT\n\n"
            "Use Withdraw Balance option from menu to get payment.\n\n"
            "↩️ **Refunded (deducted after a refund):**\n\n"
            "- GPC: `{refunded_gpc}`\n"
            "- Coupon: `{refunded_coupon}`\n\n"
            "💳 **Payment methods:**\n\n"
            "**Binance ⭐ Preferred**\n\n"
            "💱 User will get {binance_rate} BDT from His Pending Payment for 1 USDT.\n\n"
            "UID: {binance_uid_display}\n\n"
            "Username: {binance_username_display}"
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
        "history_menu_text": (
            "📜 **History Hub**\n\n"
            "Please select which history you would like to view:"
        ),
        "help_rules_menu_text": (
            "ℹ️ **Help & Operating Rules**\n\n"
            "Please select an option below to view FAQs or operational terms:"
        ),
        "withdraw_methods_info": (
            "💳 **Supported Withdrawal Methods**\n\n"
            "PlayOrderBot supports 4 payout methods for disbursing approved user earnings:\n\n"
            "1. **bKash 📱**\n"
            "• Required Information: 11-digit Personal bKash mobile number (e.g., `01XXXXXXXXX`).\n"
            "• Account Type: Personal account only (Agent or Merchant numbers are not supported).\n"
            "• Currency: BDT.\n\n"
            "2. **Nagad 📱**\n"
            "• Required Information: 11-digit Personal Nagad mobile number (e.g., `01XXXXXXXXX`).\n"
            "• Account Type: Personal account only (Agent or Merchant numbers are not supported).\n"
            "• Currency: BDT.\n\n"
            "3. **Binance UID ⭐ Preferred**\n"
            "• Required Information: Binance Numeric User ID (UID) and Binance account username.\n"
            "• Payout Rule: Disbursed at 129 BDT per 1 USDT from pending payment balance.\n"
            "• Advantage: Instant, zero-fee direct internal Binance transfer.\n\n"
            "4. **USDT BEP20 💎 (BNB Smart Chain)**\n"
            "• Required Information: Valid BEP20-compatible USDT deposit address (starts with `0x...`).\n"
            "• ⚠️ **CRITICAL NETWORK REQUIREMENT:**\n"
            "  - Supported Network: **BEP20 (BNB Smart Chain / BSC) ONLY**.\n"
            "  - **TRC20 (Tron) and ERC20 (Ethereum) are STRICTLY NOT SUPPORTED.**\n"
            "  - Submitting a TRC20 or ERC20 address will result in irreversible transaction failure and permanent loss of funds.\n\n"
            "ℹ️ *Note: This screen is for informational purposes only. To submit a withdrawal request, please use the **Withdraw** option from the Main Menu.*"
        ),

        "submit_order_intro": (
            "📤 **Submit Order for Review (Step 1/4)**\n\n"
            "Please enter the target application name or package ID (e.g., `com.example.app`):"
        ),
        "submit_order_prompt_id": (
            "📝 **Enter Google Play Order ID**\n\n"
            "Please enter your Google Play Order ID (e.g., `GPA.1234-5678-9012-34567`):"
        ),
        "submit_order_invalid_id": (
            "❌ **Invalid Order ID Format!**\n\n"
            "Please enter a valid Google Play Order ID (e.g., `GPA.1234-5678-9012-34567`):"
        ),
        "submit_order_confirm_prompt": (
            "📋 **Order Submission Summary**\n\n"
            "• Order ID: `{order_id}`\n\n"
            "Click **Confirm** below to auto-verify and submit your order:"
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
        "btn_skip": "⏭️ Skip",
        "submit_order_prompt_sku": (
            "🏷️ **Product SKU / Product ID**\n\n"
            "Enter the in-app product SKU/ID configured in Google Play Console (e.g. `toolkit_pro_lifetime`):"
        ),
        "submit_order_prompt_token": (
            "🔑 **Google Play Purchase Token**\n\n"
            "Enter the Google Play Purchase Token for instant automated verification.\n"
            "To submit for manual administrative review, tap the **Skip** button below:"
        ),
        "order_verified_success": (
            "🎉 **Purchase Successfully Verified & Approved!**\n\n"
            "• Order Tracking Code: `{order_code}`\n"
            "• Verification: ✅ `GOOGLE_API_CONFIRMED`\n"
            "• Reward Credited: **{reward_bdt} BDT** (Added to your balance)\n\n"
            "Purchase was authoritatively confirmed by official Google Play Developer API."
        ),
        "order_rejected_api": (
            "❌ **Verification Failed**\n\n"
            "Google Play Developer API reported this purchase token as invalid or canceled. "
            "The submission has been rejected and no reward was credited."
        ),
        "order_pending_api": (
            "⏳ **Purchase is Pending**\n\n"
            "Google Play reported that this purchase payment has not finalized yet. "
            "Your order is securely saved and will be processed once finalized."
        ),
        "order_duplicate_token_error": (
            "⛔ **Used Purchase Token Detected!**\n\n"
            "This Google Play Purchase Token has already been redeemed in our system. "
            "Replaying or reusing tokens is strictly prohibited."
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

        "empty_list": "📭 No records found.",
        "action_cancelled": "❌ The active action has been cancelled.",
        "error_generic": "⚠️ An unexpected error occurred. Please try again shortly.",
    },

    # =========================================================================
    # SIMPLIFIED CHINESE (简体中文) - Fully Translated
    # =========================================================================
    "zh": {
        "btn_main_menu": "🏠 主菜单",
        "btn_back": "⬅️ 返回",
        "btn_cancel": "❌ 取消",
        "btn_confirm": "✅ 确认",
        "btn_refresh": "🔄 刷新",

        "btn_submit_order": "📤 提交订单",
        "btn_my_orders": "📋 我的订单",
        "btn_my_balance": "💰 我的余额",
        "btn_withdraw": "💸 申请提现",
        "btn_payment_history": "💳 付款历史",
        "btn_transaction_history": "📜 交易明细",
        "btn_my_profile": "👤 个人资料",
        "btn_rewards_rates": "🏷️ 奖励与汇率",
        "btn_change_language": "🌐 切换语言",
        "btn_help_faq": "❓ 帮助与问答",
        "btn_terms_rules": "📜 条款与规则",
        "btn_contact_support": "📞 联系客服",
        "btn_payment_method": "📱 收款方式",
        "btn_notification_settings": "🔔 通知设置",
        "btn_withdrawal_history": "📑 提现记录",
        "btn_refer_earn": "🎁 邀请返利",
        "btn_history": "📜 历史记录",
        "btn_contact_admin": "📞 联系管理员",
        "btn_help_rules": "ℹ️ 帮助与规则",
        "btn_withdraw_methods": "💳 提现方式",

        "onboarding_welcome": (
            "👋 **欢迎使用 PlayOrderBot！**\n\n"
            "请选择您的首选语言以继续：\n"
            "Please select your preferred language to continue:"
        ),
        "select_language": "🌐 请选择您的首选语言 / Please select your preferred language:",
        "language_changed": "✅ 语言已成功设置为简体中文。",

        "btn_admin_dashboard": "📊 控制面板",
        "btn_admin_review_orders": "🔎 审核订单",
        "btn_admin_manage_users": "👥 用户管理",
        "btn_admin_manage_payouts": "💸 提现管理",
        "btn_admin_rates_rewards": "⚙️ 费率与奖励",
        "btn_admin_reports": "📈 数据报表",
        "btn_admin_audit_logs": "📜 审计日志",
        "btn_admin_bot_settings": "🛠️ 系统设置",
        "btn_admin_pending_queue": "⏳ 待办队列",
        "btn_admin_block_user": "🚫 封禁/解封",
        "btn_admin_maintenance_mode": "🚧 维护模式",
        "btn_admin_announcements": "📢 发布公告",
        "btn_admin_seller_stats": "📊 卖家统计",
        "btn_admin_export_reports": "📥 导出报表",
        "btn_admin_broadcast": "📨 全员广播",
        "btn_admin_support_tickets": "🎫 客服工单",
        "btn_admin_disputes": "⚖️ 申诉处理",
        "btn_admin_verify_user": "🛡️ 认证用户",
        "btn_admin_commissions": "💰 手续费管理",
        "btn_admin_system_health": "🩺 系统健康",
        "btn_admin_exit": "🚪 退出管理后台",

        "welcome": (
            "欢迎，{name}！👋\n\n"
            "欢迎使用 **PlayOrderBot**。您可以在此安全提交 Google Play 订单以供人工审核，"
            "并通过 bKash 或 Nagad 安全提取已批准的奖励。\n\n"
            "请从下方菜单中选择所需选项："
        ),
        "menu_header": "📋 **主菜单 (Main Menu)**\n\n请选择一个选项：",

        "profile_card": (
            "👤 {user_full_name}\n\n"
            "🆔 Telegram ID: `{telegram_id}`\n\n"
            "Username: {username_display}\n\n"
            "💱 **Rates (汇率):**\n\n"
            "- GPC: {gpc_rate} BDT\n"
            "- Coupon: {coupon_rate} BDT\n"
            "- 每 1 单位 (Per 1 unit)\n\n"
            "✅ **Available (可用余额):**\n\n"
            "- GPC: `{available_gpc}`\n"
            "- Coupon: `{available_coupon}`\n"
            "- Total: `{total_available_bdt}` BDT\n\n"
            "Use Withdraw Balance option from menu to get payment.\n\n"
            "↩️ **Refunded (deducted after a refund):**\n\n"
            "- GPC: `{refunded_gpc}`\n"
            "- Coupon: `{refunded_coupon}`\n\n"
            "💳 **Payment methods (支付方式):**\n\n"
            "**Binance ⭐ Preferred**\n\n"
            "💱 User will get {binance_rate} BDT from His Pending Payment for 1 USDT.\n\n"
            "UID: {binance_uid_display}\n\n"
            "Username: {binance_username_display}"
        ),
        "balance_card": (
            "💰 **账户资金余额**\n\n"
            "• 可用余额：**{available_bdt} BDT**\n"
            "• 审核中冻结：{reserved_bdt} BDT\n"
            "• 累计已获奖励：{lifetime_credited_bdt} BDT\n"
            "• 累计已提取金额：{lifetime_paid_bdt} BDT\n\n"
            "ℹ️ *最低提现门槛：* {min_payout_bdt} BDT"
        ),
        "rewards_rates_card": (
            "🏷️ **奖励与汇率政策**\n\n"
            "• 每笔审核通过订单奖励：**{reward_bdt} BDT**\n"
            "• 最低提现金额：**{min_payout_bdt} BDT**\n"
            "• 参考汇率：1 USD ≈ {usd_rate} BDT\n"
            "• 手续费率：{commission}%\n\n"
            "⚠️ *声明：* 奖励仅适用于合法且人工审核通过的订单。提交虚假或重复数据将导致账户永久封禁。"
        ),
        "refer_earn_card": (
            "🎁 **邀请与返利计划 (Refer & Earn)**\n\n"
            "邀请好友使用 PlayOrderBot，赚取丰厚奖励！\n\n"
            "🔗 **您的专属邀请链接：**\n`{referral_link}`\n\n"
            "• 已邀请好友数：**{referrals_count} 人**\n"
            "• 好友首笔订单审核通过后，返利将自动计入账户。"
        ),
        "payment_method_card": (
            "📱 **收款钱包设置**\n\n"
            "配置用于提现打款的个人移动钱包：\n\n"
            "• 当前钱包渠道：**{method}**\n"
            "• 钱包账号：`{wallet_number}`\n\n"
            "点击下方按钮进行修改："
        ),
        "notification_settings_card": (
            "🔔 **通知偏好设置**\n\n"
            "管理您的订单审核状态与打款通知提醒：\n\n"
            "• 当前状态：**{status}**"
        ),
        "help_faq_text": (
            "❓ **帮助与常见问题 (FAQ)**\n\n"
            "**1. 如何提交订单？**\n"
            "在主菜单中点击“提交订单”，输入应用包名、Google Play 订单号及购买说明。\n\n"
            "**2. 奖励何时到账？**\n"
            "管理员将在工作时间内人工审核订单，审核通过后奖励立即计入您的余额。\n\n"
            "**3. 如何提现？**\n"
            "当可用余额达到最低提现门槛后，点击“申请提现”选择 bKash 或 Nagad 申请打款。"
        ),
        "terms_rules_text": (
            "📜 **服务条款与操作规则**\n\n"
            "1. **隐私安全：** 切勿透露您的 Google 密码、验证码或银行卡信息。\n"
            "2. **真实诚信：** 每笔订单仅限提交一次。严禁提交虚假或重复订单号。\n"
            "3. **核验性质：** 所有订单均由管理员根据政策人工核验；不代表 Google 官方确认。\n"
            "4. **款项发放：** 提现申请通过后，将在 24 至 72 小时内转账。"
        ),
        "support_text": (
            "📞 **客服支持与咨询**\n\n"
            "如有任何问题或需要协助，请联系官方客服团队：\n\n"
            "• Telegram 客服：@PlayOrderSupport\n"
            "• 工作时间：每日 10:00 - 22:00"
        ),

        "submit_order_intro": (
            "📤 **提交订单审核 (第 1/4 步)**\n\n"
            "请输入目标应用名称或包名（例如：`com.example.app`）："
        ),
        "submit_order_prompt_id": (
            "📝 **Google Play 订单号 (第 2/4 步)**\n\n"
            "请输入您的 Google Play 订单号（例如：`GPA.1234-5678-9012-34567`）："
        ),
        "submit_order_prompt_desc": (
            "🛍️ **商品说明与购买日期 (第 3/4 步)**\n\n"
            "请输入商品名称、内购道具说明及大致购买日期："
        ),
        "submit_order_prompt_confirm": (
            "📋 **提交确认 (第 4/4 步)**\n\n"
            "• 应用包名：`{package}`\n"
            "• 订单号：`{order_id}`\n"
            "• 详情：{desc}\n\n"
            "⚠️ *声明：* 本人保证具备提交此订单信息之合法授权。\n\n"
            "请点击下方按钮确认提交："
        ),
        "btn_skip": "⏭️ Skip",
        "submit_order_prompt_sku": (
            "🏷️ **Product SKU / Product ID**\n\n"
            "Enter the in-app product SKU/ID configured in Google Play Console (e.g. `toolkit_pro_lifetime`):"
        ),
        "submit_order_prompt_token": (
            "🔑 **Google Play Purchase Token**\n\n"
            "Enter the Google Play Purchase Token for instant automated verification.\n"
            "To submit for manual administrative review, tap the **Skip** button below:"
        ),
        "order_verified_success": (
            "🎉 **Purchase Successfully Verified & Approved!**\n\n"
            "• Order Tracking Code: `{order_code}`\n"
            "• Verification: ✅ `GOOGLE_API_CONFIRMED`\n"
            "• Reward Credited: **{reward_bdt} BDT** (Added to your balance)\n\n"
            "Purchase was authoritatively confirmed by official Google Play Developer API."
        ),
        "order_rejected_api": (
            "❌ **Verification Failed**\n\n"
            "Google Play Developer API reported this purchase token as invalid or canceled. "
            "The submission has been rejected and no reward was credited."
        ),
        "order_pending_api": (
            "⏳ **Purchase is Pending**\n\n"
            "Google Play reported that this purchase payment has not finalized yet. "
            "Your order is securely saved and will be processed once finalized."
        ),
        "order_duplicate_token_error": (
            "⛔ **Used Purchase Token Detected!**\n\n"
            "This Google Play Purchase Token has already been redeemed in our system. "
            "Replaying or reusing tokens is strictly prohibited."
        ),
        "order_submitted_success": (
            "✅ **订单提交成功！**\n\n"
            "• 追踪编号：`{order_code}`\n"
            "• 当前状态：⏳ `PENDING_REVIEW`（审核中）\n\n"
            "管理员审核完成后将向您发送通知。"
        ),
        "order_duplicate_error": (
            "⛔ **检测到重复订单！**\n\n"
            "订单号 `{order_id}` 已在系统中存在，请勿重复提交。"
        ),

        "withdraw_intro": (
            "💸 **提现申请表**\n\n"
            "• 可用余额：**{available_bdt} BDT**\n"
            "• 最低提现金额：{min_payout_bdt} BDT\n\n"
            "请选择您的提现收款渠道："
        ),
        "withdraw_prompt_wallet": (
            "📱 **输入收款账号**\n\n"
            "请输入您的 {method} 钱包手机号（11位数字，例如：`01712345678`）："
        ),
        "withdraw_prompt_amount": (
            "💵 **提现金额**\n\n"
            "请输入您要提现的整数金额（例如：`500`）："
        ),
        "withdraw_submitted_success": (
            "✅ **提现申请已受理！**\n\n"
            "• 提现单号：`{payout_code}`\n"
            "• 金额：**{amount_bdt} BDT**\n"
            "• 渠道：{method}（{wallet}）\n"
            "• 状态：⏳ `REQUESTED`（待打款）\n\n"
            "该金额已安全冻结。人工转账完成后将向您发送流水号。"
        ),
        "withdraw_error_amount": "❌ 提现金额低于最低限制或超过可用余额。",
        "withdraw_error_wallet": "❌ 请输入有效的 11 位孟加拉手机号码。",

        "admin_dashboard_text": (
            "🛡️ **管理员控制中心**\n\n"
            "• 注册用户总数：**{total_users}**\n"
            "• 待审核订单：**{pending_orders}** 笔\n"
            "• 待处理提现：**{pending_payouts}** 笔\n"
            "• 平台累计已发奖励：{total_credited_bdt} BDT\n"
            "• 平台累计已付现金：{total_paid_bdt} BDT\n"
            "• 维护模式状态：**{maintenance}**"
        ),
        "admin_access_denied": "⛔ 权限不足。此控制面板仅限授权管理员访问。",
        "maintenance_notice": "🚧 **系统维护中**\n\n系统正在维护升级，新订单提交与提现功能暂时关闭，请稍后再试。",

        "empty_list": "📭 暂无记录。",
        "action_cancelled": "❌ 当前操作已取消。",
        "error_generic": "⚠️ 发生意外错误，请稍后重试。",
    },

    # =========================================================================
    # RUSSIAN (Русский)
    # =========================================================================
    "ru": {
        "btn_main_menu": "🏠 Главное меню",
        "btn_back": "⬅️ Назад",
        "btn_cancel": "❌ Отмена",
        "btn_confirm": "✅ Подтвердить",
        "btn_refresh": "🔄 Обновить",

        "btn_submit_order": "📤 Отправить заказ",
        "btn_my_orders": "📋 Мои заказы",
        "btn_my_balance": "💰 Мой баланс",
        "btn_withdraw": "💸 Вывести средства",
        "btn_payment_history": "💳 История выплат",
        "btn_transaction_history": "📜 История операций",
        "btn_my_profile": "👤 Мой профиль",
        "btn_rewards_rates": "🏷️ Награды и курсы",
        "btn_change_language": "🌐 Сменить язык",
        "btn_help_faq": "❓ Помощь и FAQ",
        "btn_terms_rules": "📜 Правила сервиса",
        "btn_contact_support": "📞 Поддержка",
        "btn_payment_method": "📱 Способ оплаты",
        "btn_notification_settings": "🔔 Уведомления",
        "btn_withdrawal_history": "📑 Заявки на вывод",
        "btn_refer_earn": "🎁 Рефералы",

        "onboarding_welcome": (
            "👋 **Добро пожаловать в PlayOrderBot!**\n\n"
            "Пожалуйста, выберите предпочитаемый язык:\n"
            "Please select your preferred language to continue:"
        ),
        "select_language": "🌐 Пожалуйста, выберите язык / Please select your preferred language:",
        "language_changed": "✅ Язык успешно изменен на Русский.",

        "welcome": (
            "Добро пожаловать, {name}! 👋\n\n"
            "Добро пожаловать в **PlayOrderBot**. Отправляйте данные заказов Google Play на ручную проверку "
            "и безопасно выводите награды через bKash или Nagad.\n\n"
            "Пожалуйста, выберите действие в меню ниже:"
        ),
        "menu_header": "📋 **Главное меню (Main Menu)**\n\nПожалуйста, выберите действие:",
    },

    # =========================================================================
    # HINDI (हिन्दी)
    # =========================================================================
    "hi": {
        "btn_main_menu": "🏠 मुख्य मेनू",
        "btn_back": "⬅️ पीछे जाएं",
        "btn_cancel": "❌ रद्द करें",
        "btn_confirm": "✅ पुष्टि करें",
        "btn_refresh": "🔄 रीफ्रेश करें",

        "btn_submit_order": "📤 ऑर्डर सबमिट करें",
        "btn_my_orders": "📋 मेरे ऑर्डर्स",
        "btn_my_balance": "💰 मेरा बैलेंस",
        "btn_withdraw": "💸 निकासी करें",
        "btn_payment_history": "💳 भुगतान इतिहास",
        "btn_transaction_history": "📜 लेन-देन विवरण",
        "btn_my_profile": "👤 मेरी प्रोफ़ाइल",
        "btn_rewards_rates": "🏷️ रिवॉर्ड और दरें",
        "btn_change_language": "🌐 भाषा बदलें",
        "btn_help_faq": "❓ सहायता और FAQ",
        "btn_terms_rules": "📜 नियम और शर्तें",
        "btn_contact_support": "📞 सहायता संपर्क",
        "btn_payment_method": "📱 भुगतान विधि",
        "btn_notification_settings": "🔔 सूचना सेटिंग्स",
        "btn_withdrawal_history": "📑 निकासी इतिहास",
        "btn_refer_earn": "🎁 रेफर करें और कमाएं",

        "onboarding_welcome": (
            "👋 **PlayOrderBot में आपका स्वागत है!**\n\n"
            "कृपया जारी रखने के लिए अपनी पसंदीदा भाषा चुनें:\n"
            "Please select your preferred language to continue:"
        ),
        "select_language": "🌐 कृपया अपनी भाषा चुनें / Please select your preferred language:",
        "language_changed": "✅ भाषा सफलतापूर्वक हिन्दी में बदल दी गई है।",

        "welcome": (
            "स्वागत है, {name}! 👋\n\n"
            "**PlayOrderBot** में आपका स्वागत है। यहां आप Google Play ऑर्डर की जानकारी सत्यापन के लिए "
            "सबमिट कर सकते हैं और bKash या Nagad के माध्यम से पुरस्कार निकाल सकते हैं।\n\n"
            "कृपया नीचे दिए गए मेनू से एक विकल्प चुनें:"
        ),
        "menu_header": "📋 **मुख्य मेनू (Main Menu)**\n\nकृपया एक विकल्प चुनें:",
    },

    # =========================================================================
    # ARABIC (العربية)
    # =========================================================================
    "ar": {
        "btn_main_menu": "🏠 القائمة الرئيسية",
        "btn_back": "⬅️ رجوع",
        "btn_cancel": "❌ إلغاء",
        "btn_confirm": "✅ تأكيد",
        "btn_refresh": "🔄 تحديث",

        "btn_submit_order": "📤 إرسال طلب",
        "btn_my_orders": "📋 طلباتي",
        "btn_my_balance": "💰 رصيدي",
        "btn_withdraw": "💸 سحب الأرباح",
        "btn_payment_history": "💳 سجل المدفوعات",
        "btn_transaction_history": "📜 سجل المعاملات",
        "btn_my_profile": "👤 ملفي الشخصي",
        "btn_rewards_rates": "🏷️ المكافآت والأسعار",
        "btn_change_language": "🌐 تغيير اللغة",
        "btn_help_faq": "❓ المساعدة والأسئلة",
        "btn_terms_rules": "📜 الشروط والقواعد",
        "btn_contact_support": "📞 الدعم الفني",
        "btn_payment_method": "📱 وسيلة الدفع",
        "btn_notification_settings": "🔔 إعدادات الإشعارات",
        "btn_withdrawal_history": "📑 سجل السحوبات",
        "btn_refer_earn": "🎁 الإحالة والربح",

        "onboarding_welcome": (
            "👋 **مرحباً بك في PlayOrderBot!**\n\n"
            "يرجى تحديد لغتك المفضلة للمتابعة:\n"
            "Please select your preferred language to continue:"
        ),
        "select_language": "🌐 يرجى اختيار اللغة / Please select your preferred language:",
        "language_changed": "✅ تم تغيير اللغة إلى العربية بنجاح.",

        "welcome": (
            "مرحباً، {name}! 👋\n\n"
            "أهلاً بك في **PlayOrderBot**. يمكنك تقديم تفاصيل طلبات Google Play للمراجعة اليدوية "
            "وسحب المكافآت المؤهلة بكل أمان.\n\n"
            "يرجى اختيار أحد الخيارات من القائمة أدناه:"
        ),
        "menu_header": "📋 **القائمة الرئيسية (Main Menu)**\n\nيرجى تحديد اختيارك:",
    },

    # =========================================================================
    # URDU (اردو)
    # =========================================================================
    "ur": {
        "btn_main_menu": "🏠 مرکزی مینو",
        "btn_back": "⬅️ واپس",
        "btn_cancel": "❌ منسوخ کریں",
        "btn_confirm": "✅ تصدیق کریں",
        "btn_refresh": "🔄 ریفریش",

        "btn_submit_order": "📤 آرڈر جمع کریں",
        "btn_my_orders": "📋 میرے آرڈرز",
        "btn_my_balance": "💰 میرا بیلنس",
        "btn_withdraw": "💸 رقم نکالیں",
        "btn_payment_history": "💳 ادائیگی کی تاریخ",
        "btn_transaction_history": "📜 ٹرانزیکشن ہسٹری",
        "btn_my_profile": "👤 میری پروفائل",
        "btn_rewards_rates": "🏷️ انعامات اور ریٹ",
        "btn_change_language": "🌐 زبان تبدیل کریں",
        "btn_help_faq": "❓ مدد اور عمومی سوالات",
        "btn_terms_rules": "📜 شرائط و قواعد",
        "btn_contact_support": "📞 سپورٹ",
        "btn_payment_method": "📱 ادائیگی کا طریقہ",
        "btn_notification_settings": "🔔 نوٹیفکیشن سیٹنگز",
        "btn_withdrawal_history": "📑 نکلوانے کی ہسٹری",
        "btn_refer_earn": "🎁 ریفرل اور کمائیں",

        "onboarding_welcome": (
            "👋 **PlayOrderBot میں خوش آمدید!**\n\n"
            "براہ کرم جاری رکھنے کے لیے اپنی پسندیدہ زبان منتخب کریں:\n"
            "Please select your preferred language to continue:"
        ),
        "select_language": "🌐 براہ کرم زبان منتخب کریں / Please select your preferred language:",
        "language_changed": "✅ زبان کامیابی کے ساتھ اردو میں تبدیل کر دی گئی ہے۔",

        "welcome": (
            "خوش آمدید، {name}! 👋\n\n"
            "**PlayOrderBot** میں خوش آمدید۔ آپ جائزے کے لیے گوگل پلے آرڈر کی معلومات جمع کروا سکتے ہیں "
            "اور اپنے انعامات بآسانی نکال سکتے ہیں۔\n\n"
            "براہ کرم نیچے دیے گئے مینو سے مطلوبہ آپشن منتخب کریں:"
        ),
        "menu_header": "📋 **مرکزی مینو (Main Menu)**\n\nبراہ کرم ایک آپشن منتخب کریں:",
    },

    # =========================================================================
    # SPANISH (Español)
    # =========================================================================
    "es": {
        "btn_main_menu": "🏠 Menú Principal",
        "btn_back": "⬅️ Volver",
        "btn_cancel": "❌ Cancelar",
        "btn_confirm": "✅ Confirmar",
        "btn_refresh": "🔄 Actualizar",

        "btn_submit_order": "📤 Enviar Pedido",
        "btn_my_orders": "📋 Mis Pedidos",
        "btn_my_balance": "💰 Mi Saldo",
        "btn_withdraw": "💸 Retirar Fondos",
        "btn_payment_history": "💳 Historial de Pagos",
        "btn_transaction_history": "📜 Historial de Transacciones",
        "btn_my_profile": "👤 Mi Perfil",
        "btn_rewards_rates": "🏷️ Recompensas y Tarifas",
        "btn_change_language": "🌐 Cambiar Idioma",
        "btn_help_faq": "❓ Ayuda y FAQ",
        "btn_terms_rules": "📜 Términos y Reglas",
        "btn_contact_support": "📞 Soporte Técnico",
        "btn_payment_method": "📱 Método de Pago",
        "btn_notification_settings": "🔔 Notificaciones",
        "btn_withdrawal_history": "📑 Historial de Retiros",
        "btn_refer_earn": "🎁 Recomendar y Ganar",

        "onboarding_welcome": (
            "👋 **¡Bienvenido a PlayOrderBot!**\n\n"
            "Por favor seleccione su idioma preferido para continuar:\n"
            "Please select your preferred language to continue:"
        ),
        "select_language": "🌐 Por favor seleccione su idioma / Please select your preferred language:",
        "language_changed": "✅ El idioma se ha cambiado correctamente a Español.",

        "welcome": (
            "¡Bienvenido, {name}! 👋\n\n"
            "Bienvenido a **PlayOrderBot**. Envíe la información de sus pedidos de Google Play para revisión manual "
            "y retire sus recompensas de forma segura.\n\n"
            "Seleccione una opción del menú siguiente:"
        ),
        "menu_header": "📋 **Menú Principal (Main Menu)**\n\nPor favor seleccione una opción:",
    },

    # =========================================================================
    # FRENCH (Français)
    # =========================================================================
    "fr": {
        "btn_main_menu": "🏠 Menu Principal",
        "btn_back": "⬅️ Retour",
        "btn_cancel": "❌ Annuler",
        "btn_confirm": "✅ Confirmer",
        "btn_refresh": "🔄 Actualiser",

        "btn_submit_order": "📤 Soumettre Commande",
        "btn_my_orders": "📋 Mes Commandes",
        "btn_my_balance": "💰 Mon Solde",
        "btn_withdraw": "💸 Retirer des Fonds",
        "btn_payment_history": "💳 Historique des Paiements",
        "btn_transaction_history": "📜 Historique des Transactions",
        "btn_my_profile": "👤 Mon Profil",
        "btn_rewards_rates": "🏷️ Récompenses et Tarifs",
        "btn_change_language": "🌐 Changer de Langue",
        "btn_help_faq": "❓ Aide & FAQ",
        "btn_terms_rules": "📜 Règles et Conditions",
        "btn_contact_support": "📞 Support Client",
        "btn_payment_method": "📱 Mode de Paiement",
        "btn_notification_settings": "🔔 Notifications",
        "btn_withdrawal_history": "📑 Historique des Retraits",
        "btn_refer_earn": "🎁 Parrainer et Gagner",

        "onboarding_welcome": (
            "👋 **Bienvenue sur PlayOrderBot !**\n\n"
            "Veuillez choisir votre langue préférée pour continuer :\n"
            "Please select your preferred language to continue:"
        ),
        "select_language": "🌐 Veuillez choisir votre langue / Please select your preferred language:",
        "language_changed": "✅ La langue a été changée avec succès en Français.",

        "welcome": (
            "Bienvenue, {name} ! 👋\n\n"
            "Bienvenue sur **PlayOrderBot**. Soumettez les détails de vos commandes Google Play pour vérification manuelle "
            "et retirez vos récompenses en toute sécurité.\n\n"
            "Veuillez sélectionner une option dans le menu ci-dessous :"
        ),
        "menu_header": "📋 **Menu Principal (Main Menu)**\n\nVeuillez sélectionner une option :",
    },

    # =========================================================================
    # PORTUGUESE (Português)
    # =========================================================================
    "pt": {
        "btn_main_menu": "🏠 Menu Principal",
        "btn_back": "⬅️ Voltar",
        "btn_cancel": "❌ Cancelar",
        "btn_confirm": "✅ Confirmar",
        "btn_refresh": "🔄 Atualizar",

        "btn_submit_order": "📤 Enviar Pedido",
        "btn_my_orders": "📋 Meus Pedidos",
        "btn_my_balance": "💰 Meu Saldo",
        "btn_withdraw": "💸 Sacar Fundos",
        "btn_payment_history": "💳 Histórico de Pagamentos",
        "btn_transaction_history": "📜 Histórico de Transações",
        "btn_my_profile": "👤 Meu Perfil",
        "btn_rewards_rates": "🏷️ Recompensas e Taxas",
        "btn_change_language": "🌐 Mudar Idioma",
        "btn_help_faq": "❓ Ajuda e FAQ",
        "btn_terms_rules": "📜 Termos e Regras",
        "btn_contact_support": "📞 Suporte",
        "btn_payment_method": "📱 Método de Pagamento",
        "btn_notification_settings": "🔔 Notificações",
        "btn_withdrawal_history": "📑 Histórico de Saques",
        "btn_refer_earn": "🎁 Indicar e Ganhar",

        "onboarding_welcome": (
            "👋 **Bem-vindo ao PlayOrderBot!**\n\n"
            "Por favor, selecione seu idioma preferido para continuar:\n"
            "Please select your preferred language to continue:"
        ),
        "select_language": "🌐 Por favor selecione seu idioma / Please select your preferred language:",
        "language_changed": "✅ O idioma foi alterado com sucesso para Português.",

        "welcome": (
            "Bem-vindo, {name}! 👋\n\n"
            "Bem-vindo ao **PlayOrderBot**. Envie informações de pedidos do Google Play para revisão manual "
            "e retire suas recompensas com segurança.\n\n"
            "Selecione uma opção no menu abaixo:"
        ),
        "menu_header": "📋 **Menu Principal (Main Menu)**\n\nPor favor, selecione uma opção:",
    },
}


def get_message(key: str, lang: str = "bn", **kwargs: Any) -> str:
    """Retrieve localized message string with safe fallback and interpolation."""
    lang_code = lang if lang in MESSAGES else "bn"
    lang_dict = MESSAGES.get(lang_code, MESSAGES.get("bn", {}))

    template = lang_dict.get(key)
    if template is None:
        # Fallback to English, then Bengali
        template = MESSAGES.get("en", {}).get(key)
        if template is None:
            template = MESSAGES.get("bn", {}).get(key, f"[{key}]")

    if kwargs:
        try:
            return template.format(**kwargs)
        except Exception:
            return template

    return template
