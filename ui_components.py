"""
ui_components.py — everything the user sees.
"""

from __future__ import annotations
import re
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Callable, Dict, List, Optional, Sequence, Tuple

import pandas as pd
import streamlit as st
import streamlit.components.v1 as components
from streamlit_extras.stylable_container import stylable_container

from ai_analyzer import AIAnalysis, AIStatus, enabled_providers, get_ai_status
from analysis import AnalysisResult, signal_from_score
from config import (
    APP_ICON, APP_VERSION, BENGALI_FONT_CSS, CRYPTO_TIMEFRAMES, DEFAULT_CRYPTO_SYMBOLS,
    DEFAULT_LANG, DEFAULT_MARKET, DEFAULT_STOCK_SYMBOLS, DEFAULT_TIMEFRAME, MARKET_CRYPTO,
    MARKETS, MAX_SYMBOLS_PER_SCAN, REPO_URL, RSI_OVERBOUGHT, RSI_OVERSOLD, SIGNAL_BUY,
    SIGNAL_NEUTRAL, SIGNAL_SELL, STOCK_TIMEFRAMES, SUPPORTED_LANGS,
)
from secrets_manager import provider_config, user_key_state_name
from translations import get_lang, t
from market_extras import fetch_fear_and_greed, get_news_sentiment
import database as db
import google.generativeai as genai

@dataclass(frozen=True)
class Settings:
    market: str
    timeframe: str
    symbols: Tuple[str, ...]
    skip_open_candle: bool
    provider: Optional[str]
    ai_status: AIStatus

@dataclass
class ScanState:
    market: str
    timeframe: str
    results: List[AnalysisResult]
    errors: List[Tuple[str, Dict[str, str]]]
    skipped: List[str]
    requested: int
    seconds: float
    finished_at: datetime

_SPLIT_RE = re.compile(r"[,\s;]+")

def parse_custom_symbols(text: str, limit: int = MAX_SYMBOLS_PER_SCAN * 2) -> List[str]:
    if not isinstance(text, str): return []
    tokens = [tok.strip().upper() for tok in _SPLIT_RE.split(text) if tok.strip()]
    return tokens[:limit]

def merge_symbols(selected: Sequence[str], custom: Sequence[str]) -> Tuple[str, ...]:
    seen: List[str] = []
    for symbol in [*selected, *custom]:
        symbol = str(symbol).strip().upper()
        if symbol and symbol not in seen: seen.append(symbol)
    return tuple(seen)

def format_price(value: Optional[float]) -> str:
    if value is None or pd.isna(value): return "—"
    absolute = abs(value)
    if absolute >= 1000: return f"{value:,.2f}"
    if absolute >= 1: return f"{value:,.4f}"
    return f"{value:.8f}"

def format_time(moment: datetime) -> str:
    try:
        from zoneinfo import ZoneInfo
        local = moment.astimezone(ZoneInfo("Asia/Dhaka"))
        return local.strftime("%Y-%m-%d %H:%M") + " (UTC+6)"
    except Exception:
        return moment.astimezone(timezone.utc).strftime("%Y-%m-%d %H:%M") + " (UTC)"

def _columns() -> Dict[str, str]:
    return {
        "symbol": t("col_symbol"), "price": t("col_price"), "change": t("col_change"),
        "rsi": t("col_rsi"), "macd": t("col_macd"), "sma": t("col_sma"),
        "signal": t("col_signal"), "score": t("col_score"), "reasons": t("reasons"),
    }

_SIGNAL_EMOJI = {SIGNAL_BUY: "🟢", SIGNAL_SELL: "🔴", SIGNAL_NEUTRAL: "⚪"}

def build_results_frame(results: Sequence[AnalysisResult]) -> pd.DataFrame:
    c = _columns()
    rows = []
    for r in results:
        rows.append({
            c["symbol"]: r.symbol, c["price"]: r.price, c["change"]: r.change_pct,
            c["rsi"]: r.rsi, c["macd"]: r.macd_hist, c["sma"]: r.sma_slow,
            c["signal"]: f"{_SIGNAL_EMOJI.get(r.signal, '')} {t(r.signal_key)}".strip(),
            c["score"]: r.score, c["reasons"]: " • ".join(t(reason.key) for reason in r.reasons),
        })
    frame = pd.DataFrame(rows, columns=list(c.values()))
    for key in ("price", "change", "rsi", "macd", "sma"):
        frame[c[key]] = pd.to_numeric(frame[c[key]], errors="coerce")
    return frame

_GREEN_BG = "background-color: rgba(34, 197, 94, 0.25)"
_RED_BG = "background-color: rgba(239, 68, 68, 0.25)"
_GRAY_BG = "background-color: rgba(148, 163, 184, 0.18)"
_GREEN_TEXT = "color: #16a34a"
_RED_TEXT = "color: #dc2626"
_SIGNAL_CSS = {SIGNAL_BUY: _GREEN_BG, SIGNAL_SELL: _RED_BG, SIGNAL_NEUTRAL: _GRAY_BG}

def _sign_color(value) -> str:
    if value is None or pd.isna(value) or value == 0: return ""
    return _GREEN_TEXT if value > 0 else _RED_TEXT

def _rsi_color(value) -> str:
    if value is None or pd.isna(value): return ""
    if value < RSI_OVERSOLD: return _GREEN_BG
    if value > RSI_OVERBOUGHT: return _RED_BG
    return ""

def _map_cells(styler, func: Callable, subset: List[str]):
    mapper = getattr(styler, "map", None) or styler.applymap
    return mapper(func, subset=subset)

def style_results_frame(frame: pd.DataFrame):
    c = _columns()
    def signal_cells(row: pd.Series) -> List[str]:
        css = _SIGNAL_CSS[signal_from_score(int(row[c["score"]]))]
        return [css if name in (c["signal"], c["score"]) else "" for name in row.index]
    styler = frame.style.format({
        c["price"]: format_price, c["sma"]: format_price, c["change"]: lambda v: f"{v:+.2f}%",
        c["rsi"]: "{:.1f}", c["macd"]: "{:+.4g}", c["score"]: "{:+d}",
    }, na_rep="—")
    styler = _map_cells(styler, _sign_color, [c["change"], c["macd"]])
    styler = _map_cells(styler, _rsi_color, [c["rsi"]])
    return styler.apply(signal_cells, axis=1)

def init_state() -> None:
    db.init_db()
    st.session_state.setdefault("lang", DEFAULT_LANG)
    st.session_state.setdefault("guest_scans", 0)
    # চ্যাটের মেসেজ সেভ করার জন্য
    st.session_state.setdefault("chat_messages", [])

def inject_styles() -> None:
    st.markdown(BENGALI_FONT_CSS, unsafe_allow_html=True)
    st.markdown("""
    <style>
    .stApp { background-color: #0b0e14; color: #e2e8f0; }
    div.css-1r6slb0, div.stTabs { background-color: #151a24; border-radius: 15px; padding: 15px; border: 1px solid #2a3441; }
    .stButton>button { background-color: #6366f1; color: white; border-radius: 10px; width: 100%; }
    [data-testid="stSidebar"] { background-color: #151a24; }
    .top-card { background-color: #1e2532; padding: 15px; border-radius: 10px; border-left: 5px solid #10b981; margin-bottom: 10px; }
    .top-card.sell { border-left-color: #ef4444; }
    .top-card.neutral { border-left-color: #f59e0b; }
    </style>
    """, unsafe_allow_html=True)

def render_header() -> None:
    st.title(f"{APP_ICON} {t('app_title')}")
    st.caption(t("app_tagline"))
    st.info(t("disclaimer"), icon="⚠️")

def render_footer() -> None:
    st.divider()
    st.caption(f"{t('footer', version=APP_VERSION)} • [GitHub]({REPO_URL})")

def _market_label(market: str) -> str:
    return t(f"market_{market}")

def render_auth_sidebar() -> bool:
    with st.sidebar:
        st.markdown("### 👤 একাউন্ট")
        if not st.user.is_logged_in:
            with stylable_container(key="google_btn_container", css_styles="""
                    button { background-color: white !important; color: #3c4043 !important; border: 1px solid #dadce0 !important; border-radius: 20px !important; font-weight: 500 !important; width: 100% !important; padding: 10px !important; }
                """):
                if st.button("Continue with Google", key="google_login_btn"): st.login()
            return False
        else:
            st.success(f"স্বাগতম, {st.user.name}!")
            st.caption(f"ইমেইল: {st.user.email}")
            if not db.login_user(st.user.email, "google_user_placeholder"): db.register_user(st.user.email, "google_user_placeholder")
            if st.button("লগআউট"): st.logout(); st.rerun()
            return True

def render_tradingview_chart(symbol: str):
    tv_symbol = f"BINANCE:{symbol}" if "USDT" in symbol else symbol
    html_code = f"""
    <div class="tradingview-widget-container" style="height: 100%; width: 100%;">
      <div id="tradingview_12345" style="height: 100%; width: 100%;"></div>
      <script type="text/javascript" src="https://s3.tradingview.com/tv.js"></script>
      <script type="text/javascript">
      new TradingView.widget({{
      "autosize": true, "symbol": "{tv_symbol}", "interval": "60", "timezone": "Asia/Dhaka",
      "theme": "dark", "style": "1", "locale": "en", "toolbar_bg": "#151a24",
      "enable_publishing": false, "hide_side_toolbar": false, "allow_symbol_change": true,
      "container_id": "tradingview_12345"
    }});
      </script>
    </div>
    """
    components.html(html_code, height=450)

def render_chat_tab() -> None:
    """অ্যাপের ভেতরে অরন্যা চ্যাটবট"""
    st.markdown("### 🤖 অরন্যা - আপনার ট্রেডিং অ্যাসিস্ট্যান্ট")
    
    # চ্যাট হিস্ট্রি দেখানো
    for message in st.session_state["chat_messages"]:
        with st.chat_message(message["role"]):
            st.markdown(message["content"])

    # নতুন মেসেজ নেওয়া
    if prompt := st.chat_input("অরন্যাকে যেকোনো প্রশ্ন করুন..."):
        # ইউজারের মেসেজ সেভ ও দেখানো
        st.session_state["chat_messages"].append({"role": "user", "content": prompt})
        with st.chat_message("user"):
            st.markdown(prompt)

        # জেমিনাই এপিআই চেক
        api_key = st.secrets.get("GEMINI_API_KEY", None) or st.session_state.get("GEMINI_API_KEY")
        
        with st.chat_message("assistant"):
            if not api_key:
                st.error("⚠️ দুঃখিত, জেমিনাই এপিআই কী পাওয়া যায়নি। সাইডবারে আপনার API Key দিন অথবা Secrets-এ সেট করুন।")
                return
            
            try:
                genai.configure(api_key=api_key)
                model = genai.GenerativeModel('gemini-3.5-flash-lite')
                
                # ইউজারের ইমেইল এবং ওয়াচলিস্ট কনটেক্সট দেওয়া
                user_email = st.user.email if st.user.is_logged_in else "Not Linked"
                watchlist = db.get_watchlist_db(user_email) if st.user.is_logged_in else []
                
                context_prompt = f"""
                You are Aranya (অরন্যা), an intelligent AI trading assistant for the SC Scan app.
                User Email: {user_email}
                User Watchlist: {', '.join(watchlist) if watchlist else 'Empty'}
                User Question: {prompt}
                Answer in Bengali.
                """
                
                with st.spinner("অরন্যা ভাবছে..."):
                    response = model.generate_content(context_prompt)
                    ai_reply = response.text
                    
                st.markdown(ai_reply)
                st.session_state["chat_messages"].append({"role": "assistant", "content": ai_reply})
                
            except Exception as e:
                st.error(f"এরর: {e}")

def render_watchlist_tab() -> None:
    st.markdown("### ⭐ আপনার ওয়াচলিস্ট")
    if not st.user.is_logged_in: st.warning("ওয়াচলিস্ট দেখতে দয়া করে গুগল দিয়ে লগইন করুন।"); return
    watchlist = db.get_watchlist_db(st.user.email)
    if not watchlist: st.info("আপনার ওয়াচলিস্টে কোনো সিম্বল নেই।"); return
    st.write("আপনি নিচের সিম্বলগুলো সেভ করেছেন:")
    for i, symbol in enumerate(watchlist):
        col1, col2 = st.columns([4, 1])
        col1.write(f"**{symbol}**")
        if col2.button("মুছুন", key=f"del_wl_{i}"): db.remove_from_watchlist_db(st.user.email, symbol); st.rerun()

def add_to_watchlist(symbol: str):
    if st.user.is_logged_in:
        if db.add_to_watchlist_db(st.user.email, symbol): st.toast(f"{symbol} ওয়াচলিস্টে যোগ হয়েছে!")
        else: st.toast(f"{symbol} আগে থেকেই ওয়াচলিস্টে আছে!")
    else: st.warning("ওয়াচলিস্টে যোগ করতে দয়া করে গুগল দিয়ে লগইন করুন।")

def render_journal_tab() -> None:
    st.markdown("### 📝 ট্রেডিং জার্নাল")
    if not st.user.is_logged_in: st.warning("ট্রেডিং জার্নাল ব্যবহার করতে দয়া করে লগইন করুন।"); return
    with st.form("journal_form"):
        st.write("নতুন ট্রেড যোগ করুন:")
        col1, col2, col3 = st.columns(3)
        symbol = col1.text_input("সিম্বল", key="j_symbol")
        trade_type = col2.selectbox("ধরন", ["BUY", "SELL"], key="j_type")
        price = col3.number_input("দাম", min_value=0.0, step=1.0, key="j_price")
        notes = st.text_area("নোট (ঐচ্ছিক)")
        submitted = st.form_submit_button("সেভ করুন")
        if submitted and symbol and price > 0:
            if db.add_journal_entry(st.user.email, symbol, trade_type, price, notes): st.success("জার্নালে সেভ হয়েছে!")
            else: st.error("সেভ করতে সমস্যা হয়েছে।")
    st.divider()
    st.write("আপনার পুরনো ট্রেডগুলো:")
    entries = db.get_journal_entries(st.user.email)
    if not entries.empty: st.dataframe(entries[["created_at", "symbol", "trade_type", "price", "notes"]], hide_index=True)
    else: st.info("কোনো ট্রেড সেভ করা নেই।")

def render_alerts_tab() -> None:
    st.markdown("### 🔔 প্রাইস অ্যালার্ট")
    if not st.user.is_logged_in: st.warning("প্রাইস অ্যালার্ট ব্যবহার করতে দয়া করে লগইন করুন।"); return
    with st.form("alert_form"):
        st.write("নতুন অ্যালার্ট সেট করুন:")
        col1, col2, col3 = st.columns(3)
        symbol = col1.text_input("সিম্বল (যেমন: BTCUSDT)", key="a_symbol")
        condition = col2.selectbox("শর্ত", ["উপরে গেলে (>)" , "নিচে নামলে (<)"], key="a_cond")
        target_price = col3.number_input("টার্গেট দাম", min_value=0.0, step=1.0, key="a_price")
        submitted = st.form_submit_button("অ্যালার্ট সেভ করুন")
        if submitted and symbol and target_price > 0:
            cond_str = "above" if "উপরে" in condition else "below"
            if db.add_alert(st.user.email, symbol, target_price, cond_str): st.success("অ্যালার্ট সেভ হয়েছে!")
            else: st.error("সেভ করতে সমস্যা হয়েছে।")
    st.divider()
    st.write("আপনার সক্রিয় অ্যালার্টগুলো:")
    alerts = db.get_alerts(st.user.email)
    if not alerts.empty:
        for index, row in alerts.iterrows():
            col1, col2, col3, col4 = st.columns([2, 2, 1, 1])
            col1.write(f"**{row['symbol']}**")
            col2.write(f"{'উপরে' if row['condition'] == 'above' else 'নিচে'} → {row['target_price']}")
            col3.write(f"অবস্থা: অপেক্ষমাণ")
            if col4.button("মুছুন", key=f"del_alert_{row['id']}"): db.remove_alert(st.user.email, row['id']); st.rerun()
    else: st.info("কোনো অ্যালার্ট সেট করা নেই।")

def render_paper_trading_tab() -> None:
    st.markdown("### 🎯 পেপার ট্রেডিং (ডেমো)")
    st.info("💡 এখানে আপনি ডেমো ট্রেড করতে পারবেন। এটি আসল টাকা নয়।")
    if not st.user.is_logged_in: st.warning("পেপার ট্রেডিং ব্যবহার করতে দয়া করে লগইন করুন।"); return
    
    balance = 10000.0
    with st.form("paper_trade_form"):
        st.write("নতুন ডেমো ট্রেড:")
        col1, col2, col3 = st.columns(3)
        symbol = col1.text_input("সিম্বল (যেমন: BTCUSDT)", key="p_symbol")
        trade_type = col2.selectbox("ধরন", ["BUY", "SELL"], key="p_type")
        price = col3.number_input("ট্রেড প্রাইস", min_value=0.0, step=1.0, key="p_price")
        quantity = st.number_input("কতটুকু কিনতে/বেচতে চান (পরিমাণ)", min_value=0.0, step=0.1, key="p_qty")
        submitted = st.form_submit_button("ট্রেড করুন")
        if submitted and symbol and price > 0 and quantity > 0:
            total_cost = price * quantity
            if total_cost > balance: st.error("আপনার পর্যাপ্ত ব্যালেন্স নেই।")
            else:
                if db.add_paper_trade(st.user.email, symbol, trade_type, price, quantity): st.success(f"সফলভাবে {trade_type} ট্রেড করা হয়েছে!")
                else: st.error("ট্রেড সেভ করতে সমস্যা হয়েছে।")
    st.divider()
    st.write("আপনার ডেমো ট্রেড হিস্ট্রি:")
    trades = db.get_paper_trades(st.user.email)
    if not trades.empty: st.dataframe(trades[["created_at", "symbol", "trade_type", "price", "quantity"]], hide_index=True)
    else: st.info("কোনো ডেমো ট্রেড করা নেই।")

def render_leaderboard() -> None:
    st.markdown("### 🏆 টপ ট্রেডার লিডারবোর্ড")
    st.info("💡 এই লিডারবোর্ডটি ডেমো ডেটার ওপর ভিত্তি করে তৈরি। ভবিষ্যতে আসল ট্রেডিং ডেটা যুক্ত হবে।")
    demo_leaders = [
        {"Rank": 1, "Name": "Rahim", "Profit": "$1,250", "Win Rate": "78%"},
        {"Rank": 2, "Name": "Karim", "Profit": "$980", "Win Rate": "65%"},
        {"Rank": 3, "Name": "Sohan", "Profit": "$850", "Win Rate": "62%"},
        {"Rank": 4, "Name": "Ayesha", "Profit": "$720", "Win Rate": "60%"},
        {"Rank": 5, "Name": "Tanvir", "Profit": "$500", "Win Rate": "55%"},
    ]
    st.dataframe(pd.DataFrame(demo_leaders), hide_index=True)

def render_extra_features(scan: Optional[ScanState]) -> None:
    st.divider()
    col1, col2 = st.columns(2)
    with col1:
        st.markdown("### 😨 ফিয়ার অ্যান্ড গ্রিডি")
        fng_value, fng_class = fetch_fear_and_greed()
        st.metric(label="মার্কেট সেন্টিমেন্ট", value=f"{fng_value} - {fng_class}")
        st.progress(fng_value / 100)
    with col2:
        st.markdown("### 🧮 পোর্টফোলিও ক্যালকুলেটর")
        budget = st.number_input("আপনার বাজেট (USDT):", min_value=1.0, value=100.0, step=10.0)
        if scan and scan.results:
            top_coin = scan.results[0]
            if top_coin.price > 0: st.success(f"{budget} USDT দিয়ে আপনি প্রায় **{budget / top_coin.price:.4f} {top_coin.symbol}** কিনতে পারবেন।")
    if scan and scan.results:
        st.markdown(f"### 📰 নিউজ সেন্টিমেন্ট ({scan.results[0].symbol})")
        sentiment, news_text = get_news_sentiment(scan.results[0].symbol)
        st.info(f"**{sentiment}** - {news_text}")
    st.divider()
    st.markdown("### 📧 ডেইলি টপ পিকস সাবস্ক্রাইব করুন")
    if st.user.is_logged_in:
        if st.button("আমার ইমেইল সাবস্ক্রাইব করুন"):
            if db.subscribe_newsletter(st.user.email): st.success("সাবস্ক্রাইব সফল হয়েছে!")
    else: st.info("সাবস্ক্রাইব করতে লগইন করুন।")

def render_admin_panel() -> None:
    if st.user.is_logged_in and st.user.email == "your_email@gmail.com": # আপনার ইমেইল দিন
        st.sidebar.divider()
        with st.sidebar.expander("🛠️ অ্যাডমিন প্যানেল"):
            st.write("নিউজলেটার সাবস্ক্রাইবার:")
            subs = db.get_all_subscribers()
            if not subs.empty: st.dataframe(subs, hide_index=True)
            else: st.info("কোনো সাবস্ক্রাইবার নেই।")

def render_sidebar() -> Settings:
    with st.sidebar:
        st.header(t("settings"))
        st.radio(t("language"), options=list(SUPPORTED_LANGS), format_func=lambda code: SUPPORTED_LANGS[code], key="lang", horizontal=True)
        st.divider()
        market = st.selectbox(t("market"), options=list(MARKETS), format_func=_market_label, key="market")
        timeframes = CRYPTO_TIMEFRAMES if market == MARKET_CRYPTO else STOCK_TIMEFRAMES
        timeframe = st.selectbox(t("timeframe"), options=timeframes, index=timeframes.index(DEFAULT_TIMEFRAME) if DEFAULT_TIMEFRAME in timeframes else 0, key=f"timeframe_{market}")
        defaults = DEFAULT_CRYPTO_SYMBOLS if market == MARKET_CRYPTO else DEFAULT_STOCK_SYMBOLS
        if st.button("সব সিম্বল সিলেক্ট করুন", key=f"select_all_{market}"): st.session_state[f"symbols_{market}"] = defaults
        selected = st.multiselect(t("symbols"), options=defaults, max_selections=MAX_SYMBOLS_PER_SCAN, key=f"symbols_{market}")
        custom_text = st.text_input(t("custom_symbol"), key=f"custom_{market}")
        skip_open = st.checkbox(t("skip_open_candle"), key="skip_open_candle")
        symbols = merge_symbols(selected, parse_custom_symbols(custom_text))
        st.divider()
        provider, ai_status = _render_ai_settings()
        render_admin_panel()
    return Settings(market=market, timeframe=timeframe, symbols=symbols, skip_open_candle=bool(skip_open), provider=provider, ai_status=ai_status)

def _render_ai_settings() -> Tuple[Optional[str], AIStatus]:
    st.subheader(t("ai_section_title"))
    providers = enabled_providers()
    if not providers: return None, AIStatus(False, "ai_provider_unavailable", None, None)
    provider = providers[0]
    st.caption(f"{t('ai_provider')}: {provider_config(provider)['label']}")
    # এখানে API Key ইনপুট নেওয়া হচ্ছে
    st.text_input(t("ai_key_label"), type="password", key=user_key_state_name(provider))
    status = get_ai_status(provider)
    if not status.ready: st.error(f"AI স্ট্যাটাস: {status.message_key}")
    return provider, status

def render_top_suggestions(results: Sequence[AnalysisResult]) -> None:
    if not results: return
    st.markdown("### 🏆 টপ ৫ ট্রেডিং সাজেশন")
    for r in results[:5]:
        card_class = "top-card"
        if r.signal == SIGNAL_SELL: card_class += " sell"
        elif r.signal == SIGNAL_NEUTRAL: card_class += " neutral"
        emoji = _SIGNAL_EMOJI.get(r.signal, "")
        color = "#10b981" if r.signal == SIGNAL_BUY else ("#ef4444" if r.signal == SIGNAL_SELL else "#f59e0b")
        col1, col2 = st.columns([4, 1])
        with col1:
            html = f"""
            <div class="{card_class}">
                <div style="display: flex; justify-content: space-between; align-items: center;">
                    <div><h4 style="margin: 0; font-size: 18px;">{r.symbol}</h4><span style="color: #94a3b8; font-size: 14px;">স্কোর: {r.score} / 5</span></div>
                    <div style="text-align: right;"><h4 style="margin: 0; color: {color}; font-size: 16px;">{emoji} {t(r.signal_key)}</h4><span style="color: #94a3b8; font-size: 14px;">দাম: ${format_price(r.price)}</span></div>
                </div>
            </div>
            """
            st.markdown(html, unsafe_allow_html=True)
        with col2:
            st.write("") 
            if st.button("⭐", key=f"wl_{r.symbol}"): add_to_watchlist(r.symbol); st.rerun()

def render_scan(scan: Optional[ScanState]) -> None:
    if scan is None: st.info(t("start_hint")); return
    render_top_suggestions(scan.results)
    st.divider()
    st.subheader("সম্পূর্ণ স্ক্যান ফলাফল")
    if scan.results:
        counts = {sig: sum(1 for r in scan.results if r.signal == sig) for sig in (SIGNAL_BUY, SIGNAL_NEUTRAL, SIGNAL_SELL)}
        columns = st.columns(3)
        for column, sig in zip(columns, (SIGNAL_BUY, SIGNAL_NEUTRAL, SIGNAL_SELL)):
            column.metric(f"{_SIGNAL_EMOJI[sig]} {t(f'signal_{sig}')}", counts[sig])
        st.dataframe(style_results_frame(build_results_frame(scan.results)), hide_index=True)

def _escape_for_markdown(text: str) -> str: return text.replace("$", "\\$")

def render_ai_panel(scan: Optional[ScanState], status: AIStatus, result: Optional[AIAnalysis], error_key: Optional[str], error_detail: Optional[str] = None) -> bool:
    st.divider()
    st.subheader(t("ai_section_title"))
    if not st.user.is_logged_in: st.warning("🔒 এই ফিচারটি ব্যবহার করতে দয়া করে গুগল দিয়ে লগইন করুন।"); return False
    if scan is None or not scan.results: st.info(t("ai_run_scan_first")); return False
    if not status.ready: st.error(f"❌ AI প্রস্তুত নয়। কারণ: {t(status.message_key)}"); return False
    clicked = st.button(t("ai_analyzer_btn"), key="ai_btn")
    if error_key: st.error(t(error_key, error_detail=error_detail))
    if result is not None:
        with st.container(border=True):
            st.markdown(f"**{t('ai_result_title')}**")
            st.markdown(_escape_for_markdown(result.text))
        st.caption(t("ai_disclaimer"))
    return clickedclicked
