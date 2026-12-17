"""
ui_components.py — everything the user sees.
"""

from __future__ import annotations
import re
import base64
import io
import os
from pathlib import Path
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Callable, Dict, List, Optional, Sequence, Tuple

import pandas as pd
import streamlit as st
import streamlit.components.v1 as components
from streamlit_extras.stylable_container import stylable_container
from google import genai
from google.genai import types
import yfinance as yf
import requests
from PIL import Image

from analysis import AnalysisResult, signal_from_score
from config import (
    APP_ICON, APP_VERSION, BENGALI_FONT_CSS, CRYPTO_TIMEFRAMES, DEFAULT_CRYPTO_SYMBOLS,
    DEFAULT_LANG, DEFAULT_MARKET, DEFAULT_STOCK_SYMBOLS, DEFAULT_TIMEFRAME, MARKET_CRYPTO,
    MARKETS, MAX_SYMBOLS_PER_SCAN, REPO_URL, RSI_OVERBOUGHT, RSI_OVERSOLD, SIGNAL_BUY,
    SIGNAL_NEUTRAL, SIGNAL_SELL, STOCK_TIMEFRAMES, SUPPORTED_LANGS,
)
from translations import get_lang, t
from market_extras import fetch_fear_and_greed, get_news_sentiment
import database as db

MODEL_NAME = "gemini-3.5-flash-lite"
ICON_PATH = Path(__file__).parent / "bot_icon.png"

ADMIN_EMAIL = "sohagathia@gmail.com"
DEV_NAME = "Sohag Athia"
DEV_LINKS = {
    "Facebook": "https://facebook.com/athia.me",
    "GitHub": "https://github.com/athiagit",
    "LinkedIn": "https://linkedin.com/in/athia-me",
}

SYSTEM_PROMPT = (
    "You are Aranya (অরন্যা), the SC Scan assistant, a helpful trading-dashboard guide for "
    "Bangladeshi users. Reply in the same language the user writes in "
    "(Bengali or English). Explain indicators, charts and app features "
    "clearly and briefly. You are not a financial advisor: never promise "
    "profits, and remind users that trading involves risk."
)

TERMS_TEXT_BN = """
### ১. আর্থিক পরামর্শ নয়
SC Scan শুধু শিক্ষা ও তথ্যের উদ্দেশ্যে তৈরি। এটি কোনো আর্থিক, বিনিয়োগ বা ট্রেডিং পরামর্শ নয়।

### ২. ঝুঁকি
ট্রেডিং ও ক্রিপ্টো বিনিয়োগে মূলধন হারানোর ঝুঁকি রয়েছে। সিদ্ধান্ত আপনার নিজের দায়িত্বে।

### ৩. AI-এর সীমাবদ্ধতা
AI বিশ্লেষণ ভুল বা অসম্পূর্ণ হতে পারে। চূড়ান্ত সিদ্ধান্তের ভিত্তি হিসেবে ব্যবহার করবেন না।

### ৪. ডেটা সুরক্ষা
ইমেইল, ওয়াচলিস্ট, জার্নাল ও API কী এনক্রিপ্টেড ডেটাবেসে সংরক্ষিত। API কী Fernet এনক্রিপশনে রাখা হয়। আপনার তথ্য তৃতীয় পক্ষের কাছে বিক্রি করা হয় না।

### ৫. তৃতীয় পক্ষের সেবা
Binance, Yahoo Finance, Alternative.me, CryptoCompare, Google Gemini — এদের নিজস্ব নিয়ম প্রযোজ্য।

### ৬. অ্যাকাউন্ট
Google লগইন দিয়ে অ্যাকাউন্ট তৈরি হয়। যেকোনো সময় লগআউট করা যায়।

### ৭. দায়মুক্তি
অ্যাপ ব্যবহার থেকে সরাসরি বা পরোক্ষ কোনো ক্ষতির জন্য ডেভেলপার দায়ী নন।
"""

TERMS_TEXT_EN = """
### 1. Not financial advice
SC Scan is for education and information only. It is not financial, investment or trading advice.

### 2. Risk
Trading and crypto investing carry the risk of losing capital. Decisions are your own responsibility.

### 3. AI limitations
AI analysis can be wrong or incomplete. Do not use it as the sole basis for decisions.

### 4. Data protection
Email, watchlist, journal and API key are stored in an encrypted database. API keys are kept with Fernet encryption. We do not sell your data.

### 5. Third-party services
Binance, Yahoo Finance, Alternative.me, CryptoCompare, Google Gemini — their own terms apply.

### 6. Account
Account is created via Google login. You can log out anytime.

### 7. Disclaimer
The developer is not liable for any direct or indirect loss from using the app.
"""


def _terms_text() -> str:
    return TERMS_TEXT_BN if get_lang() == "bn" else TERMS_TEXT_EN


@dataclass(frozen=True)
class Settings:
    market: str
    timeframe: str
    symbols: Tuple[str, ...]
    skip_open_candle: bool
    provider: Optional[str]
    ai_status: any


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
    if not isinstance(text, str):
        return []
    tokens = [tok.strip().upper() for tok in _SPLIT_RE.split(text) if tok.strip()]
    return tokens[:limit]


def merge_symbols(selected: Sequence[str], custom: Sequence[str]) -> Tuple[str, ...]:
    seen: List[str] = []
    for symbol in [*selected, *custom]:
        symbol = str(symbol).strip().upper()
        if symbol and symbol not in seen:
            seen.append(symbol)
    return tuple(seen)


def format_price(value: Optional[float]) -> str:
    if value is None or pd.isna(value):
        return "—"
    absolute = abs(value)
    if absolute >= 1000:
        return f"{value:,.2f}"
    if absolute >= 1:
        return f"{value:,.4f}"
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
            c["score"]: r.score,
            c["reasons"]: " • ".join(t(reason.key) for reason in r.reasons),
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
    if value is None or pd.isna(value) or value == 0:
        return ""
    return _GREEN_TEXT if value > 0 else _RED_TEXT


def _rsi_color(value) -> str:
    if value is None or pd.isna(value):
        return ""
    if value < RSI_OVERSOLD:
        return _GREEN_BG
    if value > RSI_OVERBOUGHT:
        return _RED_BG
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
        c["price"]: format_price, c["sma"]: format_price,
        c["change"]: lambda v: f"{v:+.2f}%",
        c["rsi"]: "{:.1f}", c["macd"]: "{:+.4g}", c["score"]: "{:+d}",
    }, na_rep="—")
    styler = _map_cells(styler, _sign_color, [c["change"], c["macd"]])
    styler = _map_cells(styler, _rsi_color, [c["rsi"]])
    return styler.apply(signal_cells, axis=1)


def init_state() -> None:
    db.init_db()
    st.session_state.setdefault("lang", DEFAULT_LANG)
    st.session_state.setdefault("guest_scans", 0)
    st.session_state.setdefault("page", "home")


def inject_styles() -> None:
    st.markdown(BENGALI_FONT_CSS, unsafe_allow_html=True)
    st.markdown("""
    <style>
    .stApp { background-color: #0b0e14; color: #e2e8f0; }
    div.css-1r6slb0, div.stTabs { background-color: #151a24; border-radius: 15px; padding: 15px; border: 1px solid #2a3441; }
    .stButton>button { background-color: #6366f1; color: white; border-radius: 10px; }
    [data-testid="stSidebar"] { display: none; }
    .top-card { background-color: #1e2532; padding: 15px; border-radius: 10px; border-left: 5px solid #10b981; margin-bottom: 10px; }
    .top-card.sell { border-left-color: #ef4444; }
    .top-card.neutral { border-left-color: #f59e0b; }

    .st-key-top_bar {
        position: fixed; top: 8px; right: 12px; z-index: 999997;
        background: #151a24; border: 1px solid #2a3441; border-radius: 12px;
        padding: 4px 10px;
    }
    .st-key-top_bar .stButton>button { width: auto; padding: 4px 12px; font-size: 13px; }
    .st-key-top_bar [data-testid="stRadio"] label { font-size: 13px; }

    .st-key-menu_bar {
        position: fixed; top: 8px; left: 12px; z-index: 999997;
    }
    .st-key-menu_bar .stButton>button {
        width: auto; padding: 4px 12px; font-size: 20px;
        background: #151a24; border: 1px solid #2a3441;
    }
    </style>
    """, unsafe_allow_html=True)


def render_footer() -> None:
    st.divider()
    st.caption(f"{t('footer', version=APP_VERSION)} • [GitHub]({REPO_URL})")


def _market_label(market: str) -> str:
    return t(f"market_{market}")


def _go(page: str) -> None:
    st.session_state.page = page
    st.rerun()


def _back_button(target: str = "home", label_key: str = "back_home") -> None:
    if st.button(t(label_key), key=f"back_{st.session_state.page}_to_{target}"):
        _go(target)


# ---------------------------------------------------------------------------
# Left-top hamburger menu (fixed on every page)
# ---------------------------------------------------------------------------
def render_menu_bar() -> None:
    with st.container(key="menu_bar"):
        with st.popover("☰", use_container_width=False):
            if st.user.is_logged_in:
                prof = db.get_user_profile(st.user.email)
                name = prof.get("display_name") or st.user.name
                st.markdown(f"**{name}**")
                st.caption(st.user.email)

                if st.button(f"✏️ {t('profile_edit')}", key="menu_profile", use_container_width=True):
                    _go("profile")
                st.divider()

            if st.button(f"📚 {t('helpdesk_title')}", key="menu_help", use_container_width=True):
                _go("helpdesk")
            if st.button(f"🆘 {t('support_title')}", key="menu_support", use_container_width=True):
                _go("support")
            if st.button(f"🔐 {t('privacy_title')}", key="menu_privacy", use_container_width=True):
                _go("privacy")
            if st.button(f"👨‍💻 {t('developer_title')}", key="menu_dev", use_container_width=True):
                _go("developer")

            if st.user.is_logged_in and st.user.email.lower() == ADMIN_EMAIL:
                st.divider()
                if st.button(f"🛠️ {t('admin_title')}", key="menu_admin", use_container_width=True):
                    _go("admin")

            if st.user.is_logged_in:
                st.divider()
                if st.button(f"🚪 {t('logout_btn')}", key="menu_logout", use_container_width=True):
                    st.logout()
                    st.rerun()


# ---------------------------------------------------------------------------
# Right-top language + profile
# ---------------------------------------------------------------------------
def _render_profile_popover() -> None:
    prof = db.get_user_profile(st.user.email)
    name = prof.get("display_name") or st.user.name

    picture = None
    try:
        picture = getattr(st.user, "picture", None)
    except Exception:
        picture = None

    with st.popover(f"👤 {name} ▼", use_container_width=True):
        if picture:
            try:
                st.image(picture, width=60)
            except Exception:
                pass
        st.markdown(f"**{name}**")
        st.caption(st.user.email)

        if st.button(f"✏️ {t('profile_edit')}", key="pop_profile_edit", use_container_width=True):
            _go("profile")
        st.divider()
        if st.button(f"🚪 {t('logout_btn')}", key="pop_logout", use_container_width=True):
            st.logout()
            st.rerun()


def render_top_bar() -> None:
    with st.container(key="top_bar"):
        col1, col2 = st.columns([1, 1.4])
        with col1:
            st.radio(
                t("language"),
                options=list(SUPPORTED_LANGS),
                format_func=lambda code: SUPPORTED_LANGS[code],
                key="lang",
                horizontal=True,
                label_visibility="collapsed",
            )
        with col2:
            if st.user.is_logged_in:
                _render_profile_popover()
            else:
                if st.button(f"🔴 {t('login_btn')}", key="top_login_btn"):
                    _go("login")


# ---------------------------------------------------------------------------
# Chart
# ---------------------------------------------------------------------------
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


# ---------------------------------------------------------------------------
# Floating chat FAB (unchanged)
# ---------------------------------------------------------------------------
@st.cache_resource(show_spinner=False)
def _icon_data_uri(path: str, size: int = 160) -> str:
    p = Path(path)
    if not p.exists():
        p = Path.cwd() / "bot_icon.png"
    if not p.exists():
        return ""
    img = Image.open(p).convert("RGBA")
    img.thumbnail((size, size))
    buf = io.BytesIO()
    img.save(buf, format="PNG", optimize=True)
    return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode()


@st.cache_resource(show_spinner=False)
def _get_client():
    api_key = None
    try:
        api_key = st.secrets["gemini"]["api_key"]
    except Exception:
        api_key = os.environ.get("GEMINI_API_KEY")
    if not api_key:
        return None
    return genai.Client(api_key=api_key)


def _inject_fab_css(icon_uri: str) -> None:
    bg = f"url('{icon_uri}')" if icon_uri else "none"
    st.markdown(
        f"""
<style>
.st-key-sc_fab {{
    position: fixed; bottom: 24px; right: 24px; z-index: 999999;
    width: 68px; height: 68px;
}}
.st-key-sc_fab button {{
    width: 68px; height: 68px; min-height: 68px; padding: 0;
    border-radius: 50%; border: 2px solid #3b82f6;
    background-color: #0f172a; background-image: {bg};
    background-size: 125%; background-position: center; background-repeat: no-repeat;
    box-shadow: 0 6px 20px rgba(59, 130, 246, 0.45); color: transparent;
    transition: transform .15s ease, box-shadow .15s ease;
}}
.st-key-sc_fab button:hover {{
    transform: scale(1.08); border-color: #60a5fa;
    box-shadow: 0 8px 26px rgba(96, 165, 250, 0.6); background-color: #0f172a;
}}
.st-key-sc_fab button p {{ display: none; }}

.st-key-sc_chat_window {{
    position: fixed; bottom: 104px; right: 24px;
    width: min(390px, calc(100vw - 32px)); z-index: 999998;
    background: #0b1220; border: 1px solid #1e293b; border-radius: 16px;
    padding: 12px 14px 14px 14px; box-shadow: 0 12px 40px rgba(0, 0, 0, 0.6);
    color: #e2e8f0;
}}
.st-key-sc_chat_window [data-testid="stChatMessage"] {{
    background: #111a2e; border-radius: 12px;
}}
.st-key-sc_chat_window h4 {{ margin: 0 0 6px 0; padding: 0; color: #e2e8f0; }}
</style>
""",
        unsafe_allow_html=True,
    )


def _toggle_chat() -> None:
    st.session_state.sc_chat_open = not st.session_state.sc_chat_open


def _clear_chat() -> None:
    st.session_state.sc_chat_messages = []


def _close_chat() -> None:
    st.session_state.sc_chat_open = False


def _stream_reply(history: list[dict]):
    client = _get_client()
    if client is None:
        yield "⚠️ Gemini API key not found. Add [gemini] api_key to Streamlit Secrets."
        return

    contents = [
        types.Content(
            role="user" if m["role"] == "user" else "model",
            parts=[types.Part.from_text(text=m["content"])],
        )
        for m in history
    ]
    try:
        stream = client.models.generate_content_stream(
            model=MODEL_NAME,
            contents=contents,
            config=types.GenerateContentConfig(
                system_instruction=SYSTEM_PROMPT,
                temperature=0.6,
            ),
        )
        for chunk in stream:
            if chunk.text:
                yield chunk.text
    except Exception as exc:
        yield f"⚠️ AI request failed: {type(exc).__name__}"


def render_chatbot_fab() -> None:
    st.session_state.setdefault("sc_chat_open", False)
    st.session_state.setdefault("sc_chat_messages", [])

    _inject_fab_css(_icon_data_uri(str(ICON_PATH)))

    with st.container(key="sc_fab"):
        st.button(" ", key="sc_fab_btn", on_click=_toggle_chat,
                  help="Open / close AI assistant")

    if not st.session_state.sc_chat_open:
        return

    with st.container(key="sc_chat_window"):
        head_l, head_r1, head_r2 = st.columns([4, 1, 1])
        head_l.markdown("#### 🤖 অরন্যা (AI)")
        head_r1.button("🗑", key="sc_chat_clear", on_click=_clear_chat, help="Clear chat")
        head_r2.button("✖", key="sc_chat_close", on_click=_close_chat, help="Close chat")

        msg_area = st.container(height=340, border=False)
        prompt = st.chat_input("অরন্যাকে যেকোনো প্রশ্ন করুন...", key="sc_chat_input")

        with msg_area:
            if not st.session_state.sc_chat_messages:
                st.caption("হ্যালো! ইন্ডিকেটর, চার্ট বা অ্যাপের ফিচার নিয়ে প্রশ্ন করুন।")
            for m in st.session_state.sc_chat_messages:
                with st.chat_message(m["role"]):
                    st.markdown(m["content"])

            if prompt:
                st.session_state.sc_chat_messages.append({"role": "user", "content": prompt})
                with st.chat_message("user"):
                    st.markdown(prompt)
                with st.chat_message("assistant"):
                    reply = st.write_stream(_stream_reply(st.session_state.sc_chat_messages))
                st.session_state.sc_chat_messages.append({"role": "assistant", "content": reply})


# ---------------------------------------------------------------------------
# Home controls
# ---------------------------------------------------------------------------
def render_home_controls() -> Settings:
    st.markdown("# Welcome")
    st.markdown("### Stock & crypto scan")

    col1, col2 = st.columns(2)
    with col1:
        market = st.selectbox(t("market"), options=list(MARKETS), format_func=_market_label, key="market")
    timeframes = CRYPTO_TIMEFRAMES if market == MARKET_CRYPTO else STOCK_TIMEFRAMES
    with col2:
        timeframe = st.selectbox(
            t("timeframe"), options=timeframes,
            index=timeframes.index(DEFAULT_TIMEFRAME) if DEFAULT_TIMEFRAME in timeframes else 0,
            key=f"timeframe_{market}",
        )

    defaults = DEFAULT_CRYPTO_SYMBOLS if market == MARKET_CRYPTO else DEFAULT_STOCK_SYMBOLS

    if st.button("সব সিম্বল সিলেক্ট করুন" if get_lang() == "bn" else "Select all symbols",
                 key=f"select_all_{market}"):
        st.session_state[f"symbols_{market}"] = defaults

    selected = st.multiselect(
        t("symbols"), options=defaults, max_selections=MAX_SYMBOLS_PER_SCAN,
        key=f"symbols_{market}",
    )
    custom_text = st.text_input(t("custom_symbol"), key=f"custom_{market}")
    skip_open = st.checkbox(t("skip_open_candle"), key="skip_open_candle")
    symbols = merge_symbols(selected, parse_custom_symbols(custom_text))

    return Settings(
        market=market,
        timeframe=timeframe,
        symbols=symbols,
        skip_open_candle=bool(skip_open),
        provider=None,
        ai_status=True,
    )


# ---------------------------------------------------------------------------
# Pages
# ---------------------------------------------------------------------------
def render_login_page() -> None:
    _back_button("home", "back_home")

    st.markdown(f"# {t('login_page_title')}")
    st.markdown(t("login_page_desc"))

    terms_check = st.checkbox(t("login_terms_checkbox"), key="login_terms_check")

    col1, col2 = st.columns(2)
    with col1:
        if st.button(t("login_read_terms"), key="login_read_terms", use_container_width=True):
            _go("terms_read")
    with col2:
        if st.button(t("login_google"), disabled=not terms_check,
                     key="login_google_btn", use_container_width=True):
            st.session_state.terms_pending = True
            st.login()


def render_terms_read_page() -> None:
    _back_button("login", "back_login")
    st.markdown(f"# {t('terms_page_title')}")
    st.markdown(_terms_text())


def render_terms_accept_page() -> None:
    st.markdown(f"# {t('terms_accept_title')}")
    st.markdown(_terms_text())

    terms_check = st.checkbox(t("terms_accept_checkbox"), key="accept_terms_check")
    if st.button(t("terms_accept_btn"), disabled=not terms_check, key="accept_terms_btn"):
        if db.accept_terms(st.user.email):
            st.success(t("terms_accepted_msg"))
            _go("home")
        else:
            st.error(t("terms_accept_failed"))


def render_profile() -> None:
    _back_button("home", "back_home")
    st.markdown(f"# 👤 {t('profile_title')}")
    if not st.user.is_logged_in:
        st.warning(t("support_login_needed"))
        return

    prof = db.get_user_profile(st.user.email)
    current_name = prof.get("display_name") or st.user.name
    st.caption(st.user.email)

    st.subheader(t("profile_name"))
    new_name = st.text_input(t("profile_name"), value=current_name, key="prof_name")
    if st.button(t("profile_name_save"), key="prof_name_save"):
        if new_name.strip():
            if db.set_display_name(st.user.email, new_name.strip()):
                st.success(t("profile_name_saved"))
                st.rerun()
            else:
                st.error(t("profile_api_key_save_failed"))
        else:
            st.warning(t("profile_name_missing"))

    st.divider()
    st.subheader(f"🔑 {t('profile_api_key')}")

    if not db.encryption_available():
        st.warning(t("encryption_missing"))

    if prof.get("gemini_api_key"):
        st.success(t("profile_api_key_exists"))
    else:
        st.info(t("profile_api_key_missing"))

    st.caption(t("profile_api_key_hint"))

    key_input = st.text_input(t("profile_api_key_placeholder"), type="password", key="prof_api_key")
    if st.button(t("profile_api_key_save"), key="prof_api_save"):
        if key_input.strip():
            if db.save_gemini_api_key(st.user.email, key_input.strip()):
                st.success(t("profile_api_key_saved"))
                st.rerun()
            else:
                st.error(t("profile_api_key_save_failed"))
        else:
            st.warning(t("profile_api_missing"))


def render_helpdesk() -> None:
    _back_button("home", "back_home")
    st.markdown(f"# {t('helpdesk_title')}")
    st.markdown(t("helpdesk_body"))


def render_support() -> None:
    _back_button("home", "back_home")
    st.markdown(f"# {t('support_title')}")
    if not st.user.is_logged_in:
        st.warning(t("support_login_needed"))
        return

    with st.form("support_form"):
        msg = st.text_area(t("support_placeholder"), key="support_msg")
        submitted = st.form_submit_button(t("support_send"))
        if submitted:
            if msg.strip():
                if db.add_support_message(st.user.email, msg):
                    st.success(t("support_sent"))
                else:
                    st.error(t("support_send_failed"))
            else:
                st.warning(t("support_write_first"))

    st.divider()
    st.subheader(t("support_previous"))
    rows = db.get_my_support_messages(st.user.email)
    if rows is not None and not rows.empty:
        st.dataframe(rows[["created_at", "message", "status"]], hide_index=True)
    else:
        st.info(t("support_none"))


def render_privacy() -> None:
    _back_button("home", "back_home")
    st.markdown(f"# {t('privacy_title')}")
    st.markdown(t("privacy_body"))


def render_developer() -> None:
    _back_button("home", "back_home")
    st.markdown(f"# {t('developer_title')}")
    st.markdown(f"## {DEV_NAME}")
    st.markdown(t("developer_bio"))
    st.markdown(f"### {t('developer_links')}")
    for label, url in DEV_LINKS.items():
        st.markdown(f"- **{label}:** [{url}]({url})")


def render_admin() -> None:
    _back_button("home", "back_home")
    st.markdown(f"# {t('admin_title')}")
    if not st.user.is_logged_in or st.user.email.lower() != ADMIN_EMAIL:
        st.warning(t("admin_only"))
        return

    st.subheader(t("admin_support_messages"))
    rows = db.get_support_messages()
    if rows is None or rows.empty:
        st.info(t("admin_no_messages"))
    else:
        for _, row in rows.iterrows():
            st.markdown(f"**{row['email']}** — {row['created_at']} — `{row['status']}`")
            st.write(row["message"])
            if row["status"] != "resolved":
                if st.button(t("admin_resolved"), key=f"resolve_{row['id']}"):
                    db.resolve_support_message(int(row["id"]))
                    st.rerun()
            st.divider()


# ---------------------------------------------------------------------------
# Existing feature tabs (unchanged behavior)
# ---------------------------------------------------------------------------
def render_watchlist_tab() -> None:
    st.markdown("### ⭐ আপনার ওয়াচলিস্ট" if get_lang() == "bn" else "### ⭐ Your Watchlist")
    if not st.user.is_logged_in:
        st.warning(t("login_page_desc"))
        return
    watchlist = db.get_watchlist_db(st.user.email)
    if not watchlist:
        st.info("আপনার ওয়াচলিস্টে কোনো সিম্বল নেই।" if get_lang() == "bn" else "Your watchlist is empty.")
        return
    st.write("আপনি নিচের সিম্বলগুলো সেভ করেছেন:" if get_lang() == "bn" else "You saved:")
    for i, symbol in enumerate(watchlist):
        col1, col2 = st.columns([4, 1])
        col1.write(f"**{symbol}**")
        if col2.button("মুছুন" if get_lang() == "bn" else "Remove", key=f"del_wl_{i}"):
            db.remove_from_watchlist_db(st.user.email, symbol)
            st.rerun()


def add_to_watchlist(symbol: str):
    if st.user.is_logged_in:
        if db.add_to_watchlist_db(st.user.email, symbol):
            st.toast(f"{symbol} ওয়াচলিস্টে যোগ হয়েছে!" if get_lang() == "bn" else f"{symbol} added to watchlist!")
        else:
            st.toast(f"{symbol} আগে থেকেই ওয়াচলিস্টে আছে!" if get_lang() == "bn" else f"{symbol} is already in watchlist!")
    else:
        st.warning(t("login_page_desc"))


def render_journal_tab() -> None:
    st.markdown("### 📝 ট্রেডিং জার্নাল" if get_lang() == "bn" else "### 📝 Trading Journal")
    if not st.user.is_logged_in:
        st.warning(t("login_page_desc"))
        return
    with st.form("journal_form"):
        st.write("নতুন ট্রেড যোগ করুন:" if get_lang() == "bn" else "Add new trade:")
        col1, col2, col3 = st.columns(3)
        symbol = col1.text_input("সিম্বল" if get_lang() == "bn" else "Symbol", key="j_symbol")
        trade_type = col2.selectbox("ধরন" if get_lang() == "bn" else "Type", ["BUY", "SELL"], key="j_type")
        price = col3.number_input("দাম" if get_lang() == "bn" else "Price", min_value=0.0, step=1.0, key="j_price")
        notes = st.text_area("নোট (ঐচ্ছিক)" if get_lang() == "bn" else "Notes (optional)")
        submitted = st.form_submit_button("সেভ করুন" if get_lang() == "bn" else "Save")
        if submitted and symbol and price > 0:
            if db.add_journal_entry(st.user.email, symbol, trade_type, price, notes):
                st.success("জার্নালে সেভ হয়েছে!" if get_lang() == "bn" else "Saved to journal!")
            else:
                st.error(t("profile_api_key_save_failed"))
    st.divider()
    st.write("আপনার পুরনো ট্রেডগুলো:" if get_lang() == "bn" else "Your previous trades:")
    entries = db.get_journal_entries(st.user.email)
    if entries is not None and not entries.empty:
        st.dataframe(entries[["created_at", "symbol", "trade_type", "price", "notes"]], hide_index=True)
    else:
        st.info("কোনো ট্রেড সেভ করা নেই।" if get_lang() == "bn" else "No trades saved.")


def _render_telegram_link_card() -> None:
    """Telegram linking is proven by a one-time code created here while logged in (never by e-mail)."""
    with st.expander("🤖 " + t("tg_title"), expanded=False):
        st.caption(t("tg_intro"))
        linked = db.count_telegram_links(st.user.email)
        if linked:
            st.success(t("tg_linked_count", n=linked))
            if st.button(t("tg_unlink_btn"), key="tg_unlink_all"):
                if db.remove_telegram_links(st.user.email):
                    st.session_state.pop("tg_link_code", None)
                    st.success(t("tg_unlinked"))
                    st.rerun()
        else:
            st.info(t("tg_not_linked"))
            st.caption(t("tg_old_link_note"))

        if st.button(t("tg_generate_btn"), key="tg_generate"):
            code = db.create_telegram_link_code(st.user.email)
            if code:
                st.session_state["tg_link_code"] = (code, datetime.now(timezone.utc).timestamp()
                                                    + db.LINK_CODE_TTL_MINUTES * 60)
            else:
                st.session_state.pop("tg_link_code", None)
                st.error(t("tg_code_failed"))

        stored = st.session_state.get("tg_link_code")
        if stored:
            code, expires_at = stored
            if datetime.now(timezone.utc).timestamp() < expires_at:
                st.write(t("tg_code_instruction", minutes=db.LINK_CODE_TTL_MINUTES))
                st.code(f"/link {code}", language=None)
            else:
                st.session_state.pop("tg_link_code", None)
                st.warning(t("tg_code_expired"))


def render_alerts_tab() -> None:
    st.markdown("### 🔔 প্রাইস অ্যালার্ট" if get_lang() == "bn" else "### 🔔 Price Alerts")
    if not st.user.is_logged_in:
        st.warning(t("login_page_desc"))
        return
    _render_telegram_link_card()
    with st.form("alert_form"):
        st.write("নতুন অ্যালার্ট সেট করুন:" if get_lang() == "bn" else "Set a new alert:")
        col1, col2, col3 = st.columns(3)
        symbol = col1.text_input("সিম্বল (যেমন: BTCUSDT)" if get_lang() == "bn" else "Symbol (e.g. BTCUSDT)", key="a_symbol")
        condition = col2.selectbox("শর্ত" if get_lang() == "bn" else "Condition",
                                   ["উপরে গেলে (>)" if get_lang() == "bn" else "Above (>)",
                                    "নিচে নামলে (<)" if get_lang() == "bn" else "Below (<)"], key="a_cond")
        target_price = col3.number_input("টার্গেট দাম" if get_lang() == "bn" else "Target price",
                                          min_value=0.0, step=1.0, key="a_price")
        submitted = st.form_submit_button("অ্যালার্ট সেভ করুন" if get_lang() == "bn" else "Save alert")
        if submitted and symbol and target_price > 0:
            cond_str = "above" if "উপরে" in condition or "Above" in condition else "below"
            if db.add_alert(st.user.email, symbol, target_price, cond_str):
                st.success("অ্যালার্ট সেভ হয়েছে!" if get_lang() == "bn" else "Alert saved!")
            else:
                st.error(t("profile_api_key_save_failed"))
    st.divider()
    st.write("আপনার সক্রিয় অ্যালার্টগুলো:" if get_lang() == "bn" else "Your active alerts:")
    alerts = db.get_alerts(st.user.email)
    if alerts is not None and not alerts.empty:
        for _, row in alerts.iterrows():
            col1, col2, col3, col4 = st.columns([2, 2, 1, 1])
            col1.write(f"**{row['symbol']}**")
            col2.write(f"{'উপরে' if row['condition'] == 'above' else 'নিচে'} → {row['target_price']}"
                       if get_lang() == "bn" else
                       f"{'Above' if row['condition'] == 'above' else 'Below'} → {row['target_price']}")
            col3.write("অবস্থা: অপেক্ষমাণ" if get_lang() == "bn" else "Status: pending")
            if col4.button("মুছুন" if get_lang() == "bn" else "Remove", key=f"del_alert_{row['id']}"):
                db.remove_alert(st.user.email, row["id"])
                st.rerun()
    else:
        st.info("কোনো অ্যালার্ট সেট করা নেই।" if get_lang() == "bn" else "No alerts set.")


def render_paper_trading_tab() -> None:
    st.markdown("### 🎯 পেপার ট্রেডিং (ডেমো)" if get_lang() == "bn" else "### 🎯 Paper Trading (Demo)")
    st.info("💡 এখানে আপনি ডেমো ট্রেড করতে পারবেন। এটি আসল টাকা নয়।"
            if get_lang() == "bn" else
            "💡 Practice with demo trades. This is not real money.")
    if not st.user.is_logged_in:
        st.warning(t("login_page_desc"))
        return

    balance = 10000.0
    with st.form("paper_trade_form"):
        st.write("নতুন ডেমো ট্রেড:" if get_lang() == "bn" else "New demo trade:")
        col1, col2, col3 = st.columns(3)
        symbol = col1.text_input("সিম্বল (যেমন: BTCUSDT)" if get_lang() == "bn" else "Symbol (e.g. BTCUSDT)", key="p_symbol")
        trade_type = col2.selectbox("ধরন" if get_lang() == "bn" else "Type", ["BUY", "SELL"], key="p_type")
        price = col3.number_input("ট্রেড প্রাইস" if get_lang() == "bn" else "Trade price",
                                   min_value=0.0, step=1.0, key="p_price")
        quantity = st.number_input("কতটুকু কিনতে/বেচতে চান (পরিমাণ)" if get_lang() == "bn" else "Quantity",
                                    min_value=0.0, step=0.1, key="p_qty")
        submitted = st.form_submit_button("ট্রেড করুন" if get_lang() == "bn" else "Trade")
        if submitted and symbol and price > 0 and quantity > 0:
            total_cost = price * quantity
            if total_cost > balance:
                st.error("আপনার পর্যাপ্ত ব্যালেন্স নেই।" if get_lang() == "bn" else "Insufficient balance.")
            else:
                if db.add_paper_trade(st.user.email, symbol, trade_type, price, quantity):
                    st.success(f"সফলভাবে {trade_type} ট্রেড করা হয়েছে!" if get_lang() == "bn" else f"{trade_type} trade successful!")
                else:
                    st.error(t("profile_api_key_save_failed"))
    st.divider()
    st.write("আপনার ডেমো ট্রেড হিস্ট্রি:" if get_lang() == "bn" else "Your demo trade history:")
    trades = db.get_paper_trades(st.user.email)
    if trades is not None and not trades.empty:
        st.dataframe(trades[["created_at", "symbol", "trade_type", "price", "quantity"]], hide_index=True)
    else:
        st.info("কোনো ডেমো ট্রেড করা নেই।" if get_lang() == "bn" else "No demo trades yet.")


def render_leaderboard() -> None:
    st.markdown("### 🏆 টপ ট্রেডার লিডারবোর্ড" if get_lang() == "bn" else "### 🏆 Top Trader Leaderboard")
    st.info("💡 এই লিডারবোর্ডটি ডেমো ডেটার ওপর ভিত্তি করে তৈরি।"
            if get_lang() == "bn" else
            "💡 This leaderboard uses demo data.")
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
        st.markdown("### 😨 ফিয়ার অ্যান্ড গ্রিডি" if get_lang() == "bn" else "### 😨 Fear & Greed")
        fng_value, fng_class = fetch_fear_and_greed()
        st.metric(label="মার্কেট সেন্টিমেন্ট" if get_lang() == "bn" else "Market sentiment",
                  value=f"{fng_value} - {fng_class}")
        st.progress(fng_value / 100)
    with col2:
        st.markdown("### 🧮 পোর্টফোলিও ক্যালকুলেটর" if get_lang() == "bn" else "### 🧮 Portfolio Calculator")
        budget = st.number_input("আপনার বাজেট (USDT):" if get_lang() == "bn" else "Your budget (USDT):",
                                  min_value=1.0, value=100.0, step=10.0)
        if scan and scan.results:
            top_coin = scan.results[0]
            if top_coin.price > 0:
                st.success(f"{budget} USDT দিয়ে আপনি প্রায় **{budget / top_coin.price:.4f} {top_coin.symbol}** কিনতে পারবেন।"
                           if get_lang() == "bn" else
                           f"With {budget} USDT you can buy about **{budget / top_coin.price:.4f} {top_coin.symbol}**.")
    if scan and scan.results:
        st.markdown(f"### 📰 নিউজ সেন্টিমেন্ট ({scan.results[0].symbol})" if get_lang() == "bn"
                    else f"### 📰 News sentiment ({scan.results[0].symbol})")
        sentiment, news_text = get_news_sentiment(scan.results[0].symbol)
        st.info(f"**{sentiment}** - {news_text}")
    st.divider()
    st.markdown("### 📧 ডেইলি টপ পিকস সাবস্ক্রাইব করুন" if get_lang() == "bn" else "### 📧 Subscribe to Daily Top Picks")
    if st.user.is_logged_in:
        if st.button("আমার ইমেইল সাবস্ক্রাইব করুন" if get_lang() == "bn" else "Subscribe my email"):
            if db.subscribe_newsletter(st.user.email):
                st.success("সাবস্ক্রাইব সফল হয়েছে!" if get_lang() == "bn" else "Subscribed successfully!")
    else:
        st.info("সাবস্ক্রাইব করতে লগইন করুন।" if get_lang() == "bn" else "Login to subscribe.")


def render_top_suggestions(results: Sequence[AnalysisResult]) -> None:
    if not results:
        return
    st.markdown("### 🏆 টপ ৫ ট্রেডিং সাজেশন" if get_lang() == "bn" else "### 🏆 Top 5 Trading Suggestions")
    for r in results[:5]:
        card_class = "top-card"
        if r.signal == SIGNAL_SELL:
            card_class += " sell"
        elif r.signal == SIGNAL_NEUTRAL:
            card_class += " neutral"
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
            if st.button("⭐", key=f"wl_{r.symbol}"):
                add_to_watchlist(r.symbol)
                st.rerun()


def render_scan(scan: Optional[ScanState]) -> None:
    if scan is None:
        st.info(t("start_hint"))
        return
    render_top_suggestions(scan.results)
    st.divider()
    st.subheader("সম্পূর্ণ স্ক্যান ফলাফল" if get_lang() == "bn" else "Full scan results")
    if scan.results:
        counts = {sig: sum(1 for r in scan.results if r.signal == sig)
                  for sig in (SIGNAL_BUY, SIGNAL_NEUTRAL, SIGNAL_SELL)}
        columns = st.columns(3)
        for column, sig in zip(columns, (SIGNAL_BUY, SIGNAL_NEUTRAL, SIGNAL_SELL)):
            column.metric(f"{_SIGNAL_EMOJI[sig]} {t(f'signal_{sig}')}", counts[sig])
        st.dataframe(style_results_frame(build_results_frame(scan.results)), hide_index=True)


def render_ai_analysis(scan: Optional[ScanState]) -> None:
    st.divider()
    st.markdown(f"### 🤖 {t('ai_section_title')}")
    if not st.user.is_logged_in:
        st.info(t("ai_analyze_need_login"))
        return
    if scan is None or not scan.results:
        st.info(t("ai_analyze_need_scan"))
        return

    if st.button(t("ai_analyze_btn"), key="ai_scan_btn"):
        api_key = db.get_gemini_api_key(st.user.email)
        if not api_key:
            st.warning(t("ai_analyze_need_key"))
            if st.button(t("ai_analyze_go_profile"), key="go_profile_ai"):
                _go("profile")
            return

        lines = []
        for r in scan.results[:5]:
            rsi_txt = f"{r.rsi:.1f}" if r.rsi is not None else "N/A"
            lines.append(f"{r.symbol}: price ${format_price(r.price)}, score {r.score}/5, signal {r.signal}, RSI {rsi_txt}")

        disclaimer = ("এটি আর্থিক পরামর্শ নয় বলে একটি ছোট সতর্কতা যোগ করো।"
                      if get_lang() == "bn" else
                      "Add a short reminder that this is not financial advice.")
        lang_instruction = ("বাংলায় সংক্ষিপ্ত বিশ্লেষণ দাও।" if get_lang() == "bn"
                            else "Reply briefly in English.")
        prompt = (
            f"You are Aranya (অরন্যা), an AI trading assistant for the SC Scan app. "
            f"{lang_instruction} {disclaimer}\n\n" + "\n".join(lines)
        )

        try:
            client = genai.Client(api_key=api_key)
            with st.spinner(t("ai_analyzing_short")):
                resp = client.models.generate_content(model=MODEL_NAME, contents=prompt)
                text = getattr(resp, "text", "") or ""
            st.markdown(text)
        except Exception as e:
            st.error(t("ai_analyze_failed", err=type(e).__name__))


def render_coin_details() -> None:
    st.markdown("### 📊 কয়েন / স্টক ডিটেইলস" if get_lang() == "bn" else "### 📊 Coin / Stock Details")
    symbol = st.text_input("সিম্বল লিখুন (যেমন: BTCUSDT বা AAPL):" if get_lang() == "bn"
                           else "Enter symbol (e.g. BTCUSDT or AAPL):", key="details_symbol").upper()
    if st.button("ডিটেইলস দেখুন" if get_lang() == "bn" else "Show details"):
        if symbol:
            try:
                if "USDT" in symbol:
                    url = f"https://data-api.binance.vision/api/v3/ticker/24hr?symbol={symbol}"
                    res = requests.get(url, timeout=5).json()
                    st.write(f"**{symbol}** এর ডিটেইলস:" if get_lang() == "bn" else f"**{symbol}** details:")
                    st.write(f"• **২৪ঘ পরিবর্তন:** {float(res['priceChangePercent']):.2f}%"
                             if get_lang() == "bn" else
                             f"• **24h change:** {float(res['priceChangePercent']):.2f}%")
                    st.write(f"• **২৪ঘ সর্বোচ্চ:** ${float(res['highPrice']):.4f}"
                             if get_lang() == "bn" else
                             f"• **24h high:** ${float(res['highPrice']):.4f}")
                    st.write(f"• **২৪ঘ সর্বনিম্ন:** ${float(res['lowPrice']):.4f}"
                             if get_lang() == "bn" else
                             f"• **24h low:** ${float(res['lowPrice']):.4f}")
                    st.write(f"• **২৪ঘ ভলিউম:** {float(res['volume']):.2f} {symbol.replace('USDT', '')}"
                             if get_lang() == "bn" else
                             f"• **24h volume:** {float(res['volume']):.2f} {symbol.replace('USDT', '')}")
                else:
                    ticker = yf.Ticker(symbol)
                    data = ticker.history(period="1d")
                    if not data.empty:
                        st.write(f"**{symbol}** এর ডিটেইলস:" if get_lang() == "bn" else f"**{symbol}** details:")
                        st.write(f"• **সর্বশেষ দাম:** ${float(data['Close'].iloc[-1]):.2f}"
                                 if get_lang() == "bn" else
                                 f"• **Last price:** ${float(data['Close'].iloc[-1]):.2f}")
                        st.write(f"• **দিনের সর্বোচ্চ:** ${float(data['High'].iloc[-1]):.2f}"
                                 if get_lang() == "bn" else
                                 f"• **Day high:** ${float(data['High'].iloc[-1]):.2f}")
                        st.write(f"• **দিনের সর্বনিম্ন:** ${float(data['Low'].iloc[-1]):.2f}"
                                 if get_lang() == "bn" else
                                 f"• **Day low:** ${float(data['Low'].iloc[-1]):.2f}")
                    else:
                        st.warning("স্টক ডেটা পাওয়া যায়নি।" if get_lang() == "bn" else "Stock data not available.")
            except Exception as e:
                st.error(f"{'ডিটেইলস আনা যায়নি' if get_lang() == 'bn' else 'Could not fetch details'}: {e}")


def render_risk_calculator() -> None:
    st.markdown("### 🎯 টার্গেট ও স্টপ লস ক্যালকুলেটর" if get_lang() == "bn" else "### 🎯 Target & Stop Loss Calculator")
    col1, col2 = st.columns(2)
    with col1:
        account_balance = st.number_input("আপনার মোট ব্যালেন্স (USDT):" if get_lang() == "bn" else "Total balance (USDT):",
                                           min_value=1.0, value=1000.0, step=100.0)
        risk_percent = st.slider("প্রতি ট্রেডে রিস্ক (%):" if get_lang() == "bn" else "Risk per trade (%):",
                                  min_value=0.5, max_value=5.0, value=1.0, step=0.5)
    with col2:
        entry_price = st.number_input("এন্ট্রি প্রাইস:" if get_lang() == "bn" else "Entry price:",
                                       min_value=0.0, value=100.0, step=1.0)
        stop_loss = st.number_input("স্টপ লস প্রাইস:" if get_lang() == "bn" else "Stop loss price:",
                                     min_value=0.0, value=95.0, step=1.0)

    if entry_price > 0 and stop_loss > 0 and entry_price != stop_loss:
        risk_amount = account_balance * (risk_percent / 100)
        risk_per_coin = abs(entry_price - stop_loss)
        position_size = risk_amount / risk_per_coin
        target = entry_price + (2 * risk_per_coin) if entry_price > stop_loss else entry_price - (2 * risk_per_coin)

        st.info("📊 **ফলাফল:**" if get_lang() == "bn" else "📊 **Result:**")
        if get_lang() == "bn":
            st.write(f"• আপনি সর্বোচ্চ **${risk_amount:.2f}** রিস্ক নিচ্ছেন।")
            st.write(f"• আপনার পজিশন সাইজ হবে: **{position_size:.4f}** কয়েন।")
            st.write(f"• টার্গেট (১:২ রিস্ক-রিওয়ার্ড): **${target:.2f}**")
        else:
            st.write(f"• You risk up to **${risk_amount:.2f}**.")
            st.write(f"• Position size: **{position_size:.4f}** coins.")
            st.write(f"• Target (1:2 risk-reward): **${target:.2f}**")


def render_social_trading() -> None:
    st.markdown("### 💼 সোশ্যাল ট্রেডিং (পাবলিক ট্রেড দেখুন)" if get_lang() == "bn" else "### 💼 Social Trading (Public Trades)")
    st.info("💡 এখানে আপনি সবার করা ট্রেডগুলো দেখতে পাবেন।"
            if get_lang() == "bn" else
            "💡 Here you can see public trades.")

    trades = db.get_public_trades()
    if trades is not None and not trades.empty:
        st.dataframe(trades, hide_index=True)
    else:
        st.info("এখনো কোনো পাবলিক ট্রেড করা হয়নি।" if get_lang() == "bn" else "No public trades yet.")

    if st.user.is_logged_in:
        st.divider()
        st.write("আপনার নিজের ট্রেড শেয়ার করুন:" if get_lang() == "bn" else "Share your own trade:")
        col1, col2, col3 = st.columns(3)
        symbol = col1.text_input("সিম্বল" if get_lang() == "bn" else "Symbol", key="pub_symbol")
        trade_type = col2.selectbox("ধরন" if get_lang() == "bn" else "Type", ["BUY", "SELL"], key="pub_type")
        price = col3.number_input("দাম" if get_lang() == "bn" else "Price", min_value=0.0, step=1.0, key="pub_price")
        if st.button("পাবলিকলি শেয়ার করুন" if get_lang() == "bn" else "Share publicly"):
            if db.add_public_trade(st.user.email, symbol, trade_type, price):
                st.success("ট্রেড পাবলিকলি শেয়ার হয়েছে!" if get_lang() == "bn" else "Trade shared publicly!")
            else:
                st.error(t("profile_api_key_save_failed"))
