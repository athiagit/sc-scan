"""
ui_components.py — everything the user sees. No data fetching, no AI calls.

app.py wires things together:
    settings = render_sidebar()            # returns what the user chose
    render_scan(scan_state)                # table + summary (or a start hint)
    clicked  = render_ai_panel(...)        # shows the panel, returns True on click

Design rules
------------
- Every visible string goes through `t()`, so changing the language only
  re-renders text. Widget KEYS never depend on the language, so choices survive
  a language switch.
- Widgets whose options depend on the market (symbols, timeframe) get one key
  per market, so switching markets can never leave an invalid selection behind.
- Colours are semi-transparent, so they work in light and dark themes, and every
  signal also carries an emoji (not colour alone).
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Callable, Dict, List, Optional, Sequence, Tuple

import pandas as pd
import streamlit as st

from ai_analyzer import AIAnalysis, AIStatus, enabled_providers, get_ai_status
from analysis import AnalysisResult, signal_from_score
from config import (
    APP_ICON,
    APP_VERSION,
    BENGALI_FONT_CSS,
    CRYPTO_TIMEFRAMES,
    DEFAULT_CRYPTO_SYMBOLS,
    DEFAULT_LANG,
    DEFAULT_MARKET,
    DEFAULT_STOCK_SYMBOLS,
    DEFAULT_TIMEFRAME,
    MARKET_CRYPTO,
    MARKETS,
    MAX_SYMBOLS_PER_SCAN,
    REPO_URL,
    RSI_OVERBOUGHT,
    RSI_OVERSOLD,
    SIGNAL_BUY,
    SIGNAL_NEUTRAL,
    SIGNAL_SELL,
    STOCK_TIMEFRAMES,
    SUPPORTED_LANGS,
)
from secrets_manager import provider_config, user_key_state_name
from translations import get_lang, t

# ----------------------------------------------------------------------------
# Data passed between app.py and the UI
# ----------------------------------------------------------------------------
@dataclass(frozen=True)
class Settings:
    """What the user chose in the sidebar."""

    market: str
    timeframe: str
    symbols: Tuple[str, ...]
    skip_open_candle: bool
    provider: Optional[str]
    ai_status: AIStatus


@dataclass
class ScanState:
    """Result of one scan. Stored in st.session_state, so it survives reruns
    caused by language or API-key changes."""

    market: str
    timeframe: str
    results: List[AnalysisResult]                 # already sorted (best buy first)
    errors: List[Tuple[str, Dict[str, str]]]      # (translation_key, params)
    skipped: List[str]                            # symbols dropped by the cap
    requested: int
    seconds: float
    finished_at: datetime                         # timezone-aware (UTC)


# ----------------------------------------------------------------------------
# Small pure helpers (unit-tested)
# ----------------------------------------------------------------------------
_SPLIT_RE = re.compile(r"[,\s;]+")


def parse_custom_symbols(text: str, limit: int = MAX_SYMBOLS_PER_SCAN * 2) -> List[str]:
    """'btcusdt, ethusdt;sol' -> ['BTCUSDT', 'ETHUSDT', 'SOL'] (validated later)."""
    if not isinstance(text, str):
        return []
    tokens = [tok.strip().upper() for tok in _SPLIT_RE.split(text) if tok.strip()]
    return tokens[:limit]


def merge_symbols(selected: Sequence[str], custom: Sequence[str]) -> Tuple[str, ...]:
    """Selected + custom symbols, upper-cased, de-duplicated, order kept."""
    seen: List[str] = []
    for symbol in [*selected, *custom]:
        symbol = str(symbol).strip().upper()
        if symbol and symbol not in seen:
            seen.append(symbol)
    return tuple(seen)


def format_price(value: Optional[float]) -> str:
    """Readable price for any magnitude (BTC 64,321.50 ... a coin at 0.00001234)."""
    if value is None or pd.isna(value):
        return "—"
    absolute = abs(value)
    if absolute >= 1000:
        return f"{value:,.2f}"
    if absolute >= 1:
        return f"{value:,.4f}"
    return f"{value:.8f}"


def format_time(moment: datetime) -> str:
    """Show the time in Bangladesh time (UTC+6); fall back to UTC if unavailable."""
    try:
        from zoneinfo import ZoneInfo

        local = moment.astimezone(ZoneInfo("Asia/Dhaka"))
        return local.strftime("%Y-%m-%d %H:%M") + " (UTC+6)"
    except Exception:  # noqa: BLE001 — tz database missing (e.g. some Windows setups)
        return moment.astimezone(timezone.utc).strftime("%Y-%m-%d %H:%M") + " (UTC)"


def _columns() -> Dict[str, str]:
    return {
        "symbol": t("col_symbol"),
        "price": t("col_price"),
        "change": t("col_change"),
        "rsi": t("col_rsi"),
        "macd": t("col_macd"),
        "sma": t("col_sma"),
        "signal": t("col_signal"),
        "score": t("col_score"),
        "reasons": t("reasons"),
    }


_SIGNAL_EMOJI = {SIGNAL_BUY: "🟢", SIGNAL_SELL: "🔴", SIGNAL_NEUTRAL: "⚪"}


def build_results_frame(results: Sequence[AnalysisResult]) -> pd.DataFrame:
    """One row per symbol; numeric columns stay numeric so sorting works."""
    c = _columns()
    rows = []
    for r in results:
        rows.append(
            {
                c["symbol"]: r.symbol,
                c["price"]: r.price,
                c["change"]: r.change_pct,
                c["rsi"]: r.rsi,
                c["macd"]: r.macd_hist,
                c["sma"]: r.sma_slow,
                c["signal"]: f"{_SIGNAL_EMOJI.get(r.signal, '')} {t(r.signal_key)}".strip(),
                c["score"]: r.score,
                c["reasons"]: " • ".join(t(reason.key) for reason in r.reasons),
            }
        )
    frame = pd.DataFrame(rows, columns=list(c.values()))
    for key in ("price", "change", "rsi", "macd", "sma"):
        frame[c[key]] = pd.to_numeric(frame[c[key]], errors="coerce")
    return frame


# Semi-transparent so they read well on both light and dark themes.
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
    # pandas >= 2.1 renamed Styler.applymap to Styler.map.
    mapper = getattr(styler, "map", None) or styler.applymap
    return mapper(func, subset=subset)


def style_results_frame(frame: pd.DataFrame):
    """Number formats + colour coding. Returns a pandas Styler for st.dataframe."""
    c = _columns()

    def signal_cells(row: pd.Series) -> List[str]:
        css = _SIGNAL_CSS[signal_from_score(int(row[c["score"]]))]
        return [css if name in (c["signal"], c["score"]) else "" for name in row.index]

    styler = frame.style.format(
        {
            c["price"]: format_price,
            c["sma"]: format_price,
            c["change"]: lambda v: f"{v:+.2f}%",
            c["rsi"]: "{:.1f}",
            c["macd"]: "{:+.4g}",
            c["score"]: "{:+d}",
        },
        na_rep="—",
    )
    styler = _map_cells(styler, _sign_color, [c["change"], c["macd"]])
    styler = _map_cells(styler, _rsi_color, [c["rsi"]])
    return styler.apply(signal_cells, axis=1)


# ----------------------------------------------------------------------------
# Page-level pieces
# ----------------------------------------------------------------------------
def init_state() -> None:
    """Set defaults BEFORE any widget is created (language drives every label)."""
    st.session_state.setdefault("lang", DEFAULT_LANG)


def inject_styles() -> None:
    """Bengali-friendly font. The CSS is a static string from config.py."""
    st.markdown(BENGALI_FONT_CSS, unsafe_allow_html=True)


def render_header() -> None:
    st.title(f"{APP_ICON} {t('app_title')}")
    st.caption(t("app_tagline"))
    st.info(t("disclaimer"), icon="⚠️")


def render_footer() -> None:
    st.divider()
    st.caption(f"{t('footer', version=APP_VERSION)} • [GitHub]({REPO_URL})")


# ----------------------------------------------------------------------------
# Sidebar
# ----------------------------------------------------------------------------
def _market_label(market: str) -> str:
    return t(f"market_{market}")


def render_sidebar() -> Settings:
    with st.sidebar:
        st.header(t("settings"))

        # Language: the widget key IS the session-state key read by translations.get_lang()
        st.radio(
            t("language"),
            options=list(SUPPORTED_LANGS),
            format_func=lambda code: SUPPORTED_LANGS[code],
            key="lang",
            horizontal=True,
        )
        st.divider()

        market = st.selectbox(
            t("market"), options=list(MARKETS), format_func=_market_label, key="market"
        )
        timeframes = CRYPTO_TIMEFRAMES if market == MARKET_CRYPTO else STOCK_TIMEFRAMES
        timeframe = st.selectbox(
            t("timeframe"),
            options=timeframes,
            index=timeframes.index(DEFAULT_TIMEFRAME) if DEFAULT_TIMEFRAME in timeframes else 0,
            key=f"timeframe_{market}",
        )

        defaults = DEFAULT_CRYPTO_SYMBOLS if market == MARKET_CRYPTO else DEFAULT_STOCK_SYMBOLS
        selected = st.multiselect(
            t("symbols"),
            options=defaults,
            default=defaults[:5],
            max_selections=MAX_SYMBOLS_PER_SCAN,
            help=t("symbols_help", max=MAX_SYMBOLS_PER_SCAN),
            key=f"symbols_{market}",
        )
        custom_text = st.text_input(
            t("custom_symbol"),
            help=t("custom_symbol_help"),
            key=f"custom_{market}",
        )
        skip_open = st.checkbox(
            t("skip_open_candle"), help=t("skip_open_candle_help"), key="skip_open_candle"
        )
        symbols = merge_symbols(selected, parse_custom_symbols(custom_text))

        st.divider()
        provider, ai_status = _render_ai_settings()

    return Settings(
        market=market,
        timeframe=timeframe,
        symbols=symbols,
        skip_open_candle=bool(skip_open),
        provider=provider,
        ai_status=ai_status,
    )


def _render_ai_settings() -> Tuple[Optional[str], AIStatus]:
    """API key box + status. Must be called inside the sidebar context."""
    st.subheader(t("ai_section_title"))

    providers = enabled_providers()
    if not providers:
        status = AIStatus(False, "ai_provider_unavailable", None, None)
        st.caption(t(status.message_key))
        return None, status

    if len(providers) > 1:
        provider = st.selectbox(
            t("ai_provider"),
            options=providers,
            format_func=lambda pid: provider_config(pid)["label"],
            key="ai_provider",
        )
    else:
        provider = providers[0]
        st.caption(f"{t('ai_provider')}: {provider_config(provider)['label']}")

    # The key lives only in this session's memory (st.session_state). One box
    # per provider, so a key typed for one provider is never sent to another.
    st.text_input(
        t("ai_key_label"),
        type="password",
        placeholder=t("ai_key_placeholder"),
        help=t("ai_key_help"),
        autocomplete="off",
        key=user_key_state_name(provider),
    )
    key_url = provider_config(provider).get("key_url")
    if key_url:
        st.caption(f"[{t('ai_get_key_hint')}]({key_url})")

    # Status is computed AFTER the text box, so it reflects what was just typed.
    status = get_ai_status(provider)
    if status.message_key:
        if status.ready:
            st.caption(t(status.message_key))
            if status.calls_left is not None:
                st.caption(t("ai_quota_left", n=status.calls_left))
        elif status.message_key == "ai_key_missing":
            st.caption(t(status.message_key))
        else:
            st.warning(t(status.message_key))
    return provider, status


# ----------------------------------------------------------------------------
# Results
# ----------------------------------------------------------------------------
def render_scan(scan: Optional[ScanState]) -> None:
    """Summary, colour-coded table and per-symbol problems (or a start hint)."""
    if scan is None:
        st.info(t("start_hint"))
        return

    st.subheader(t("results_title"))
    st.caption(
        f"{_market_label(scan.market)} • {scan.timeframe} • "
        + t("scan_done", n=len(scan.results), seconds=f"{scan.seconds:.1f}")
        + " • "
        + t("last_updated", time=format_time(scan.finished_at))
    )

    if scan.skipped:
        st.warning(t("symbols_limit_warning", max=MAX_SYMBOLS_PER_SCAN))

    if scan.results:
        counts = {sig: sum(1 for r in scan.results if r.signal == sig)
                  for sig in (SIGNAL_BUY, SIGNAL_NEUTRAL, SIGNAL_SELL)}
        columns = st.columns(3)
        for column, sig in zip(columns, (SIGNAL_BUY, SIGNAL_NEUTRAL, SIGNAL_SELL)):
            column.metric(f"{_SIGNAL_EMOJI[sig]} {t(f'signal_{sig}')}", counts[sig])

        st.dataframe(
            style_results_frame(build_results_frame(scan.results)),
            hide_index=True,
        )
        with st.expander(t("how_it_works")):
            st.write(t("how_it_works_body"))
    else:
        st.warning(t("no_results"))

    if scan.errors:
        with st.expander(f"{t('errors_title')} ({len(scan.errors)})", expanded=not scan.results):
            for key, params in scan.errors:
                st.write(f"• {t(key, **params)}")


# ----------------------------------------------------------------------------
# AI panel
# ----------------------------------------------------------------------------
def _escape_for_markdown(text: str) -> str:
    # Streamlit renders $...$ as LaTeX, which would garble prices like "$65,000".
    return text.replace("$", "\\$")


def render_ai_panel(
    scan: Optional[ScanState],
    status: AIStatus,
    result: Optional[AIAnalysis],
    error_key: Optional[str],
) -> bool:
    """Show the AI section. Returns True when the user pressed the button."""
    st.divider()
    st.subheader(t("ai_section_title"))

    if scan is None or not scan.results:
        st.info(t("ai_run_scan_first"))
        return False

    if not status.ready and status.message_key:
        (st.info if status.message_key == "ai_key_missing" else st.warning)(t(status.message_key))

    clicked = st.button(t("ai_analyzer_btn"), key="ai_btn", disabled=not status.ready)

    if error_key:
        st.error(t(error_key))

    if result is not None:
        with st.container(border=True):
            st.markdown(f"**{t('ai_result_title')}**")
            st.markdown(_escape_for_markdown(result.text))
            st.caption(t("ai_symbols_used", symbols=", ".join(result.symbols)))
            if result.skipped:
                st.caption(t("ai_symbols_skipped", n=len(result.skipped)))
            st.caption(f"{provider_config(result.provider)['label']} • {result.model}")
        st.caption(t("ai_disclaimer"))
    return clicked
