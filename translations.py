"""
translations.py — Bengali / English UI text for SC Scan.

Usage in UI code:
    from translations import t
    st.button(t("scan_btn"))
    st.caption(t("scan_done", n=5, seconds=1.2))

Rules:
- Every key must exist in BOTH languages (checked by validate_translations()).
- Placeholders like {n} must be identical in both languages.
- Technical terms (RSI, MACD, SMA, API key) stay in English in Bengali text.
- Numbers are intentionally left in Latin digits (prices/indicators are easier
  to read that way and match what exchanges show).
"""

from __future__ import annotations

import re
from typing import Dict, List

from config import DEFAULT_LANG, SUPPORTED_LANGS

TRANSLATIONS: Dict[str, Dict[str, str]] = {
    # ------------------------------------------------------------------
    # বাংলা
    # ------------------------------------------------------------------
    "bn": {
        # General
        "app_title": "এসসি স্ক্যান",
        "app_tagline": "এক ক্লিকে ক্রিপ্টো ও স্টক স্ক্যান করুন",
        "language": "ভাষা",
        "loading": "লোড হচ্ছে...",
        "footer": "ওপেন-সোর্স প্রজেক্ট • সংস্করণ {version}",

        # Sidebar / settings
        "settings": "সেটিংস",
        "market": "মার্কেট",
        "market_crypto": "ক্রিপ্টো (Binance)",
        "market_stocks": "মার্কিন স্টক (US Stocks)",
        "timeframe": "টাইমফ্রেম",
        "symbols": "সিম্বল নির্বাচন করুন",
        "symbols_help": "সর্বোচ্চ {max} টি সিম্বল একসাথে স্ক্যান করা যাবে।",
        "symbols_limit_warning": "সর্বোচ্চ {max} টি সিম্বল নেওয়া হয়েছে।",
        "custom_symbol": "নিজের সিম্বল যোগ করুন",
        "custom_symbol_help": "যেমন: BTCUSDT অথবা AAPL",

        # Scan
        "scan_btn": "স্ক্যান করুন",
        "scanning": "স্ক্যান চলছে...",
        "scan_done": "{n} টি সিম্বল স্ক্যান সম্পন্ন ({seconds} সেকেন্ডে)।",
        "no_symbols": "অন্তত একটি সিম্বল নির্বাচন করুন।",
        "no_results": "কোনো ফলাফল পাওয়া যায়নি।",
        "results_title": "স্ক্যান ফলাফল",
        "last_updated": "সর্বশেষ আপডেট: {time}",

        # Result table columns
        "col_symbol": "সিম্বল",
        "col_price": "দাম",
        "col_change": "পরিবর্তন",
        "col_rsi": "RSI",
        "col_macd": "MACD",
        "col_sma": "SMA",
        "col_signal": "সিগন্যাল",
        "col_score": "স্কোর",

        # Signals (key = "signal_" + id from config.SIGNAL_*)
        "signal_buy": "কেনার সংকেত",
        "signal_sell": "বিক্রির সংকেত",
        "signal_neutral": "নিরপেক্ষ",

        # Indicator explanations
        "rsi_oversold": "RSI অতিবিক্রীত (Oversold)",
        "rsi_overbought": "RSI অতিক্রীত (Overbought)",
        "rsi_neutral": "RSI স্বাভাবিক",
        "macd_bullish": "MACD ঊর্ধ্বমুখী (Bullish)",
        "macd_bearish": "MACD নিম্নমুখী (Bearish)",
        "sma_above": "দাম SMA-এর উপরে",
        "sma_below": "দাম SMA-এর নিচে",
        "reasons": "কারণ",
        "how_it_works": "এই সিগন্যাল কীভাবে তৈরি হয়?",
        "how_it_works_body": (
            "RSI, MACD ও SMA — এই তিনটি জনপ্রিয় ইন্ডিকেটরের নিয়মভিত্তিক "
            "হিসাব থেকে একটি স্কোর তৈরি হয়। এটি ভবিষ্যৎ দামের নিশ্চয়তা "
            "দেয় না।"
        ),

        # Premium / AI
        "premium": "প্রিমিয়াম",
        "ai_section_title": "AI বিশ্লেষক (Premium)",
        "ai_analyzer_btn": "AI বিশ্লেষণ করুন",
        "ai_analyzing": "AI বিশ্লেষণ করছে...",
        "ai_provider": "AI প্রোভাইডার",
        "ai_key_label": "আপনার AI API key",
        "ai_key_help": (
            "আপনার key শুধু এই সেশনের মেমরিতে থাকে। এটি সার্ভারে সেভ বা "
            "লগ করা হয় না।"
        ),
        "ai_key_placeholder": "এখানে API key পেস্ট করুন",
        "ai_key_missing": "AI বিশ্লেষণের জন্য সাইডবারে আপনার API key দিন।",
        "ai_key_source_user": "আপনার নিজের API key ব্যবহার হচ্ছে।",
        "ai_key_source_hosted": "হোস্টেড ভার্সনের key ব্যবহার হচ্ছে (সীমিত ব্যবহার)।",
        "ai_quota_left": "এই সেশনে আর {n} বার AI বিশ্লেষণ করা যাবে।",
        "ai_quota_exceeded": (
            "এই সেশনের AI ব্যবহারের সীমা শেষ। নিজের API key দিলে সীমা থাকবে না।"
        ),
        "ai_run_scan_first": "AI বিশ্লেষণের আগে একটি স্ক্যান চালান।",
        "ai_error": "AI বিশ্লেষণ ব্যর্থ হয়েছে। কিছুক্ষণ পরে আবার চেষ্টা করুন।",
        "ai_invalid_key": "API key সঠিক নয় অথবা মেয়াদোত্তীর্ণ।",
        "ai_provider_unavailable": "এই AI প্রোভাইডার এখনো চালু হয়নি।",
        "ai_result_title": "AI বিশ্লেষণের ফলাফল",
        "ai_get_key_hint": "API key কোথায় পাবেন?",

        # Errors
        "error_generic": "কিছু একটা সমস্যা হয়েছে। আবার চেষ্টা করুন।",
        "error_network": "ইন্টারনেট সংযোগ বা সার্ভারে সমস্যা। আবার চেষ্টা করুন।",
        "error_data_fetch": "{symbol}-এর ডেটা আনা যায়নি।",
        "error_not_enough_data": "{symbol}-এর জন্য যথেষ্ট ডেটা নেই।",
        "error_binance_blocked": (
            "Binance এই সার্ভার থেকে অ্যাক্সেস ব্লক করেছে। "
            "অ্যাপটি লোকালি চালিয়ে দেখুন।"
        ),
        "error_rate_limited": "ডেটা সোর্স সাময়িকভাবে সীমা অতিক্রম করেছে। একটু পরে চেষ্টা করুন।",
        "error_invalid_symbol": "অবৈধ সিম্বল: {symbol}",

        # Disclaimer
        "disclaimer_title": "সতর্কবার্তা",
        "disclaimer": (
            "এই অ্যাপ শুধু শিক্ষা ও তথ্যের উদ্দেশ্যে। এটি আর্থিক বা "
            "বিনিয়োগ পরামর্শ নয়। ট্রেডিংয়ে ঝুঁকি আছে, আপনি আপনার "
            "পুঁজির সবটুকু হারাতে পারেন। নিজে গবেষণা করে সিদ্ধান্ত নিন।"
        ),
        "ai_disclaimer": (
            "AI-এর বিশ্লেষণ ভুল বা অসম্পূর্ণ হতে পারে। এটিকে চূড়ান্ত "
            "সিদ্ধান্তের ভিত্তি হিসেবে ব্যবহার করবেন না।"
        ),
    },

    # ------------------------------------------------------------------
    # English
    # ------------------------------------------------------------------
    "en": {
        # General
        "app_title": "SC Scan",
        "app_tagline": "Scan crypto and stocks in one click",
        "language": "Language",
        "loading": "Loading...",
        "footer": "Open-source project • Version {version}",

        # Sidebar / settings
        "settings": "Settings",
        "market": "Market",
        "market_crypto": "Crypto (Binance)",
        "market_stocks": "US Stocks",
        "timeframe": "Timeframe",
        "symbols": "Select symbols",
        "symbols_help": "You can scan up to {max} symbols at once.",
        "symbols_limit_warning": "Limited to {max} symbols.",
        "custom_symbol": "Add your own symbol",
        "custom_symbol_help": "e.g. BTCUSDT or AAPL",

        # Scan
        "scan_btn": "Scan",
        "scanning": "Scanning...",
        "scan_done": "Scanned {n} symbols in {seconds} seconds.",
        "no_symbols": "Select at least one symbol.",
        "no_results": "No results found.",
        "results_title": "Scan results",
        "last_updated": "Last updated: {time}",

        # Result table columns
        "col_symbol": "Symbol",
        "col_price": "Price",
        "col_change": "Change",
        "col_rsi": "RSI",
        "col_macd": "MACD",
        "col_sma": "SMA",
        "col_signal": "Signal",
        "col_score": "Score",

        # Signals (key = "signal_" + id from config.SIGNAL_*)
        "signal_buy": "Buy signal",
        "signal_sell": "Sell signal",
        "signal_neutral": "Neutral",

        # Indicator explanations
        "rsi_oversold": "RSI oversold",
        "rsi_overbought": "RSI overbought",
        "rsi_neutral": "RSI neutral",
        "macd_bullish": "MACD bullish",
        "macd_bearish": "MACD bearish",
        "sma_above": "Price above SMA",
        "sma_below": "Price below SMA",
        "reasons": "Reasons",
        "how_it_works": "How is this signal generated?",
        "how_it_works_body": (
            "A score is built from rule-based readings of three popular "
            "indicators: RSI, MACD and SMA. It does not guarantee future "
            "price movement."
        ),

        # Premium / AI
        "premium": "Premium",
        "ai_section_title": "AI Analyzer (Premium)",
        "ai_analyzer_btn": "Run AI analysis",
        "ai_analyzing": "AI is analyzing...",
        "ai_provider": "AI provider",
        "ai_key_label": "Your AI API key",
        "ai_key_help": (
            "Your key stays in this session's memory only. It is never saved "
            "or logged on the server."
        ),
        "ai_key_placeholder": "Paste your API key here",
        "ai_key_missing": "Enter your API key in the sidebar to use AI analysis.",
        "ai_key_source_user": "Using your own API key.",
        "ai_key_source_hosted": "Using the hosted version's key (limited usage).",
        "ai_quota_left": "{n} AI analyses left in this session.",
        "ai_quota_exceeded": (
            "AI usage limit for this session reached. Add your own API key "
            "to remove the limit."
        ),
        "ai_run_scan_first": "Run a scan before using AI analysis.",
        "ai_error": "AI analysis failed. Please try again shortly.",
        "ai_invalid_key": "The API key is invalid or expired.",
        "ai_provider_unavailable": "This AI provider is not available yet.",
        "ai_result_title": "AI analysis result",
        "ai_get_key_hint": "Where do I get an API key?",

        # Errors
        "error_generic": "Something went wrong. Please try again.",
        "error_network": "Network or server problem. Please try again.",
        "error_data_fetch": "Could not fetch data for {symbol}.",
        "error_not_enough_data": "Not enough data for {symbol}.",
        "error_binance_blocked": (
            "Binance blocks access from this server. Try running the app "
            "locally."
        ),
        "error_rate_limited": "The data source is rate-limiting requests. Try again soon.",
        "error_invalid_symbol": "Invalid symbol: {symbol}",

        # Disclaimer
        "disclaimer_title": "Disclaimer",
        "disclaimer": (
            "This app is for education and information only. It is not "
            "financial or investment advice. Trading involves risk and you "
            "can lose all of your capital. Do your own research."
        ),
        "ai_disclaimer": (
            "AI analysis can be wrong or incomplete. Do not use it as the "
            "sole basis for a decision."
        ),
    },
}

_PLACEHOLDER_RE = re.compile(r"\{(\w+)\}")


# ----------------------------------------------------------------------
# Language state helpers
# ----------------------------------------------------------------------
def get_lang() -> str:
    """Current UI language ('bn' or 'en'). Falls back to DEFAULT_LANG.

    Streamlit is imported lazily so this module can be unit-tested without it.
    """
    try:
        import streamlit as st

        lang = st.session_state.get("lang", DEFAULT_LANG)
    except Exception:  # not running inside Streamlit (e.g. tests)
        lang = DEFAULT_LANG
    return lang if lang in TRANSLATIONS else DEFAULT_LANG


def set_lang(lang: str) -> None:
    """Set the UI language in Streamlit session state."""
    if lang not in TRANSLATIONS:
        return
    import streamlit as st

    st.session_state["lang"] = lang


def t(key: str, **kwargs) -> str:
    """Translate `key` into the current language.

    Fallback order: current language -> English -> the key itself.
    A missing key or placeholder never crashes the app.
    """
    lang = get_lang()
    text = TRANSLATIONS[lang].get(key) or TRANSLATIONS["en"].get(key) or key
    if kwargs:
        try:
            text = text.format(**kwargs)
        except (KeyError, IndexError, ValueError):
            pass  # show the raw text rather than crash
    return text


# ----------------------------------------------------------------------
# Self-check (also used by tests/test_translations.py later)
# ----------------------------------------------------------------------
def validate_translations() -> List[str]:
    """Return a list of problems; an empty list means all good."""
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
                if set(_PLACEHOLDER_RE.findall(text)) != set(
                    _PLACEHOLDER_RE.findall(base[key])
                ):
                    problems.append(f"[{lang}] placeholder mismatch: {key}")

    return problems


if __name__ == "__main__":
    issues = validate_translations()
    if issues:
        print("\n".join(issues))
        raise SystemExit(1)
    print(f"OK — {len(TRANSLATIONS['en'])} keys in {len(TRANSLATIONS)} languages.")
