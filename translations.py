"""
translations.py — Bengali / English UI text for SC Scan.
"""

from __future__ import annotations
import re
from typing import Dict, List
from config import DEFAULT_LANG, SUPPORTED_LANGS

TRANSLATIONS: Dict[str, Dict[str, str]] = {
    "bn": {
        "app_title": "এসসি স্ক্যান", "app_tagline": "এক ক্লিকে ক্রিপ্টো ও স্টক স্ক্যান করুন",
        "language": "ভাষা", "loading": "লোড হচ্ছে...", "footer": "ওপেন-সোর্স প্রজেক্ট • সংস্করণ {version}",
        "settings": "সেটিংস", "market": "মার্কেট", "market_crypto": "ক্রিপ্টো (Binance)", "market_stocks": "মার্কিন স্টক (US Stocks)",
        "timeframe": "টাইমফ্রেম", "symbols": "সিম্বল নির্বাচন করুন", "symbols_help": "সর্বোচ্চ {max} টি সিম্বল একসাথে স্ক্যান করা যাবে।",
        "symbols_limit_warning": "সর্বোচ্চ {max} টি সিম্বল নেওয়া হয়েছে।", "custom_symbol": "নিজের সিম্বল যোগ করুন", "custom_symbol_help": "যেমন: BTCUSDT অথবা AAPL",
        "scan_btn": "স্ক্যান করুন", "scanning": "স্ক্যান চলছে...", "scan_done": "{n} টি সিম্বল স্ক্যান সম্পন্ন ({seconds} সেকেন্ডে)।",
        "no_symbols": "অন্তত একটি সিম্বল নির্বাচন করুন।", "no_results": "কোনো ফলাফল পাওয়া যায়নি।", "results_title": "স্ক্যান ফলাফল", "last_updated": "সর্বশেষ আপডেট: {time}",
        "col_symbol": "সিম্বল", "col_price": "দাম", "col_change": "পরিবর্তন", "col_rsi": "RSI", "col_macd": "MACD", "col_sma": "SMA", "col_signal": "সিগন্যাল", "col_score": "স্কোর",
        "signal_buy": "কেনার সংকেত", "signal_sell": "বিক্রির সংকেত", "signal_neutral": "নিরপেক্ষ",
        "rsi_oversold": "RSI অতিবিক্রীত (Oversold)", "rsi_overbought": "RSI অতিক্রীত (Overbought)", "rsi_neutral": "RSI স্বাভাবিক",
        "macd_bullish": "MACD ঊর্ধ্বমুখী (Bullish)", "macd_bearish": "MACD নিম্নমুখী (Bearish)", "macd_neutral": "MACD-তে সাম্প্রতিক কোনো ক্রসওভার নেই",
        "sma_above": "দাম SMA-এর উপরে", "sma_below": "দাম SMA-এর নিচে", "sma_neutral": "দাম SMA-এর সমান",
        "reasons": "কারণ", "how_it_works": "এই সিগন্যাল কীভাবে তৈরি হয়?",
        "how_it_works_body": "RSI, MACD ও SMA — এই তিনটি জনপ্রিয় ইন্ডিকেটরের নিয়মভিত্তিক হিসাব থেকে একটি স্কোর তৈরি হয়। এটি ভবিষ্যৎ দামের নিশ্চয়তা দেয় না।",
        "premium": "প্রিমিয়াম", "ai_section_title": "AI বিশ্লেষক (Premium)", "ai_analyzer_btn": "AI বিশ্লেষণ করুন",
        "ai_analyzing": "AI বিশ্লেষণ করছে...", "ai_provider": "AI প্রোভাইডার", "ai_key_label": "আপনার AI API key",
        "ai_key_help": "আপনার key শুধু এই সেশনের মেমরিতে থাকে। এটি সার্ভারে সেভ বা লগ করা হয় না।", "ai_key_placeholder": "এখানে API key পেস্ট করুন",
        "ai_key_missing": "AI বিশ্লেষণের জন্য সাইডবারে আপনার API key দিন।", "ai_key_source_user": "আপনার নিজের API key ব্যবহার হচ্ছে।",
        "ai_key_source_hosted": "হোস্টেড ভার্সনের key ব্যবহার হচ্ছে (সীমিত ব্যবহার)।", "ai_quota_left": "এই সেশনে আর {n} বার AI বিশ্লেষণ করা যাবে।",
        "ai_quota_exceeded": "এই সেশনের AI ব্যবহারের সীমা শেষ। নিজের API key দিলে সীমা থাকবে না।", "ai_run_scan_first": "AI বিশ্লেষণের আগে একটি স্ক্যান চালান।",
        "ai_error": "AI বিশ্লেষণ ব্যর্থ হয়েছে। কিছুক্ষণ পরে আবার চেষ্টা করুন।", "ai_invalid_key": "API key সঠিক নয় অথবা মেয়াদোত্তীর্ণ।",
        "ai_provider_unavailable": "এই AI প্রোভাইডার এখনো চালু হয়নি।", "ai_rate_limited": "AI-এর রিকোয়েস্টের সীমা শেষ। কিছুক্ষণ পর চেষ্টা করুন।",
        "ai_result_title": "AI বিশ্লেষণের ফলাফল", "ai_get_key_hint": "API key কোথায় পাবেন?",
        "error_generic": "কিছু একটা সমস্যা হয়েছে। আবার চেষ্টা করুন।",
        "error_network": "ইন্টারনেট সংযোগ বা সার্ভারে সমস্যা। আবার চেষ্টা করুন।", "error_data_fetch": "{symbol}-এর ডেটা আনা যায়নি।",
        "error_not_enough_data": "{symbol}-এর জন্য যথেষ্ট ডেটা নেই।", "error_binance_blocked": "Binance এই সার্ভার থেকে অ্যাক্সেস ব্লক করেছে। অ্যাপটি লোকালি চালিয়ে দেখুন।",
        "error_rate_limited": "ডেটা সোর্স সাময়িকভাবে সীমা অতিক্রম করেছে। একটু পরে চেষ্টা করুন।", "error_invalid_symbol": "অবৈধ সিম্বল: {symbol}",
        "disclaimer_title": "সতর্কবার্তা", "disclaimer": "এই অ্যাপ শুধু শিক্ষা ও তথ্যের উদ্দেশ্যে। এটি আর্থিক বা বিনিয়োগ পরামর্শ নয়। ট্রেডিংয়ে ঝুঁকি আছে, আপনি আপনার পুঁজির সবটুকু হারাতে পারেন। নিজে গবেষণা করে সিদ্ধান্ত নিন।",
        "ai_disclaimer": "AI-এর বিশ্লেষণ ভুল বা অসম্পূর্ণ হতে পারে। এটিকে চূড়ান্ত সিদ্ধান্তের ভিত্তি হিসেবে ব্যবহার করবেন না।",
        "start_hint": "শুরু করতে সাইডবার থেকে সিম্বল নির্বাচন করে 'স্ক্যান করুন' বাটনে ক্লিক করুন।", "errors_title": "স্ক্যানের সমস্যা",
        "skip_open_candle": "চলমান ক্যান্ডেল বাদ দিন", "skip_open_candle_help": "সিগন্যাল আরও স্থিতিশীল করতে চলমান ক্যান্ডেলটি বাদ দিন।",
        "ai_symbols_used": "বিশ্লেষণ করা হয়েছে: {symbols}", "ai_symbols_skipped": "{n} টি সিম্বল বাদ দেওয়া হয়েছে",

        # ---------- নতুন কী (মেনু, প্রোফাইল, পেজ) ----------
        "menu_open": "মেনু",
        "login_btn": "লগইন",
        "logout_btn": "লগআউট",
        "profile_title": "প্রোফাইল",
        "profile_edit": "প্রোফাইল এডিট",
        "profile_name": "আপনার নাম",
        "profile_name_save": "নাম সেভ করুন",
        "profile_name_saved": "নাম সেভ হয়েছে।",
        "profile_api_key": "Gemini API কী",
        "profile_api_key_save": "API কী সেভ করুন",
        "profile_api_key_saved": "API কী সেভ হয়েছে।",
        "profile_api_key_exists": "আপনার API কী সেভ করা আছে ✅",
        "profile_api_key_missing": "এখনো কোনো API কী সেভ করা হয়নি।",
        "profile_api_key_hint": "API কী কোথায় পাবেন? https://aistudio.google.com/app/apikey",
        "profile_api_key_placeholder": "নতুন Gemini API কী",
        "profile_name_missing": "আগে নাম লিখুন।",
        "profile_api_missing": "আগে কী লিখুন।",
        "profile_api_key_save_failed": "সেভ করা যায়নি।",
        "encryption_missing": "এনক্রিপশন কী সেট করা নেই। Streamlit Secrets-এ [encryption] fernet_key যোগ করুন।",
        "back_home": "← হোমে ফিরুন",
        "back_login": "← লগইনে ফিরুন",

        "login_page_title": "🔐 লগইন",
        "login_page_desc": "SC Scan ব্যবহার করতে গুগল দিয়ে লগইন করুন।",
        "login_terms_checkbox": "আমি শর্তাবলী পড়েছি এবং মেনে নিচ্ছি।",
        "login_read_terms": "📜 শর্তাবলী পড়ুন",
        "login_google": "🔴 Google দিয়ে লগইন",
        "terms_page_title": "📜 শর্তাবলী ও নীতিমালা",
        "terms_accept_title": "📜 শর্তাবলী মেনে নিন",
        "terms_accept_checkbox": "আমি উপরের শর্তাবলী পড়েছি এবং মেনে নিচ্ছি।",
        "terms_accept_btn": "সাইনআপ সম্পন্ন করুন",
        "terms_accepted_msg": "ধন্যবাদ! এখন অ্যাপ ব্যবহার করতে পারবেন।",
        "terms_accept_failed": "সেভ করা যায়নি। আবার চেষ্টা করুন।",

        "helpdesk_title": "📚 হেল্পডেস্ক",
        "helpdesk_body": (
            "**SC Scan কী?**\n"
            "SC Scan একটি ট্রেডিং ড্যাশবোর্ড যেখানে ক্রিপ্টো ও US স্টক এক ক্লিকে স্ক্যান করা যায়।\n\n"
            "**কী কী করা যায়:**\n"
            "- **Stock & crypto scan:** মার্কেট (ক্রিপ্টো/স্টক), টাইমফ্রেম ও সিম্বল সিলেক্ট করে 'স্ক্যান করুন'।\n"
            "- **টপ ৫ সাজেশন:** স্কোর অনুযায়ী সেরা ৫টি সিম্বল।\n"
            "- **TradingView চার্ট:** টপ সিম্বলের লাইভ চার্ট।\n"
            "- **AI বিশ্লেষণ:** স্ক্যানের পর বাটনে ক্লিক করলে Gemini দিয়ে বিশ্লেষণ (আপনার API কী দরকার)।\n"
            "- **কয়েন ডিটেইলস, রিস্ক ক্যালকুলেটর, ওয়াচলিস্ট, জার্নাল, অ্যালার্ট, পেপার ট্রেডিং, সোশ্যাল ট্রেডিং, লিডারবোর্ড।**\n"
            "- **টেলিগ্রাম বট:** অ্যালার্ট ট্যাব থেকে কোড তৈরি করে `@sc_scanbot`-এ `/link আপনার_কোড` দিলে প্রাইস অ্যালার্ট পাবেন।\n\n"
            "**কিছু না পেলে:** সাপোর্টে মেসেজ পাঠান; ডেভেলপার দেখে সমাধান দেবেন।\n\n"
            "**API কী:** https://aistudio.google.com/app/apikey"
        ),
        "support_title": "🆘 সাপোর্ট",
        "support_login_needed": "সাপোর্টে মেসেজ পাঠাতে লগইন করুন।",
        "support_placeholder": "আপনার সমস্যা লিখুন",
        "support_send": "পাঠান",
        "support_sent": "আপনার মেসেজ পাঠানো হয়েছে। ডেভেলপার দেখে সমাধান দেবেন।",
        "support_send_failed": "পাঠানো যায়নি।",
        "support_write_first": "আগে সমস্যা লিখুন।",
        "support_previous": "আপনার আগের মেসেজ",
        "support_none": "এখনো কোনো মেসেজ পাঠানো হয়নি।",

        "privacy_title": "🔐 প্রাইভেসি পলিসি",
        "privacy_body": (
            "- **কী সংরক্ষণ করি:** ইমেইল, নাম (ঐচ্ছিক), ওয়াচলিস্ট, জার্নাল, অ্যালার্ট, পেপার ট্রেড, সোশ্যাল ট্রেড, টেলিগ্রাম লিংক, Gemini API কী (এনক্রিপ্টেড)।\n"
            "- **কীভাবে সুরক্ষিত:** ডেটা Neon PostgreSQL-এ; API কী Fernet এনক্রিপশনে। সিক্রেট কোডে নয়, Streamlit Secrets/Environment Variables-এ থাকে।\n"
            "- **তৃতীয় পক্ষ:** Binance, Yahoo Finance, Alternative.me, CryptoCompare, Google Gemini — এদের নিজস্ব নীতিমালা প্রযোজ্য।\n"
            "- **আমরা কী করি না:** আপনার ডেটা বিক্রি করি না, বিজ্ঞাপনের জন্য শেয়ার করি না।\n"
            "- **মুছে ফেলা:** চাইলে সাপোর্টে মেসেজ দিয়ে অ্যাকাউন্টের ডেটা মুছতে বলতে পারেন।"
        ),
        "developer_title": "👨‍💻 ডেভেলপার পরিচিতি",
        "developer_bio": (
            "Python Developer | AI Enthusiast | Creator of SC Scan. "
            "I build intelligent, data-driven web applications with a focus on FinTech and AI. "
            "SC Scan is my attempt to make market analysis simple for everyday traders through "
            "clean architecture, automated testing and a smooth user experience."
        ),
        "developer_links": "লিংক",

        "admin_title": "🛠️ অ্যাডমিন প্যানেল",
        "admin_only": "এই পেজ শুধু অ্যাডমিনের জন্য।",
        "admin_support_messages": "সাপোর্ট মেসেজ",
        "admin_no_messages": "কোনো মেসেজ নেই।",
        "admin_resolved": "সমাধান হয়েছে",
        "admin_status": "অবস্থা",

        "ai_analyze_btn": "🤖 AI বিশ্লেষণ করুন",
        "ai_analyze_need_login": "AI বিশ্লেষণের জন্য গুগল দিয়ে লগইন করুন।",
        "ai_analyze_need_scan": "আগে একটি স্ক্যান চালান।",
        "ai_analyze_need_key": "আপনার Gemini API কী সেভ করা নেই। প্রোফাইল থেকে API কী যোগ করুন।",
        "ai_analyze_go_profile": "প্রোফাইলে যান",
        "ai_analyzing_short": "অরন্যা বিশ্লেষণ করছে...",
        "ai_analyze_failed": "AI বিশ্লেষণ ব্যর্থ: {err}",
        "ai_analysis_disclaimer": "এটি আর্থিক পরামর্শ নয় বলে একটি ছোট সতর্কতা যোগ করো।",

        "home_welcome": "Welcome",
        "home_sub": "Stock & crypto scan",
        "scan_btn_home": "স্ক্যান করুন",
        "guest_limit_hit": "🔒 আপনি গেস্ট হিসেবে আপনার ৫টি স্ক্যানের লিমিট শেষ করেছেন। আরও স্ক্যান করতে লগইন করুন।",

        "dev_links_label": "লিংক",

        # ---------- টেলিগ্রাম লিংক (কোড দিয়ে) ----------
        "tg_title": "টেলিগ্রাম বট লিংক",
        "tg_intro": "নিরাপত্তার জন্য ইমেইল দিয়ে নয়, এখান থেকে তৈরি কোড দিয়ে বট লিংক করতে হয়।",
        "tg_generate_btn": "লিংক কোড তৈরি করুন",
        "tg_code_instruction": "বটে (@sc_scanbot) এই মেসেজটি পাঠান। কোডটি {minutes} মিনিট চলবে এবং একবারই কাজ করবে:",
        "tg_code_expired": "কোডের মেয়াদ শেষ। নতুন কোড তৈরি করুন।",
        "tg_code_failed": "কোড তৈরি করা যায়নি। একটু পরে আবার চেষ্টা করুন।",
        "tg_linked_count": "✅ {n}টি টেলিগ্রাম চ্যাট লিংক করা আছে।",
        "tg_not_linked": "এখনো কোনো টেলিগ্রাম চ্যাট লিংক করা নেই।",
        "tg_unlink_btn": "সব টেলিগ্রাম লিংক বাতিল করুন",
        "tg_unlinked": "সব টেলিগ্রাম লিংক বাতিল হয়েছে।",
        "tg_old_link_note": "আগের পদ্ধতিতে (ইমেইল দিয়ে) করা লিংক নিরাপত্তার জন্য বাতিল গণ্য হয়েছে। নতুন কোড দিয়ে আবার লিংক করুন।",

        # ---------- নিরাপত্তা ও সীমা (ভাগ ২) ----------
        "chat_rate_limited": "আপনি অনেক বেশি প্রশ্ন করেছেন। কিছুক্ষণ পর আবার চেষ্টা করুন।",
        "chat_unavailable": "⚠️ অরন্যা এখন বন্ধ আছে। পরে আবার চেষ্টা করুন।",
        "chat_error": "⚠️ দুঃখিত, এখন উত্তর দিতে পারছি না। একটু পরে আবার চেষ্টা করুন।",
        "support_rate_limited": "আপনি অনেক মেসেজ পাঠিয়েছেন। এক ঘণ্টা পর আবার চেষ্টা করুন।",
        "too_many_requests": "অনেক বেশি রিকোয়েস্ট হয়েছে। কিছুক্ষণ পর আবার চেষ্টা করুন।",
        "guest_scan_busy": "এখন অনেক ব্যবহারকারী স্ক্যান করছে। একটু পরে চেষ্টা করুন, অথবা লগইন করুন।",
        "paper_balance": "ক্যাশ ব্যালেন্স (ডেমো)",
        "paper_insufficient_holding": "এই সিম্বলে আপনার এত পরিমাণ নেই, তাই বিক্রি করা যাবে না।",
    },
    "en": {
        "app_title": "SC Scan", "app_tagline": "Scan crypto and stocks in one click", "language": "Language", "loading": "Loading...",
        "footer": "Open-source project • Version {version}", "settings": "Settings", "market": "Market", "market_crypto": "Crypto (Binance)",
        "market_stocks": "US Stocks", "timeframe": "Timeframe", "symbols": "Select symbols", "symbols_help": "You can scan up to {max} symbols at once.",
        "symbols_limit_warning": "Limited to {max} symbols.", "custom_symbol": "Add your own symbol", "custom_symbol_help": "e.g. BTCUSDT or AAPL",
        "scan_btn": "Scan", "scanning": "Scanning...", "scan_done": "Scanned {n} symbols in {seconds} seconds.", "no_symbols": "Select at least one symbol.",
        "no_results": "No results found.", "results_title": "Scan results", "last_updated": "Last updated: {time}", "col_symbol": "Symbol", "col_price": "Price",
        "col_change": "Change", "col_rsi": "RSI", "col_macd": "MACD", "col_sma": "SMA", "col_signal": "Signal", "col_score": "Score",
        "signal_buy": "Buy signal", "signal_sell": "Sell signal", "signal_neutral": "Neutral", "rsi_oversold": "RSI oversold", "rsi_overbought": "RSI overbought",
        "rsi_neutral": "RSI neutral", "macd_bullish": "MACD bullish", "macd_bearish": "MACD bearish", "macd_neutral": "No recent MACD crossover",
        "sma_above": "Price above SMA", "sma_below": "Price below SMA", "sma_neutral": "Price at SMA", "reasons": "Reasons",
        "how_it_works": "How is this signal generated?", "how_it_works_body": "A score is built from rule-based readings of three popular indicators: RSI, MACD and SMA. It does not guarantee future price movement.",
        "premium": "Premium", "ai_section_title": "AI Analyzer (Premium)", "ai_analyzer_btn": "Run AI analysis", "ai_analyzing": "AI is analyzing...",
        "ai_provider": "AI provider", "ai_key_label": "Your AI API key", "ai_key_help": "Your key stays in this session's memory only. It is never saved or logged on the server.",
        "ai_key_placeholder": "Paste your API key here", "ai_key_missing": "Enter your API key in the sidebar to use AI analysis.", "ai_key_source_user": "Using your own API key.",
        "ai_key_source_hosted": "Using the hosted version's key (limited usage).", "ai_quota_left": "{n} AI analyses left in this session.",
        "ai_quota_exceeded": "AI usage limit for this session reached. Add your own API key to remove the limit.", "ai_run_scan_first": "Run a scan before using AI analysis.",
        "ai_error": "AI analysis failed. Please try again shortly.", "ai_invalid_key": "The API key is invalid or expired.", "ai_provider_unavailable": "This AI provider is not available yet.",
        "ai_rate_limited": "AI rate limit reached. Please try again later.", "ai_result_title": "AI analysis result", "ai_get_key_hint": "Where do I get an API key?",
        "error_generic": "Something went wrong. Please try again.", "error_network": "Network or server problem. Please try again.", "error_data_fetch": "Could not fetch data for {symbol}.",
        "error_not_enough_data": "Not enough data for {symbol}.", "error_binance_blocked": "Binance blocks access from this server. Try running the app locally.",
        "error_rate_limited": "The data source is rate-limiting requests. Try again soon.", "error_invalid_symbol": "Invalid symbol: {symbol}",
        "disclaimer_title": "Disclaimer", "disclaimer": "This app is for education and information only. It is not financial or investment advice. Trading involves risk and you can lose all of your capital. Do your own research.",
        "ai_disclaimer": "AI analysis can be wrong or incomplete. Do not use it as the sole basis for a decision.", "start_hint": "Select symbols from the sidebar and click 'Scan' to start.",
        "errors_title": "Scan errors", "skip_open_candle": "Skip open candle", "skip_open_candle_help": "Skip the currently forming candle for more stable signals.",
        "ai_symbols_used": "Analyzed: {symbols}", "ai_symbols_skipped": "{n} symbols skipped",

        # new keys
        "menu_open": "Menu",
        "login_btn": "Login",
        "logout_btn": "Logout",
        "profile_title": "Profile",
        "profile_edit": "Profile Edit",
        "profile_name": "Your name",
        "profile_name_save": "Save name",
        "profile_name_saved": "Name saved.",
        "profile_api_key": "Gemini API Key",
        "profile_api_key_save": "Save API Key",
        "profile_api_key_saved": "API Key saved.",
        "profile_api_key_exists": "Your API Key is saved ✅",
        "profile_api_key_missing": "No API Key saved yet.",
        "profile_api_key_hint": "Where to get API Key? https://aistudio.google.com/app/apikey",
        "profile_api_key_placeholder": "New Gemini API Key",
        "profile_name_missing": "Enter a name first.",
        "profile_api_missing": "Enter a key first.",
        "profile_api_key_save_failed": "Could not save.",
        "encryption_missing": "Encryption key not set. Add [encryption] fernet_key in Streamlit Secrets.",
        "back_home": "← Back to Home",
        "back_login": "← Back to Login",

        "login_page_title": "🔐 Login",
        "login_page_desc": "Login with Google to use SC Scan.",
        "login_terms_checkbox": "I have read and accept the Terms & Conditions.",
        "login_read_terms": "📜 Read Terms",
        "login_google": "🔴 Login with Google",
        "terms_page_title": "📜 Terms & Conditions",
        "terms_accept_title": "📜 Accept Terms",
        "terms_accept_checkbox": "I have read and accept the Terms above.",
        "terms_accept_btn": "Complete signup",
        "terms_accepted_msg": "Thank you! You can now use the app.",
        "terms_accept_failed": "Could not save. Please try again.",

        "helpdesk_title": "📚 Helpdesk",
        "helpdesk_body": (
            "**What is SC Scan?**\n"
            "SC Scan is a trading dashboard that scans crypto and US stocks in one click.\n\n"
            "**What you can do:**\n"
            "- **Stock & crypto scan:** pick market (crypto/stocks), timeframe and symbols, then click 'Scan'.\n"
            "- **Top 5 suggestions:** best 5 symbols by score.\n"
            "- **TradingView chart:** live chart of the top symbol.\n"
            "- **AI analysis:** click the button after scan to get a Gemini analysis (needs your API key).\n"
            "- **Coin details, Risk calculator, Watchlist, Journal, Alerts, Paper trading, Social trading, Leaderboard.**\n"
            "- **Telegram bot:** create a code in the Alerts tab, then send `/link your_code` to `@sc_scanbot` to receive price alerts.\n\n"
            "**Not finding something:** send a message via Support; the developer will help.\n\n"
            "**API Key:** https://aistudio.google.com/app/apikey"
        ),
        "support_title": "🆘 Support",
        "support_login_needed": "Login to send a support message.",
        "support_placeholder": "Describe your issue",
        "support_send": "Send",
        "support_sent": "Your message has been sent. The developer will review it.",
        "support_send_failed": "Could not send.",
        "support_write_first": "Write your issue first.",
        "support_previous": "Your previous messages",
        "support_none": "No messages sent yet.",

        "privacy_title": "🔐 Privacy Policy",
        "privacy_body": (
            "- **What we store:** email, name (optional), watchlist, journal, alerts, paper trades, social trades, telegram link, Gemini API key (encrypted).\n"
            "- **How it is protected:** data on Neon PostgreSQL; API key encrypted with Fernet. Secrets are in Streamlit Secrets/Environment Variables, not in code.\n"
            "- **Third parties:** Binance, Yahoo Finance, Alternative.me, CryptoCompare, Google Gemini — their own policies apply.\n"
            "- **What we do not do:** we do not sell your data or share it for ads.\n"
            "- **Deletion:** message Support to request account data deletion."
        ),
        "developer_title": "👨‍💻 Developer",
        "developer_bio": (
            "Python Developer | AI Enthusiast | Creator of SC Scan. "
            "I build intelligent, data-driven web applications with a focus on FinTech and AI. "
            "SC Scan is my attempt to make market analysis simple for everyday traders through "
            "clean architecture, automated testing and a smooth user experience."
        ),
        "developer_links": "Links",

        "admin_title": "🛠️ Admin Panel",
        "admin_only": "This page is only for the admin.",
        "admin_support_messages": "Support messages",
        "admin_no_messages": "No messages.",
        "admin_resolved": "Mark resolved",
        "admin_status": "Status",

        "ai_analyze_btn": "🤖 Run AI analysis",
        "ai_analyze_need_login": "Login with Google for AI analysis.",
        "ai_analyze_need_scan": "Run a scan first.",
        "ai_analyze_need_key": "Your Gemini API Key is not saved. Add it in Profile.",
        "ai_analyze_go_profile": "Go to Profile",
        "ai_analyzing_short": "Aranya is analyzing...",
        "ai_analyze_failed": "AI analysis failed: {err}",
        "ai_analysis_disclaimer": "Add a short reminder that this is not financial advice.",

        "home_welcome": "Welcome",
        "home_sub": "Stock & crypto scan",
        "scan_btn_home": "Scan",
        "guest_limit_hit": "🔒 You have used your 5 guest scans. Login for unlimited scans.",

        "dev_links_label": "Links",

        # ---------- Telegram link (one-time code) ----------
        "tg_title": "Link Telegram bot",
        "tg_intro": "For security the bot is linked with a code created here, not with an e-mail address.",
        "tg_generate_btn": "Generate link code",
        "tg_code_instruction": "Send this message to the bot (@sc_scanbot). The code works for {minutes} minutes and only once:",
        "tg_code_expired": "The code has expired. Generate a new one.",
        "tg_code_failed": "Could not create a code. Please try again shortly.",
        "tg_linked_count": "✅ {n} Telegram chat(s) linked.",
        "tg_not_linked": "No Telegram chat is linked yet.",
        "tg_unlink_btn": "Revoke all Telegram links",
        "tg_unlinked": "All Telegram links were revoked.",
        "tg_old_link_note": "Links made the old way (with an e-mail) were cancelled for security. Link again with a new code.",

        # ---------- Security and limits (part 2) ----------
        "chat_rate_limited": "You have asked too many questions. Please try again in a while.",
        "chat_unavailable": "⚠️ Aranya is unavailable right now. Please try again later.",
        "chat_error": "⚠️ Sorry, I cannot answer right now. Please try again shortly.",
        "support_rate_limited": "You have sent many messages. Please try again in an hour.",
        "too_many_requests": "Too many requests. Please try again in a while.",
        "guest_scan_busy": "Many users are scanning right now. Try again shortly, or log in.",
        "paper_balance": "Cash balance (demo)",
        "paper_insufficient_holding": "You do not hold that much of this symbol, so it cannot be sold.",
    },
}

_PLACEHOLDER_RE = re.compile(r"\{(\w+)\}")


def get_lang() -> str:
    try:
        import streamlit as st
        lang = st.session_state.get("lang", DEFAULT_LANG)
    except Exception:
        lang = DEFAULT_LANG
    return lang if lang in TRANSLATIONS else DEFAULT_LANG


def set_lang(lang: str) -> None:
    if lang not in TRANSLATIONS:
        return
    import streamlit as st
    st.session_state["lang"] = lang


def t(key: str, **kwargs) -> str:
    lang = get_lang()
    text = TRANSLATIONS[lang].get(key) or TRANSLATIONS["en"].get(key) or key
    if kwargs:
        try:
            text = text.format(**kwargs)
        except (KeyError, IndexError, ValueError):
            pass
    return text


def validate_translations() -> List[str]:
    problems: List[str] = []
    langs = list(TRANSLATIONS)
    base = TRANSLATIONS["en"]
    for lang in langs:
        if lang not in SUPPORTED_LANGS:
            problems.append(f"Language '{lang}' missing from config.SUPPORTED_LANGS")
    for lang in langs:
        missing = set(base) - set(TRANSLATIONS[lang])
        extra = set(TRANSLATIONS[lang]) - set(base)
        for key in sorted(missing):
            problems.append(f"[{lang}] missing key: {key}")
        for key in sorted(extra):
            problems.append(f"[{lang}] extra key not in 'en': {key}")
        for key, text in TRANSLATIONS[lang].items():
            if not text.strip():
                problems.append(f"[{lang}] empty text: {key}")
            if key in base:
                if set(_PLACEHOLDER_RE.findall(text)) != set(_PLACEHOLDER_RE.findall(base[key])):
                    problems.append(f"[{lang}] placeholder mismatch: {key}")
    return problems
